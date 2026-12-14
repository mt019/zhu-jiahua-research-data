#!/usr/bin/env node
// 把全書辨讀底稿切成 198 篇的未校讀稿，輸出 data/processed/reading-drafts/。
//
// 底稿是 Google Cloud Vision 一頁一檔的辨讀結果（data/materials/speeches/gcv/txt，不入版控）。
// 切篇的依據是 piece_heads.json：每篇的起訖 PDF 頁、以及正文裡那一行標題的原字。同一頁常
// 接排兩篇，所以起頁從標題行切起，訖頁切到次篇的標題行為止。
//
// 正文依原書自己的分段連續排下去，不按 PDF 分頁切段：原書靠首行縮排分段，直排版的縮排
// 就是該段第一欄的頂端往下讓兩格，辨識結果的座標讀得出來（實測續頁的接續段第一欄頂端
// 落在版心上緣 y≈314，縮排的段落落在 y≈430）。跨頁的段落因此接得回去，頁碼改記成
// pageBreaks 的字元位置，前端在對應的位置標頁碼。
//
// 產物一律標著未校：字錯率見 LOG 2026-08-27（隨機 10 頁 7,007 字上 24 處，0.34%）。
// 逐頁人工校訂完成的篇另存 data/derived/transcriptions/，前端以那一份為準。

import { readFileSync, writeFileSync, mkdirSync, readdirSync, rmSync, existsSync } from 'node:fs'
import { HONOR_HEAD, dropHonorificSpace, setHonorField, honorAnnOfParagraphs, dateCodeAnnOfParagraphs } from './lib/honorific-space.mjs'
import { createHash } from 'node:crypto'
import { join } from 'node:path'
import { widen, dots } from './lib/punctuation.mjs'

const TXT_DIR = 'data/materials/speeches/gcv/txt'
const JSON_DIR = 'data/materials/speeches/gcv/txt/json'
const DUPES = 'data/materials/speeches/gcv-duplicate-pages.json'
const HEADS = 'data/derived/piece_heads.json'
const TOC = 'data/derived/toc_index.json'
const PAGE_MAP = 'data/derived/page_map.json'
const OUT_DIR = 'data/processed/reading-drafts'
const CORR_DIR = 'data/materials/speeches/corrections'
const REVIEWED = 'data/materials/speeches/reviewed.json'
const VERSE = 'data/materials/speeches/verse.json'
const VARIANTS = `${process.env.HOME}/.claude/skills/cjk-print-ocr/variants.tsv`

// 縮排判定的門檻：續頁接續段與版心上緣的落差實測在 10 以內，縮排段在 110 以上。
const INDENT_MIN = 60

if (!existsSync(TXT_DIR)) {
  console.log('辨讀底稿不在本機，讀稿建置跳過。')
  process.exit(0)
}

const fold = new Map()
for (const line of readFileSync(VARIANTS, 'utf8').split('\n')) {
  if (!line.trim() || line.startsWith('#')) continue
  const [canon, ...rest] = line.trim().split(/\s+/)
  for (const v of rest) fold.set(v, canon)
}
// 比對用的正規化只在讀取端，寫出去的正文保留底稿原字（~/.claude/rules/轉錄體例.md）
const norm = (s) =>
  [...s.replace(/[\s·、。，．,.:：;；|｜【】()（）「」『』〈〉《》—─\-]/g, '')]
    .map((ch) => fold.get(ch) ?? ch)
    .join('')

// 卷首的獻詞（萬紹章）與緣起（王聿均）也是全書的一部分，只是不在目次的 198 篇裡：
// 兩篇都沒有篇名行可切（切篇靠 piece_heads.json 從辨讀稿抽出的標題行），起訖頁在這裡
// 直接寫明。前置的頁碼另起一套，各自從第 1 頁數起，與正文那 745 頁不相干。
const FRONT_MATTER = [
  { id: 'ZJH-FM-001', title: '獻詞', author: '萬紹章', pdfPage: 2, endPdfPage: 8, bookStartPage: 1, frontMatter: true },
  { id: 'ZJH-FM-002', title: '緣起', author: '王聿均', pdfPage: 9, endPdfPage: 14, bookStartPage: 1, frontMatter: true },
]

const heads = [...FRONT_MATTER, ...JSON.parse(readFileSync(HEADS, 'utf8')).items]
const toc = JSON.parse(readFileSync(TOC, 'utf8')).items
const pageMap = JSON.parse(readFileSync(PAGE_MAP, 'utf8'))
const bookByPdf = new Map()
for (const it of pageMap.items) {
  const b = it.bookPage ?? it.bookPageInferred
  if (Number.isInteger(b)) bookByPdf.set(it.pdfPage, b)
}
// 缺頁歸給哪一篇，依 toc_index.json 現行的起頁自己算：page_map 的 gaps 裡那一欄記的是
// 2026-08-19 更正之前的起頁，照它歸會把原書 124 頁記到 ZJH-034 而不是 ZJH-033。
// 頁碼跳號仍留在 page_map；人工核定在篇外的頁，不當作該篇缺正文。
const boundaryReviews = JSON.parse(readFileSync('data/materials/speeches/boundary-reviews.json', 'utf8')).reviews
const nonBodyGaps = new Set(boundaryReviews.flatMap((review) => review.nonBodyGaps))
const missingByPiece = new Map()
for (const g of pageMap.gaps) {
  if (nonBodyGaps.has(g.bookPage)) continue
  let owner = null
  for (const t of toc) {
    if (t.bookStartPage <= g.bookPage) owner = t
    else break
  }
  if (!owner) continue
  missingByPiece.set(owner.id, [...(missingByPiece.get(owner.id) ?? []), g.bookPage])
}

// 部次名照原書的書眉寫法（沒有頓號），教／敎兩形都收；部次與部名之間辨讀稿有時多出
// 一兩個字元（【叁】教育言論、拾肆-追念師友），一併容許。
const headAlternatives = [...new Set(toc.map((t) => t.part))]
  .map((part) => {
    const [ordinal, name] = part.split('、')
    const names = name.includes('教') ? [name, name.replace('教', '敎')] : [name]
    // 序數的異體與常見誤認一併收：原書排叄而字元集寫叁，壹常被認成臺。
    const ords = [...new Set([ordinal, ordinal.replace('叁', '叄'), ordinal.replace('壹', '臺')])]
    return `【?(?:${ords.join('|')})】?[-—、,.\\s]{0,2}(?:${names.join('|')})`
  })
  .sort((a, b) => b.length - a.length)
const HEAD_IN_LINE = new RegExp(`(?:${headAlternatives.join('|')})`)

// 書眉與書根印在版心外的邊欄，辨識引擎有時把它們併進正文那一段。直排版的版心是等距的
// 欄，邊欄與版心之間空著一整欄：把一段的字按 x 分欄之後，開頭或結尾那一欄若只有幾個字、
// 而且與相鄰欄的距離超過欄距的 1.15 倍，那一欄就是邊欄，整欄丟掉。實測 p-517 的書根
// 「四八〇」在 x≈1971，正文最右欄在 x≈1858，欄距 88——邊欄離得比一欄還遠。
//
// 這一關不看文字長什麼樣，所以部次那個字被認錯（壹讀成壺、柒讀成粜）照樣攔得住；先前
// 只按「部次＋部名」的字面找邊欄，認錯就整段漏掉。
//
// 回傳留下來的字，以及留下來的第一個字的頂端 y 與最右欄的 x——縮排判定與欄序都要用它。
// 書眉是書名或部次名，書根是頁碼；兩者各自成行，辨讀稿裡的頁碼常認錯，只認長相
const RUNNING_HEAD = /^(朱家驊先生言論集|[壹貳叁肆伍陸柒捌玖拾][、\s]?.{0,12})$/

// 書眉印的是部次名或節名，兩者都在目次裡，所以認的是目次自己的字串，不是猜的字面。
// 只按「序數字＋名稱」的長相認，漏掉三種：序數被認成別的字（壹→臺）、序數整個沒被認出
// （只剩「教育言論」）、以及序數的異體（原書排的是叄，先前的字元集寫的是叁）。
// 判準改成：整段除掉序數、頁碼與分隔符之後，剩下的正好是目次裡的一個名稱。
const HEAD_NAMES = (() => {
  const names = new Set(['朱家驊先生言論集'])
  for (const t of toc) {
    for (const raw of [t.part, t.section, t.subsection]) {
      if (!raw) continue
      names.add(raw.includes('、') ? raw.split('、').slice(1).join('、') : raw)
    }
  }
  return new Set([...names].map((n) => n.replace(/[敎]/g, '教')))
})()

// 序數（中文數字與大寫數字）、頁碼的中文數字、以及分隔符都剝掉；辨讀常混的異體字先歸一。
const headKey = (t) =>
  t
    .replace(/[敎]/g, '教')
    .replace(/[叄参]/g, '叁')
    .replace(/[（(][一二三四五六七八九十]+[）)]/g, '')
    .replace(/^[壹貳叁肆伍陸柒捌玖拾臺壺粜一二三四五六七八九十]{1,3}/, '')
    .replace(/[〇一二三四五六七八九十百]+$/, '')
    .replace(/[、,.．・\s【】\-—]/g, '')

const isRunningHead = (t) => {
  const s = t.trim()
  if (!s || s.length > 16) return false
  const key = headKey(s)
  return key.length >= 2 && HEAD_NAMES.has(key)
}
const PAGE_NUMBER = /^[〇一二三四五六七八九十百0-9\s.,·]{1,6}$/

const COLUMN_TOLERANCE = 25
const MARGIN_GAP_RATIO = 1.15
const MARGIN_MAX_SYMBOLS = 14

const columnsOf = (syms) => {
  const cols = []
  for (const s of [...syms].sort((a, b) => b.cx - a.cx)) {
    const last = cols[cols.length - 1]
    if (last && Math.abs(last.cx - s.cx) <= COLUMN_TOLERANCE) {
      last.items.push(s)
      last.cx = (last.cx * (last.items.length - 1) + s.cx) / last.items.length
    } else cols.push({ cx: s.cx, items: [s] })
  }
  return cols
}

// 幾何上像邊欄的欄，內容帶句讀的不丟：書眉是部次名、書根是頁碼，兩者都不帶句讀。
// 原書 256 頁「使哲學『活』起來。」的「起來。」自成段末一欄，距鄰欄 103.5px、欄距
// 中位數 89.9，比值 1.1512 剛好壓過門檻，整欄被當書根丟掉——而 p-517 真書根「四八〇」
// 的比值也只有 1.28，純幾何分不開這兩種。這道否決不看字認得對不對，只看有沒有句讀，
// 部次的字被認錯照樣攔得住，原設計不變。
const MARGIN_VETO = /[。！？；，、：」』]/
const colText = (col) => col.items.map((s) => s.text).join('')
// 段末溢到下一欄的半條欄不是書根。原書 237 頁的「學。」自成一欄（GCV 把句號斷進另一個
// block，欄裡只剩一個「學」），距鄰欄 105.4px、欄距中位數 88.5，比值 1.19 壓過門檻，
// 整欄連同段末那個字一起被丟，段末的句號跟著不見。判準與跨頁接回那一關相同：中文的
// 段落不會停在「復」「將」這種字上，前面幾欄的末字沒有句讀時，最後那一欄是這一段的
// 下半截，不是書根。前面幾欄已經以句讀收尾的（原書 137 頁小標「六　注重專科學校」
// 前面那一段），照舊按幾何丟。
const TAIL_CLOSED = /[。！？；：、，」』）]$/
const dropMarginColumns = (syms) => {
  let cols = columnsOf(syms)
  if (cols.length < 3) return { syms, dropped: 0 }
  let dropped = 0
  for (let round = 0; round < 3 && cols.length >= 3; round += 1) {
    const gaps = []
    for (let i = 1; i < cols.length; i += 1) gaps.push(cols[i - 1].cx - cols[i].cx)
    const pitch = [...gaps].sort((a, b) => a - b)[Math.floor(gaps.length / 2)]
    if (!pitch) break
    const head = cols[0]
    const tail = cols[cols.length - 1]
    if (head.items.length <= MARGIN_MAX_SYMBOLS && gaps[0] > pitch * MARGIN_GAP_RATIO
      && !MARGIN_VETO.test(widen(colText(head)))) {
      dropped += head.items.length
      cols = cols.slice(1)
      continue
    }
    // 直排一欄之內的閱讀順序是由上往下，而 columnsOf 收字的順序跟著辨識結果走，
    // 整欄接起來的字串末尾不是讀到的最後一個字。前一欄真正的末字要按 y 取。
    const prev = cols[cols.length - 2]
    const lastRead = [...prev.items].sort((a, b) => (a.top ?? 0) - (b.top ?? 0)).at(-1)
    const kept = widen(lastRead?.text ?? '')
    // 段末的下半截從欄頂起排，小標與書根低幾個字（原書 137 頁的「六　注重專科學校」）。
    const topOf = (list) => Math.min(...list.map((s) => s.top ?? Infinity))
    const continued = topOf(tail.items) <= topOf(cols.slice(0, -1).flatMap((c) => c.items)) + INDENT_MIN
    if (tail.items.length <= MARGIN_MAX_SYMBOLS && gaps[gaps.length - 1] > pitch * MARGIN_GAP_RATIO
      && (TAIL_CLOSED.test(kept) || !continued)
      && !MARGIN_VETO.test(widen(colText(tail)))) {
      dropped += tail.items.length
      cols = cols.slice(0, -1)
      continue
    }
    break
  }
  const keep = new Set(cols.flatMap((c) => c.items))
  return { syms: syms.filter((s) => keep.has(s)), dropped }
}

// 詞距只補在拉丁字母、數字與它們的標點之間：直排的漢字之間辨識結果也常標 SPACE，
// 照補就會把整段中文拆成一個字一個空格。
const LATINISH = /[A-Za-z0-9À-ɏ.,;:'’\-]/
// honor 為真時（只在 shapeParagraph 出最後的正文時），敬稱之前的空位補一個全形空格。原書在敬稱前空一格
// （挪抬），那一格在辨讀結果裡不是字元，只在版面上：同一欄內相鄰兩個符號的中心距落在欄字距的 HONOR_GAP_MIN 到
// HONOR_GAP_MAX 倍，而後面接的是 HONOR_HEAD 的敬稱。其餘的空位（字距同樣大）可能是掉字，不補。
// 其他呼叫端拿字串索引去對符號序，不能插字，所以預設不補。
const HONOR_GAP_MIN = 1.5
const HONOR_GAP_MAX = 3.2
const HAN = /[\u3400-\u9fff\uf900-\ufaff]/
const honorGapAt = (list, i) => {
  const s = list[i]
  const next = list[i + 1]
  if (!next || s.nextSym !== next || !(s.gapNext >= HONOR_GAP_MIN && s.gapNext < HONOR_GAP_MAX)) return false
  if (!HAN.test(s.text.slice(-1)) && !/[」』）)，。、；：！？]/.test(s.text.slice(-1))) return false
  return HAN.test(next.text[0]) && HONOR_HEAD.test(list.slice(i + 1, i + 7).map((x) => x.text).join(''))
}
const joinSyms = (list, honor = false) => {
  let out = ''
  for (let i = 0; i < list.length; i += 1) {
    out += list[i].text
    const next = list[i + 1]
    if (list[i].space && next && LATINISH.test(list[i].text.slice(-1)) && LATINISH.test(next.text[0])) out += ' '
    else if (honor && honorGapAt(list, i)) out += '\u3000'
  }
  return out
}

const symbolsOf = (par) => {
  const list = symbolsRaw(par)
  // 同一欄內相鄰兩個符號的中心距除以該段的欄字距（中位數），就是兩字之間隔了幾格；
  // 敬稱前的空位（見 joinSyms）靠它認。換欄、倒著走的不算。
  const steps = []
  for (let i = 0; i + 1 < list.length; i += 1) {
    const dy = list[i + 1].cy - list[i].cy
    if (Math.abs(list[i + 1].cx - list[i].cx) < 30 && dy > 0) steps.push(dy)
  }
  steps.sort((a, b) => a - b)
  const pitch = steps.length >= 3 ? steps[Math.floor(steps.length / 2)] : 0
  for (let i = 0; i + 1 < list.length; i += 1) {
    const dy = list[i + 1].cy - list[i].cy
    if (pitch > 0 && Math.abs(list[i + 1].cx - list[i].cx) < pitch * 0.5 && dy > 0) {
      list[i].gapNext = dy / pitch
      list[i].nextSym = list[i + 1]
    }
  }
  return list
}
const symbolsRaw = (par) =>
  par.words.flatMap((w) =>
    w.symbols.map((sym) => {
      const v = sym.boundingBox?.vertices ?? []
      const xs = v.map((q) => q.x ?? 0)
      const ys = v.map((q) => q.y ?? 0)
      return {
        text: sym.text,
        cy: ys.length ? (Math.min(...ys) + Math.max(...ys)) / 2 : 0,
        // 拉丁文的詞距在辨識結果裡不是一個字元，是這個符號的 detectedBreak；只取符號的
        // 文字就會把「Academia Sinica」黏成一個詞（歌德那首詩整行黏成一串也是這個原因）。
        space: ['SPACE', 'EOL_SURE_SPACE'].includes(sym.property?.detectedBreak?.type ?? ''),
        cx: xs.length ? (Math.min(...xs) + Math.max(...xs)) / 2 : 0,
        top: ys.length ? Math.min(...ys) : null,
      }
    }),
  )

// 書眉與書根按整頁的欄位判，不按辨識結果分出來的段判。上面 dropMarginColumns 是一段一段看的，
// 兩種情形它看不到：段裡只有兩欄（原書 80 頁節名「四、地質研究所」與書眉「朱家驊先生言論集」
// 被併成一段，欄數不足三就整段跳過），以及書眉帶頓號（「拾壹、專論」的頓號被 MARGIN_VETO 當成
// 句讀，整欄留下）。這裡先把全頁的字按 x 分欄，版心取字數二十以上的欄；版心兩側最外的欄，
// 字數在 MARGIN_MAX_SYMBOLS 以內、離版心超過欄距的 1.15 倍、而且從版心上緣以下起排的
// （續段的下半截一律從版心上緣起排，書眉低兩三格、書根在頁底），再看字面是不是邊欄才會有的
// 長相：書名、大寫序數起頭的部次名（正文的節次用一二三或甲乙丙，大寫序數只出現在書眉）、
// 或落在頁面下半的頁碼。節名「四、地質研究所」與書眉離版心的距離差不多（各 1.5 與 1.75 個
// 欄距），單靠幾何分不開，字面這一道是必要的。
//
// 2026-09-10 補這一道判定之前，這一族靠五篇的人工校訂表逐條改（ZJH-023、032、164、165、176），
// 每一條都是站主在站上讀到才發現的。
const UPPER_ORDINAL = /^[壹貳叁叄參参肆伍陸柒捌玖拾臺壺粜]{1,2}[、\s]?/
const BOOK_TITLE = /^朱家.先生言.集/
const FOLIO = /^[〇一二三四五六七八九十百0-9]{1,4}[^〇一二三四五六七八九十百0-9]?$/
const HEAD_INITIALS = new Set([...HEAD_NAMES].map((n) => n[0]))
const marginColumnSymbols = (syms, page) => {
  const banned = new Set()
  const cols = columnsOf(syms)
  const dense = cols.filter((c) => c.items.length >= 20)
  if (cols.length < 3 || dense.length < 2) return banned
  const gaps = dense.slice(1).map((c, i) => dense[i].cx - c.cx)
  const pitch = [...gaps].sort((a, b) => a - b)[Math.floor(gaps.length / 2)]
  const pageTop = Math.min(...dense.flatMap((c) => c.items.map((s) => s.top ?? Infinity)))
  const height = page?.height ?? 3148
  const right = dense[0].cx
  const left = dense[dense.length - 1].cx
  const debug = (process.env.ZJH_MARGIN_DEBUG ?? '').split(',').map(Number).includes(page?.__n ?? -1)
  // 書根比書眉往版心縮二三十像素（實測六頁都是 98–102，門檻 101–102），同一側已經認出
  // 一條邊欄之後，與它相距 60 以內的下一欄視同同一條邊欄，不再看離版心多遠。
  const isMargin = (col, why, anchor) => {
    const items = [...col.items].sort((a, b) => (a.top ?? 0) - (b.top ?? 0))
    const top = items[0].top ?? 0
    const text = widen(items.map((s) => s.text).join('')).trim()
    const beyond = col.cx > right ? col.cx - right : left - col.cx
    const sameBand = anchor !== null && Math.abs(col.cx - anchor) <= 60
    const verdict = (() => {
      if (col.items.length > MARGIN_MAX_SYMBOLS) return '字數超過邊欄上限'
      if (!sameBand && beyond < pitch * MARGIN_GAP_RATIO) return `離版心 ${beyond.toFixed(0)} 不到欄距 ${pitch.toFixed(1)} 的 1.15 倍`
      if (top <= pageTop + INDENT_MIN) return '從版心上緣起排，是續段的下半截'
      if (BOOK_TITLE.test(text)) return true
      if (FOLIO.test(text) && top > height / 2) return true
      const m = UPPER_ORDINAL.exec(text)
      if (m) {
        const rest = text.slice(m[0].length)
        return rest.length === 0 || HEAD_INITIALS.has(rest[0]) ? true : '大寫序數之後不是部名'
      }
      if (isRunningHead(text.replace(/[〇一二三四五六七八九十百0-9]+$/, ''))) return true
      return '字面不像書眉、書根或頁碼'
    })()
    if (debug) console.error(`  ${why} x=${col.cx.toFixed(0)} n=${col.items.length} top=${top} 「${text}」 → ${verdict === true ? '邊欄' : verdict}`)
    return verdict === true
  }
  if (debug) console.error(`p-${page.__n} 版心 ${left.toFixed(0)}–${right.toFixed(0)} 欄距 ${pitch.toFixed(1)} 上緣 ${pageTop}`)
  // 兩側各從最外那一欄往內看，最多兩欄；碰到不是邊欄的（節名）就停
  const sides = [cols.filter((c) => c.cx > right), cols.filter((c) => c.cx < left).reverse()]
  for (const side of sides) {
    let anchor = null
    for (const col of side.slice(0, 2)) {
      if (!isMargin(col, side === sides[0] ? '右側' : '左側', anchor)) break
      for (const s of col.items) banned.add(s)
      anchor = col.cx
    }
  }
  return banned
}

const readParagraph = (syms, banned) => {
  const raw = joinSyms(syms)
  const afterPage = syms.filter((s) => !banned.has(s))
  // 先按整頁的欄位丟邊欄，再按段內的座標丟整條邊欄，最後按字面補一刀：書眉與正文擠在
  // 同一欄的少數頁靠後者
  let { syms: kept, dropped } = dropMarginColumns(afterPage)
  dropped += syms.length - afterPage.length
  const text0 = joinSyms(kept)
  const m = text0.trim().length > 14 ? HEAD_IN_LINE.exec(text0) : null
  if (m) {
    const band = kept.slice(m.index, m.index + m[0].length).map((s) => s.cx)
    const lo = Math.min(...band) - 60
    const hi = Math.max(...band) + 60
    const before = kept.length
    kept = kept.filter((s, i) => {
      if (i >= m.index && i < m.index + m[0].length) return false
      return s.cx < lo || s.cx > hi
    })
    dropped += before - kept.length
  }
  return { syms: kept, dropped, raw }
}

// 一段留下來的字算出前端要的欄位
const shapeParagraph = (kept) => {
  const tops = kept.map((s) => s.top).filter((y) => y !== null)
  return {
    text: joinSyms(kept, true).trim(),
    firstTop: tops.length ? tops[0] : null,
    minTop: tops.length ? Math.min(...tops) : null,
    headX: kept.length ? Math.max(...kept.map((s) => s.cx)) : 0,
    tailX: kept.length ? Math.min(...kept.map((s) => s.cx)) : 0,
  }
}

// PDF 342–346 各有兩份辨讀結果，取哪一份登記在 duplicate-pages.json，裁圖那幾支程式讀的是
// 同一份。先前這裡靠 readdirSync 的順序挑，挑到的與裁圖那邊不是同一個檔。
const canonicalJson = new Map(
  JSON.parse(readFileSync(DUPES, 'utf8')).items.map((d) => [d.pdfPage, d.canonical]),
)
const pageFiles = new Map()
for (const f of readdirSync(JSON_DIR)) {
  const n = Number(f.match(/(\d+)\.json$/)?.[1])
  if (!Number.isInteger(n)) continue
  if (canonicalJson.has(n)) {
    if (f === canonicalJson.get(n)) pageFiles.set(n, f)
    continue
  }
  if (pageFiles.has(n)) throw new Error(`PDF ${n} 有兩份辨讀結果而 ${DUPES} 沒有登記：${pageFiles.get(n)}／${f}`)
  pageFiles.set(n, f)
}

const pages = new Map()
let marginStripped = 0
for (const [n, f] of [...pageFiles].sort((a, b) => a[0] - b[0])) {
  const doc = JSON.parse(readFileSync(join(JSON_DIR, f), 'utf8'))
  const page = doc.fullTextAnnotation?.pages?.[0]
  const parSyms = (page?.blocks ?? []).flatMap((b) => (b.paragraphs ?? []).map(symbolsOf))
  if (page) page.__n = n
  const banned = marginColumnSymbols(parSyms.flat(), page)
  const read = []
  for (const syms of parSyms) {
    const p = readParagraph(syms, banned)
    if (p.syms.length) read.push(p)
  }
  // 書眉與書根各自成段時，它們的 x 就把這一頁的邊欄位置指出來了；同一條欄上的字，
  // 不管落在哪一段，都是邊欄。上面按欄距判的那一關漏掉的（欄距差得不夠遠）由這一關收。
  // 只認落在版面最外側的：正文裡也有整段只有幾個數字的（節次、條號），拿它當邊欄會
  // 把整條版心當成邊欄刷掉
  const outer = (page?.width ?? 2262) * 0.15
  const bands = read
    .filter((p) => {
      const t = p.syms.map((s) => s.text).join('').trim()
      if (!t || !(RUNNING_HEAD.test(t) || PAGE_NUMBER.test(t))) return false
      const cx = p.syms.map((s) => s.cx)
      const mid = (Math.min(...cx) + Math.max(...cx)) / 2
      return mid < outer || mid > (page?.width ?? 2262) - outer
    })
    .map((p) => {
      const cx = p.syms.map((s) => s.cx)
      return [Math.min(...cx) - 30, Math.max(...cx) + 30]
    })
  const paras = []
  for (const p of read) {
    let kept = p.syms
    if (bands.length) {
      const onBand = (x) => bands.some(([lo, hi]) => x >= lo && x <= hi)
      const inside = kept.filter((s) => onBand(s.cx))
      // 整段都在邊欄上的是書眉或書根本身，留給 chrome() 整段丟；只剔部分併進正文的
      if (inside.length && inside.length < kept.length) {
        kept = kept.filter((s) => !onBand(s.cx))
        p.dropped += inside.length
      }
    }
    if (p.dropped > 0 && p.raw.trim()) marginStripped += 1
    const shaped = shapeParagraph(kept)
    if (shaped.text) paras.push(shaped)
  }
  // 直排右起：辨識結果的段落順序不可靠（實測 p-518 有一個單獨的「。」排在整頁最前面），
  // 依每段最右一欄的 x 由大到小重排，就是原書的閱讀順序。
  // 同一條欄被辨識結果切成兩段時（原書 238 頁的「第一、調整院系⋯⋯及實施二部制教學」與
  // 「專科以上學校在地理上的分佈，已乘復員的時」排在同一欄），兩段的 headX 只差幾個像素，
  // 光比 x 定不出先後，後半段會排到下一欄之後，接出來的句子從中間斷開（「二部制教學侯，
  // 做了一番調整的工作」）。x 落在同一欄的，改比欄內的起點高度。
  // 欄內的高度只拿來分同一條欄裡的兩段，而且兩段都要整段落在那一條欄上：跨欄的段落
  // 起點高度是它最右一欄的高度，拿去跟一條窄欄比，會把小標與表格欄排到別人中間
  // （原書 35 頁的「六　注重專科學校」曾被接到前一段的末尾）。只有標點的那一段也不參加，
  // 它落在哪一欄由排版決定，拿它的高度去比會把「！。」這種連用的收尾符號推到下一段開頭。
  const oneColumn = (p) => Math.abs(p.headX - p.tailX) <= COLUMN_TOLERANCE
    && /[\u4e00-\u9fff\uf900-\ufaff]/.test(p.text)
  paras.sort((a, b) => (Math.abs(b.headX - a.headX) <= COLUMN_TOLERANCE && oneColumn(a) && oneColumn(b)
    ? (a.minTop ?? 0) - (b.minTop ?? 0)
    : b.headX - a.headX))
  // 版心上緣：全頁留下來的字裡最高的那一個。書眉在外側邊欄、書根在版心下方，
  // 兩者的頂端都比正文低，不會把這條線拉上去。
  const tops = paras.map((p) => p.minTop).filter((y) => y !== null)
  const pageTop = tops.length ? Math.min(...tops) : 0
  for (const p of paras) p.indented = p.firstTop === null || p.firstTop - pageTop >= INDENT_MIN
  pages.set(n, paras)
}
console.log(`書眉或書根併進正文段的 ${marginStripped} 段已剔除邊欄的字`)


// 標點歸位（半形轉全形、引號、句號串與重出）在 lib/punctuation.mjs，與年表產線共用同一份。

// 掃描件上的墨點、勾記與污損被辨識成 ⚫ ✓ ○ ① 這類符號，落到站上是一個畫不出來的字。
// 漢字、假名、拉丁字母、數字與常用標點以外的一律剔除。大括號與直槓在正文裡沒有用處
// （實測全書 68 處全是污損與書根碎片），一併剔除。
const NOISE = /[^　-〿぀-ヿ一-鿿豈-﫿＀-￯ -~À-ɏ]|[{}|]/g

const chrome = (line) => !line || RUNNING_HEAD.test(line) || PAGE_NUMBER.test(line) || isRunningHead(line)

// 標題行在該頁的位置：拿正文那一行的原字去找，找不到就退回頁首
const titleLineIndex = (pdfPage, titleInText) => {
  const lines = pages.get(pdfPage) ?? []
  if (!titleInText) return 0
  const key = norm(titleInText)
  const exact = lines.findIndex((l) => norm(l.text).startsWith(key))
  if (exact >= 0) return exact
  const loose = lines.findIndex((l) => norm(l.text).includes(key.slice(0, Math.min(8, key.length))))
  return loose >= 0 ? loose : 0
}

// 人工校訂表：一篇一檔，每行「誤 TAB 正 TAB 原書頁 TAB 註記」。年譜早有這一層
// （data/materials/chronology/corrections/pg-NN.tsv），言論集的讀稿先前沒有——回原頁圖
// 核出來的錯字沒有地方記，也改不進去。單位是篇不是頁，所以檔名用篇號，核對所依的
// 原書頁另記一欄。表在切完篇、跑完所有自動清理之後才套用，第一欄寫的因此是站上那個樣子。
// 逐頁核過的篇：登記在 reviewed.json，一篇一條，記核過的起訖頁與作法。狀態由這份清單
// 決定，不由校訂表的條數推——改了幾個字與「每一頁都比對過」是兩件事。
const reviewed = new Map(
  JSON.parse(readFileSync(REVIEWED, 'utf8')).items.map((r) => [r.pieceId, r]),
)

// 原書排成詩行的段落：ZJH-160 半篇是譯詩，每一行在原書各起一欄，接排下去就成了散文。
// 哪幾段是詩行記在 verse.json，一組記第一行的原文與行數；這裡換算成段號寫進讀稿。
// 用原文而不用段號當鑰匙：校訂表切段會改變段號，原文不會。
// 編者註：data/materials/speeches/editor-notes.tsv，一條一列（pieceId、anchor、note、basis）。原書文字照錄不改，
// 疑誤處以編者註說明（2026-12-14 起，首條為 ZJH-196「章習齋」）。anchor 須在校訂後的讀稿剛好出現一次，
// 換算成 {n, para, start, end, note} 寫進讀稿的 notes，前端照校勘註的同一套標記顯示。basis 不上站。
const EDITOR_NOTES = new Map()
{
  const lines = readFileSync('data/materials/speeches/editor-notes.tsv', 'utf8').split('\n').filter((l) => l.trim() && !l.startsWith('#'))
  const cols = lines.shift().split('\t')
  for (const l of lines) {
    const r = Object.fromEntries(cols.map((c, i) => [c, (l.split('\t')[i] ?? '').trim()]))
    if (!r.anchor || !r.note) throw new Error(`editor-notes.tsv：${r.pieceId} 缺 anchor 或 note`)
    if (!EDITOR_NOTES.has(r.pieceId)) EDITOR_NOTES.set(r.pieceId, [])
    EDITOR_NOTES.get(r.pieceId).push(r)
  }
}
const editorNotesFor = (id, paragraphs) =>
  (EDITOR_NOTES.get(id) ?? []).map((r) => {
    const hits = []
    paragraphs.forEach((t, para) => { let k = t.indexOf(r.anchor); while (k >= 0) { hits.push({ para, start: k }); k = t.indexOf(r.anchor, k + 1) } })
    if (hits.length !== 1) throw new Error(`editor-notes.tsv：${id}「${r.anchor}」在讀稿出現 ${hits.length} 次，須剛好一次`)
    return { para: hits[0].para, start: hits[0].start, end: hits[0].start + r.anchor.length, anchor: r.anchor, note: r.note, kind: 'editor' }
  }).sort((a, b) => a.para - b.para || a.start - b.start).map((x, i) => ({ n: i + 1, ...x }))

const verseGroups = new Map(
  JSON.parse(readFileSync(VERSE, 'utf8')).items.map((v) => [v.pieceId, v.stanzas]),
)

const verseParagraphs = (id, paragraphs) => {
  const stanzas = verseGroups.get(id)
  if (!stanzas) return undefined
  const out = []
  for (const st of stanzas) {
    const hits = paragraphs.reduce((acc, t, k) => (t === st.first ? [...acc, k] : acc), [])
    if (hits.length !== 1) {
      throw new Error(`${VERSE}：${id}「${st.first}」命中 ${hits.length} 段，須剛好 1 段`)
    }
    const from = hits[0]
    if (from + st.lines > paragraphs.length) {
      throw new Error(`${VERSE}：${id}「${st.first}」往下 ${st.lines} 行超出全篇段數`)
    }
    for (let k = from; k < from + st.lines; k += 1) out.push(k)
  }
  return out.sort((a, b) => a - b)
}

const readCorrections = (id) => {
  const file = join(CORR_DIR, `${id}.tsv`)
  if (!existsSync(file)) return []
  const out = []
  readFileSync(file, 'utf8').split('\n').forEach((raw, i) => {
    const line = raw.replace(/\r$/, '')
    if (!line.trim() || line.startsWith('#')) return
    const [wrong, right, page, note] = line.split('\t')
    if (!wrong || right === undefined || !page) {
      throw new Error(`${file}:${i + 1} 格式不對，應為「誤<TAB>正<TAB>原書頁<TAB>註記」`)
    }
    out.push({ wrong, right, bookPage: Number(page), note, at: `${file}:${i + 1}` })
  })
  return out
}

// 正文的版本代號：拿全篇正文算一個短雜湊。內容一樣就一樣，改一個字就換一個。
const textVersion = (paragraphs) =>
  createHash('sha256').update(paragraphs.join('\u0000')).digest('hex').slice(0, 12)

// 校訂跨段用「¶」標出段界。辨識稿在換欄處掉掉頭一兩個字時（原書 508 頁「變陣地戰爲運動
// 戰，形勢迥異」掉了「戰，」），掉字的位置正好是判斷分段的依據——後面那一欄的第一個字
// 因此看起來像縮排，一句話被切成兩段。這種校訂的誤欄寫成「爲運動¶形勢迥異」，正欄寫成
// 「爲運動戰，形勢迥異」，套用時兩段接回一段。
//
// 反過來把一段切成兩段也用同一個記號，寫在正欄：ZJH-160 的譯詩每一行在原書各起一欄，
// 而引語「他譯的是：」與第一行之間辨讀稿沒有分段，誤欄寫「誰不曾含着眼淚咽他的飯，」、
// 正欄寫「¶誰不曾含着眼淚咽他的飯，」。兩欄任一欄帶記號，套用的程序就相同：把全篇接成
// 一個字串再改，接段與切段都在那個字串上完成。
const PARA_MARK = '¶'

// 校訂範圍內的敬空（gap）位置怎麼挪：r 是它到範圍起點的距離。落在沒改的前綴裡就不動，落在沒改的後綴裡
// 隨長度差平移，落在改過的中段則貼到中段起點。
const moveGap = (r, wrong, right) => {
  let pre = 0
  while (pre < wrong.length && pre < right.length && wrong[pre] === right[pre]) pre += 1
  let suf = 0
  while (suf < wrong.length - pre && suf < right.length - pre && wrong.at(-1 - suf) === right.at(-1 - suf)) suf += 1
  // 敬空在敬稱之前：正好落在前綴與後綴交界時，歸後綴（跟著敬稱走）
  if (r >= wrong.length - suf) return r + right.length - wrong.length
  if (r <= pre) return r
  return pre
}

// 一條校訂在該篇的哪一段、哪個字元位置。命中零次或多次都中止：安靜地改錯地方，
// 比不改更難發現。
const locate = (paragraphs, wrong) => {
  const hits = []
  paragraphs.forEach((para, k) => {
    let from = 0
    for (;;) {
      const at = para.indexOf(wrong, from)
      if (at < 0) break
      hits.push({ para: k, offset: at })
      from = at + 1
    }
  })
  return hits
}

// 命中的位置落在哪一頁：pageBreaks 記著每一頁從哪一段的哪個字元起。
const pageAt = (pageBreaks, para, offset) => {
  let cur = null
  for (const b of pageBreaks) {
    if (b.gap) continue
    if (b.para < para || (b.para === para && b.offset <= offset)) cur = b
  }
  return cur?.bookPage ?? null
}

rmSync(OUT_DIR, { recursive: true, force: true })
mkdirSync(OUT_DIR, { recursive: true })

const byId = new Map(toc.map((t) => [t.id, t]))
const index = []
let totalChars = 0
let joined = 0
let marginLeftovers = 0
let movedMarks = 0
let ellipses = 0
let corrected = 0

for (let i = 0; i < heads.length; i += 1) {
  const h = heads[i]
  const next = heads[i + 1]
  const meta = byId.get(h.id)
  // 前置兩篇沒有篇名行，從該頁第一段起；直排的大字篇名被辨讀成一個字一段，
  // 底下那道「只有一個漢字的段落丟掉」的關卡會把它們清掉。
  const startIdx = h.frontMatter ? -1 : titleLineIndex(h.pdfPage, h.titleInText)
  const endPdf = h.endPdfPage ?? h.pdfPage
  const endIdx =
    next && next.pdfPage === endPdf ? titleLineIndex(next.pdfPage, next.titleInText) : Infinity

  const paragraphs = []
  const pageBreaks = []
  let pendingMark = null
  const bookPages = []
  let noiseRemoved = 0
  for (let p = h.pdfPage; p <= endPdf; p += 1) {
    const lines = pages.get(p) ?? []
    // 標題行由前端另外呈現，正文從它底下起；題下若另起一行寫場合（「在中央紀念週講」
    // 「於重慶」），那一行也是題下資訊，一併跳過
    let skip = startIdx + 1
    if (p === h.pdfPage && h.occasion) {
      const line = lines[skip]?.text ?? ''
      if (line && norm(line).includes(norm(h.occasion)) && line.length <= h.occasion.length + 6) skip += 1
    }
    const from = p === h.pdfPage ? skip : 0
    const to = p === endPdf ? Math.min(lines.length, endIdx) : lines.length
    const body = lines.slice(from, to).filter((l) => !chrome(l.text))
    const cleaned = body
      .map((l) => {
        const t = l.text.replace(NOISE, '')
        noiseRemoved += l.text.length - t.length
        return { text: widen(t).trim(), indented: l.indented }
      })
      // 掃描件上的髒點被辨識成一兩個拉丁字母或符號，自成一段（實測原書 573、585、616
      // 三頁各留下一個 f、}、n）。不含漢字又短的整段丟掉；只有標點的那一段是上一段
      // 末尾被切出來的收尾符號（原書 481 的句號），留著但不讓它自成一段。
      // 邊欄與掃描髒點留下來的碎片，在剔過雜訊字元之後才看得出長相，所以這一關放在清理之後：
      // 書眉與書根整段（上一關按原字判，遇到雜訊字元夾在中間就認不出來）、只剩一個漢字的
      // 段（邊欄的字被切成一欄一字，正文沒有一個字自成一段）、以及不含漢字又短的段
      // （110K、GDGY、Ol!! 這類髒點；歌德那幾行拉丁文詩每行都在十二字以上，不會被誤刪）。
      .filter((l) => {
        if (!l.text) return false
        if (isRunningHead(l.text)) return false
        const cjk = /[\u4e00-\u9fff\uf900-\ufaff]/.test(l.text)
        if (!cjk) return l.text.length >= 12 || /^[\u3000-\u303f\uff00-\uffef]+$/.test(l.text)
        return [...l.text].length > 1
      })
      .map((l) => (/^[\u3000-\u303f\uff00-\uffef]+$/.test(l.text) ? { ...l, indented: false, tail: true } : l))
    if (!cleaned.length) continue

    // 原書頁碼由該篇目次所載的起頁往後數，不取 page_map 的推定值：目次那一欄逐欄核過，
    // 而 page_map 在讀不出頁碼的區段是拿相鄰頁的偏移推的，缺頁的位置一旦定得不準就整段偏一頁。
    // 兩者不一致時記下來，該頁的頁碼標為推定。
    const base = meta?.bookStartPage ?? h.bookStartPage ?? null
    const derived = base === null ? null : base + (p - h.pdfPage)
    // 前置的頁碼自成一套，page_map 記的是正文那一套，兩者不能互相對照
    const fromMap = h.frontMatter ? null : (bookByPdf.get(p) ?? null)
    const bookPage = derived ?? fromMap
    bookPages.push(bookPage)
    const brk = { bookPage, para: 0, offset: 0 }
    if (derived !== null && fromMap !== null && derived !== fromMap) {
      brk.status = '推定'
      brk.note = `page_map 由相鄰頁推得 ${fromMap}，本檔取目次起頁往後數的 ${derived}`
    }

    for (let k = 0; k < cleaned.length; k += 1) {
      const line = { ...cleaned[k] }
      // 該頁第一段沒有縮排，表示它是上一頁那一段的下半截，接回去；篇的第一段不接
      // 縮排是幾何判準，遇到整段低兩格的引文就會失效：原書 2 頁末「預薦足下擔任教職，將」
      // 接 3 頁首「來當由翁兄逕行接洽之」，續頁首行的 y 落在縮排的位置，於是被判成新段。
      // 中文的段落不會停在「將」「對陳君」這種字上，所以前一段結尾沒有標點時一律接回，
      // 這一條比縮排可靠。
      const unfinished = paragraphs.length > 0 && !/[。！？；：、，」』）]$/.test(paragraphs[paragraphs.length - 1])
      const continues = k === 0 && paragraphs.length > 0 && (!line.indented || unfinished)
      // 直排右起，一段的最後若只剩一個句號，它常被排到別的位置：辨讀稿有時把它切成
      // 單獨一段（原書 481 頁），有時把它讀成次頁第一行的開頭（原書 105 頁）。兩種都
      // 不能就地接上去——那一段可能還沒接完，接了就落在句子中間（「發起組設中央研。
      // 究院籌備委員會」）。改成記著，等該段真的結束再補到段末。
      if (continues && pendingMark && pendingMark.para === paragraphs.length - 1) {
        paragraphs[pendingMark.para] = paragraphs[pendingMark.para].slice(0, -pendingMark.text.length)
        for (const b of pageBreaks) {
          if (b.para === pendingMark.para && b.offset > paragraphs[b.para].length) b.offset = paragraphs[b.para].length
        }
        pendingMark = { ...pendingMark, para: null }
      }
      if (k === 0) {
        brk.para = continues ? paragraphs.length - 1 : paragraphs.length
        brk.offset = continues ? paragraphs[paragraphs.length - 1].length : 0
        pageBreaks.push(brk)
      }
      if (k === 0 && continues) {
        // 續頁第一行若以標點開頭，那個標點是頁首的污損：直排鉛印避頭點，句號與逗號
        // 不排在行首（原書 104 頁末「⋯發起組設中央研」接 105 頁首，辨讀稿在「究院」
        // 前面多讀出一個句號）。
        // 續頁第一行若以句號開頭，那個句號是上一段的結尾被排到這裡：直排鉛印避頭點，
        // 句號不排在行首。頓號與逗號不動——原書 481 頁「講演、著述」的頓號也落在這個
        // 位置，而它是句子中間真正的標點。
        const head = line.text[0]
        if (head && /[。.]/.test(head)) {
          line.text = line.text.slice(1)
          pendingMark = { text: '。', para: paragraphs.length - 1 }
        }
        paragraphs[paragraphs.length - 1] += line.text
        joined += 1
      } else if (line.tail && paragraphs.length) {
        paragraphs[paragraphs.length - 1] += line.text
        pendingMark = { text: line.text, para: paragraphs.length - 1 }
      } else if (k === 0 || line.indented) {
        // 前一段到此結束：欠著的句號補到它的末尾（末尾已有標點就不補）
        if (pendingMark && paragraphs.length) {
          const prev = paragraphs.length - 1
          if (!/[。！？；：，、「『（）」』]$/.test(paragraphs[prev])) {
            paragraphs[prev] += pendingMark.text
            movedMarks += 1
          }
          pendingMark = null
        }
        paragraphs.push(line.text)
      } else {
        paragraphs[paragraphs.length - 1] += line.text
      }
    }
  }

  // 篇的最後一段也要補
  if (pendingMark && paragraphs.length) {
    const last = paragraphs.length - 1
    if (!/[。！？；：，、「『（）」』]$/.test(paragraphs[last])) {
      paragraphs[last] += pendingMark.text
      movedMarks += 1
    }
  }

  // 行尾的標點在切行的當下看不到右鄰居（「⋯眞知眞理,」接下一行的「而不問其他。」），
  // 接完再走一次
  for (let k = 0; k < paragraphs.length; k += 1) paragraphs[k] = widen(paragraphs[k])

  // 刪節號與重出的句號在接完之後才看得出長相（一串點常跨兩行）。這一關會改變段落的
  // 長度，頁碼記的是字元位置，落在改動點之後的要跟著移。
  for (let k = 0; k < paragraphs.length; k += 1) {
    const fix = dots(paragraphs[k])
    if (!fix.changed) continue
    for (const b of pageBreaks) if (b.para === k) b.offset = fix.at(b.offset)
    paragraphs[k] = fix.text
    ellipses += fix.changed
  }

  // 直排鉛印避頭點：逗號、句號這一類不排在一行的開頭，更不會是一段的開頭。以標點起頭的
  // 段落是上一段被切開了（原書 267 頁「⋯無事可幹呢」與它前面那半段），接回上一段。
  // 縮排那一關看的是幾何位置，遇到該頁第一行剛好落在縮排的高度就會判成新段。
  for (let k = paragraphs.length - 1; k > 0; k -= 1) {
    if (!/^[，、。；：？！]/.test(paragraphs[k])) continue
    const head = paragraphs[k - 1].length
    paragraphs[k - 1] += paragraphs[k]
    paragraphs.splice(k, 1)
    for (const b of pageBreaks) {
      if (b.para === k) { b.para = k - 1; b.offset += head } else if (b.para > k) b.para -= 1
    }
    joined += 1
  }

  // 邊欄的字與正文擠在同一欄時，上面按座標的兩關都認不出來，剩下的殘字黏在段落的兩端：
  //
  // 段末——「⋯各種事業依然是很落後。並」的並、「⋯應趕速推行。華僑」的華僑。判準是句號、
  // 驚嘆號或問號之後還掛著一兩個字，而那一兩個字裡沒有標點。收尾的引號不算（「⋯共同幸福
  // 之目標。」），所以引號要排除在外；正常的句子也不會在句號後面再接一兩個字就結束。
  //
  // 段首——原書第 42 頁的書根「四二」黏在該頁第一句前面（「四二代環境的影響」）。只在
  // 頁碼的位置檢查，而且要與該頁的頁碼一字不差才剝，兩位數的中文數字在正文裡很常見。
  const TAIL_LEFTOVER = /[。！？]([^。！？，、；：「『（）」』\s]{1,2})$/
  for (let k = 0; k < paragraphs.length; k += 1) {
    const m = TAIL_LEFTOVER.exec(paragraphs[k])
    if (m && paragraphs[k].length > 20) {
      paragraphs[k] = paragraphs[k].slice(0, -m[1].length)
      marginLeftovers += 1
    }
  }
  const CN_DIGIT = ['〇', '一', '二', '三', '四', '五', '六', '七', '八', '九']
  for (const brk of pageBreaks) {
    if (!(brk.bookPage >= 10)) continue
    const cn = String(brk.bookPage).split('').map((d) => CN_DIGIT[Number(d)]).join('')
    const para = paragraphs[brk.para]
    if (typeof para !== 'string') continue
    if (para.slice(brk.offset, brk.offset + cn.length) !== cn) continue
    paragraphs[brk.para] = para.slice(0, brk.offset) + para.slice(brk.offset + cn.length)
    marginLeftovers += 1
    for (const other of pageBreaks) {
      if (other !== brk && other.para === brk.para && other.offset > brk.offset) other.offset -= cn.length
    }
  }
  for (const brk of pageBreaks) {
    const para = paragraphs[brk.para]
    if (typeof para === 'string' && brk.offset > para.length) brk.offset = para.length
  }

  // 獻詞的署名（萬紹章）在原書排在篇名底下，辨讀稿把它讀成正文的第一段。
  // 署名是題下資訊，改記在 author 一欄，不留在正文裡。
  if (h.frontMatter && h.author && paragraphs[0] && paragraphs[0].replace(/\s/g, '') === h.author) {
    paragraphs.shift()
    for (const b of pageBreaks) {
      if (b.para === 0) b.offset = 0
      else b.para -= 1
    }
  }

  // 人工校訂表最後套用，套在自動清理之後：表裡第一欄寫的是站上讀得到的那個樣子。
  const corrections = readCorrections(h.id)
  // 校訂表第一欄寫的是不含敬空的字面（「忘記總理」），而正文此時已帶補回的全形空格。套用校訂前先把空格
  // 抽出來，記成與頁碼同一種的位置記號（gap），校訂改字時一起挪，改完再放回去。
  const gapMarks = []
  paragraphs.forEach((t, k) => {
    if (!t.includes('\u3000')) return
    let out = ''
    const own = []
    for (const ch of t) {
      if (ch === '\u3000') own.push({ gap: true, para: k, offset: out.length, was: out.length + own.length })
      else out += ch
    }
    for (const b of pageBreaks) {
      if (b.para === k) b.offset -= own.filter((g) => g.was < b.offset).length
    }
    paragraphs[k] = out
    gapMarks.push(...own)
  })
  pageBreaks.push(...gapMarks)
  const reviewedHere = reviewed.get(h.id) ?? null
  const applied = []
  for (const c of corrections) {
    if (c.wrong.includes(PARA_MARK) || c.right.includes(PARA_MARK)) {
      const joinedText = paragraphs.join(PARA_MARK)
      const spots = []
      for (let from = 0; ; ) {
        const at = joinedText.indexOf(c.wrong, from)
        if (at < 0) break
        spots.push(at)
        from = at + 1
      }
      if (spots.length !== 1) {
        const msg = `${c.at}「${c.wrong}」在 ${h.id} 命中 ${spots.length} 次，須剛好 1 次`
        if (process.env.ZJH_CORR_REPORT) { console.error(`[校訂對不上] ${msg}`); continue }
        throw new Error(msg)
      }
      const pos = spots[0]
      const posOf = (para, offset) =>
        paragraphs.slice(0, para).reduce((n, t) => n + t.length + 1, 0) + offset
      const marks = pageBreaks.map((b) => ({ b, at: posOf(b.para, b.offset) }))
      let head = 0
      let startPara = 0
      while (startPara < paragraphs.length && head + paragraphs[startPara].length < pos) {
        head += paragraphs[startPara].length + 1
        startPara += 1
      }
      const onPage = pageAt(pageBreaks, startPara, pos - head)
      if (onPage !== c.bookPage) {
        throw new Error(
          `${c.at}「${c.wrong}」落在原書第 ${onPage} 頁，表上記的核對頁是 ${c.bookPage}`,
        )
      }
      const after = joinedText.slice(0, pos) + c.right + joinedText.slice(pos + c.wrong.length)
      const rebuilt = after.split(PARA_MARK)
      const delta = c.right.length - c.wrong.length
      for (const { b, at } of marks) {
        let moved = at
        if (at >= pos + c.wrong.length) moved = at + delta
        else if (at > pos) moved = b.gap ? pos + moveGap(at - pos, c.wrong, c.right) : pos
        let acc = 0
        let k = 0
        while (k < rebuilt.length - 1 && acc + rebuilt[k].length < moved) {
          acc += rebuilt[k].length + 1
          k += 1
        }
        b.para = k
        b.offset = Math.max(0, Math.min(rebuilt[k].length, moved - acc))
      }
      paragraphs.length = 0
      paragraphs.push(...rebuilt)
      applied.push({ para: startPara, at: pos - head, from: c.wrong, to: c.right, bookPage: c.bookPage })
      corrected += 1
      continue
    }
    const hits = locate(paragraphs, c.wrong)
    if (hits.length !== 1) {
      const msg = `${c.at}「${c.wrong}」在 ${h.id} 命中 ${hits.length} 次，須剛好 1 次`
      // ZJH_CORR_REPORT=1 時只列不中止：整批校訂表對新產物逐條核時用，正式建置不設它
      if (process.env.ZJH_CORR_REPORT) { console.error(`[校訂對不上] ${msg}`); continue }
      throw new Error(msg)
    }
    const { para, offset } = hits[0]
    const onPage = pageAt(pageBreaks, para, offset)
    if (onPage !== c.bookPage) {
      throw new Error(
        `${c.at}「${c.wrong}」落在原書第 ${onPage} 頁，表上記的核對頁是 ${c.bookPage}`,
      )
    }
    paragraphs[para] =
      paragraphs[para].slice(0, offset) + c.right + paragraphs[para].slice(offset + c.wrong.length)
    const delta = c.right.length - c.wrong.length
    for (const b of pageBreaks) {
      if (b.para !== para) continue
      if (b.offset >= offset + c.wrong.length) b.offset += delta
      else if (b.offset > offset) {
        b.offset = b.gap ? offset + moveGap(b.offset - offset, c.wrong, c.right) : offset
      }
    }
    applied.push({
      para,
      at: offset,
      from: c.wrong,
      to: c.right,
      bookPage: c.bookPage,
    })
    corrected += 1
  }

  // 敬空放回去：由後往前插，同段的位置才不互相位移；頁碼記號在空格之後的往後挪一格
  const gapsBack = pageBreaks.filter((b) => b.gap)
  pageBreaks.splice(0, pageBreaks.length, ...pageBreaks.filter((b) => !b.gap))
  for (const g of gapsBack.sort((a, b) => b.para - a.para || b.offset - a.offset)) {
    const t = paragraphs[g.para]
    if (t === undefined) continue
    paragraphs[g.para] = `${t.slice(0, g.offset)}\u3000${t.slice(g.offset)}`
    for (const b of pageBreaks) if (b.para === g.para && b.offset > g.offset) b.offset += 1
  }

  // 字數不計補回的敬空（與檢索語料同一算法：語料去掉敬空再數）
  const chars = paragraphs.reduce((n, t) => n + dropHonorificSpace(t).length, 0)
  totalChars += chars
  const draft = {
    id: h.id,
    title: '',
    part: meta?.part ?? null,
    dateOriginal: meta?.dateOriginal ?? null,
    // 卷首兩篇才有這兩欄；198 篇的作者都是朱家驊，不逐篇重寫一次
    author: h.author ?? undefined,
    frontMatter: h.frontMatter ? true : undefined,
    bookPages: bookPages.length ? `${bookPages[0] ?? '?'}–${bookPages.at(-1) ?? '?'}` : null,
    status: reviewedHere ? '逐頁核過的辨讀稿' : '未校辨讀稿',
    statusNote: reviewedHere
      ? `Google Cloud Vision 的辨讀結果，${reviewedHere.date} 全篇 ${reviewedHere.bookFrom}–${reviewedHere.bookTo} 頁逐欄回原頁圖核過（${reviewedHere.how}），改正 ${corrections.length} 處。`
      : 'Google Cloud Vision 的辨讀結果，未經逐字人工校訂。2026-08-27 在未校的各篇裡隨機抽 10 頁、7,007 字回原頁圖逐字核，24 處與原書不符：誤認 9 處、漏字或漏標點 13 處、書眉與頁碼混進正文 1 處、小標與正文黏在一起 1 處，合 0.34%；文言的序跋一頁就佔 8 處。引用前請核對原書。' +
        (corrections.length
          ? `本篇另有 ${corrections.length} 處回原頁圖核過的錯字已改。`
          : ''),
    charCount: chars,
    noiseRemoved,
    // 正文的版本：閱讀標記記著自己建立時的版本，落後就照 corrections 重放，
    // 把位置補回原處。沒有這一欄，校訂改一個字就會讓先前劃的線對不到正文。
    textVersion: textVersion(paragraphs),
    manualCorrections: corrections.length || undefined,
    corrections: applied.length ? applied : undefined,
    missingBookPages: missingByPiece.get(h.id) ?? [],
    // 詩行的段號：前端照它把一組行排成一節，行與行之間不留段距，也不左右對齊
    verseParas: verseParagraphs(h.id, paragraphs),
    notes: EDITOR_NOTES.has(h.id) ? editorNotesFor(h.id, paragraphs) : undefined,
    paragraphs,
    ann: [...honorAnnOfParagraphs(paragraphs), ...dateCodeAnnOfParagraphs(paragraphs)],
    pageBreaks,
  }
  setHonorField(draft, 'title', meta?.title ?? h.title)
  if (draft.missingBookPages.length) {
    draft.missingNote = `掃描件缺原書第 ${draft.missingBookPages.join('、')} 頁，該頁正文不在本稿內。`
  }
  writeFileSync(join(OUT_DIR, `${h.id}.json`), `${JSON.stringify(draft, null, 2)}\n`)
  index.push({
    id: h.id,
    reviewed: reviewedHere ? true : undefined,
    charCount: chars,
    noiseRemoved,
    pageCount: bookPages.length,
    paragraphCount: paragraphs.length,
    missingBookPages: draft.missingBookPages,
  })
}

writeFileSync(
  join(OUT_DIR, 'index.json'),
  `${JSON.stringify({ generatedAt: new Date().toISOString().slice(0, 10), status: '未校辨讀稿', count: index.length, reviewedCount: index.filter((it) => it.reviewed).length, totalChars, items: index }, null, 2)}\n`,
)
console.log(`跨頁接回的段落 ${joined} 處`)
console.log(`段落兩端的邊欄殘字 ${marginLeftovers} 處`)
console.log(`排錯位置的段末句號 ${movedMarks} 處已移回段尾`)
console.log(`刪節號與重出的句號 ${ellipses} 處已歸位`)
console.log(`人工校訂表改掉 ${corrected} 處`)
console.log(`讀稿 ${index.length} 篇，合計 ${totalChars.toLocaleString('en-US')} 字，寫進 ${OUT_DIR}`)
