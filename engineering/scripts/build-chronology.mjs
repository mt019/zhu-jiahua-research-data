#!/usr/bin/env node
// 由年目索引、逐頁校訂全文、Google Cloud Vision 未校辨讀稿與《言論集》目次，組出前端要的年表。
//
// 輸入：data/derived/chronology/page_index.csv          1893–1963 共 71 個年目的起始頁
//       data/derived/chronology/transcriptions/p*.md    全書唯一的校訂全文，由 build-chronology-text.mjs 產出：
//                                                        原書 377–393（PDF 25–41）是 Vision 底稿的人工逐頁校訂（標「人工逐頁校訂」），
//                                                        其餘頁面前言標 source: gcv（Google Cloud Vision 底稿加逐處校訂表）；有校訂表的頁一律標「人工逐頁校訂」，
//                                                        沒有校訂表才標「未校辨讀稿」
//       data/derived/toc_index.json                     《言論集》198 篇，192 篇帶日期
// 輸出：data/processed/chronology.json
//
// 原書的年目正文連排，不分段。分段是本專案加的：只在句號之後、且下一句以日期起頭的
// 位置斷開，其餘一字不動。建置時逐年比對「各段接回去」與「原頁的行接起來」是否相同，
// 不同就中止——分段若動到了字，前端讀到的就不是原文了。
//
// 年目的認定不靠辨讀稿裡的民國紀年數字（那串數字本身可能是原書誤植或機器誤讀），
// 只靠「這是一行年目抬頭」這個形狀當分段標記，抬頭的先後順序對齊 page_index.csv
// 的 71 列——年目本來就是逐年遞增排列，位置比辨讀出來的數字可靠。

import { readFileSync, writeFileSync, readdirSync, mkdirSync, existsSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { widen, dots, cornerQuotes } from './lib/punctuation.mjs'
import { dateLabel, UNDATED_BOOK, UNDATED_PRINT } from './lib/date-label.mjs'
import { setHonorField } from './lib/honorific-space.mjs'
import { resolveErrataNotes } from './lib/errata-notes.mjs'

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..')
const txDir = join(root, 'data/derived/chronology/transcriptions')
const OUT = join(root, 'data/processed/chronology.json')
const PAGE_OFFSET = 352

const fail = (msg) => { console.error(`✗ ${msg}`); process.exit(1) }

// ── 年目索引 ────────────────────────────────────────────────────────────────
const csv = readFileSync(join(root, 'data/derived/chronology/page_index.csv'), 'utf8').trim().split('\n')
const header = csv.shift().split(',')
if (header.join(',') !== '西元年,民國紀年,PDF頁,原書頁,備註') fail(`page_index.csv 的欄位變了：${header.join(',')}`)
const index = csv.map((line) => {
  // 備註欄自己帶逗號（「原書年目誤印為⋯，正確為 1944」），只切前四欄
  const [ce, roc, pdfPage, bookPage, ...rest] = line.split(',')
  return { ce: Number(ce), rocLabel: roc, pdfPage: Number(pdfPage), bookPage: Number(bookPage), note: rest.join(',') || null }
})
if (index.length !== 71) fail(`年目應為 71 個，讀到 ${index.length}`)

// ── 校訂全文：一頁一檔，行是原書的硬換行，最高優先 ───────────────────────────
const allFiles = readdirSync(txDir).filter((f) => /^p\d+\.md$/.test(f)).sort((a, b) => Number(a.match(/\d+/)[0]) - Number(b.match(/\d+/)[0]))
if (!allFiles.length) fail('找不到校訂全文')
// 來源標記看有沒有逐頁校訂表：原書 377–393 是 Vision 底稿加校訂表，其餘各頁是 Google Cloud Vision 底稿
// 加校訂表（frontmatter 標 source: gcv 指底稿是哪一種引擎）。有校訂表的頁一律標 verified（逐頁校訂）。
const corrDir = join(root, 'data/materials/chronology/corrections')
const hasCorrections = (f) => existsSync(join(corrDir, `pg-${String(Number(f.match(/\d+/)[0]) - 352).padStart(2, '0')}.tsv`))
const isGcvBase = (f) => /^source: gcv$/m.test(readFileSync(join(txDir, f), 'utf8').split('\n---\n')[0])
const isGcvFile = (f) => isGcvBase(f) && !hasCorrections(f)
const verifiedFiles = allFiles.filter((f) => !isGcvFile(f))
const verifiedBookPages = new Set(verifiedFiles.map((f) => Number(f.match(/\d+/)[0])))
const gcvBaseFiles = allFiles.filter((f) => isGcvBase(f) && Number(f.match(/\d+/)[0]) <= 417)
const pageRanges = (pages) => {
  const out = []
  for (const p of [...pages].sort((a, b) => a - b)) {
    if (out.length && out.at(-1)[1] === p - 1) out.at(-1)[1] = p
    else out.push([p, p])
  }
  return out.map(([a, b]) => (a === b ? `${a}` : `${a}–${b}`)).join('、')
}
const verifiedFirst = Math.min(...verifiedBookPages)
const verifiedLast = Math.max(...verifiedBookPages)

const linesFromTranscription = (bookPage, isGcv) => {
  const raw = readFileSync(join(txDir, `p${bookPage}.md`), 'utf8')
  const body = raw.replace(/^---\n[\s\S]*?\n---\n/, '')
  const out = []
  for (const line of body.split('\n')) {
    const t = line.trim()
    if (!t || t.startsWith('#') || t.startsWith('<!--')) continue
    out.push(t)
  }
  // 校訂稿的底稿是 macOS Vision，彎引號與半形標點是底稿留下的，原書排的是全形與「」。
  // 標點歸位只動標點的形，判準是鄰居字元，字一個不動，與校訂不衝突。
  // GCV 頁的標點歸位在產出校訂全文時已做完，不再重做
  if (isGcv) return out
  return out.map((l) => dots(cornerQuotes(widen(l))).text)
}

// ── 兩層來源依 PDF 頁序合併成一條連續的行流 ───────────────────────────────────
// 377–393（PDF 25–41）用校訂全文；其餘 353–376、394–417（PDF 1–24、42–65）
// 用 Google Cloud Vision 辨讀稿。全書只處理到原書 417 頁（PDF 65）——418 頁起是
// 後記，不是年目正文，不在年表的範圍內。
const stream = [] // { text, bookPage, source: 'verified' | 'gcv' }
for (let pdfPage = 1; pdfPage <= 65; pdfPage += 1) {
  const bookPage = pdfPage + PAGE_OFFSET
  const source = verifiedBookPages.has(bookPage) ? 'verified' : 'gcv'
  if (!existsSync(join(txDir, `p${bookPage}.md`))) fail(`原書第 ${bookPage} 頁沒有校訂全文，先跑 build-chronology-text.mjs`)
  const lines = linesFromTranscription(bookPage, source === 'gcv')
  for (const text of lines) stream.push({ text, bookPage, source })
}

// 年目的抬頭自成一行：「（民前｜民國）？某種寫法的紀年＋年＋半形或全形括號裡的西元」。
// 這裡只拿它當分段標記，不拿括號裡的數字或民國紀年當年份依據——校訂全文那 17 頁的
// 紀年是人核過的，但另外 48 頁是機器辨讀，數字本身可能就是誤讀；年目的先後順序
// 逐年遞增，位置比數字可靠。
const HEADING_MARKER = /^(?:民前|民國)?[^\d\s（(]{0,4}年[（(](\d{4})[）)]$/

// 段落只在句號之後、下一句以日期起頭的位置斷開。日期的長相以已核過的十七頁實際出現的為準：
// 月日、單獨的日、元旦與陰曆的節令，以及「是年」「本年」這類承接整年的說法。
const DATE_START = /^(?:[〇一二三四五六七八九十廿卅]{1,4}月|[〇一二三四五六七八九十廿卅]{1,3}日|元旦|陰曆|是年|本年|同年|同月|同日)/

const splitParagraphs = (text) => {
  const out = []
  let cut = 0
  for (let i = 1; i < text.length; i += 1) {
    if (text[i - 1] !== '。') continue
    if (!DATE_START.test(text.slice(i, i + 6))) continue
    // 年目的頭一句是歲數（「四十六歲。」），它是這一年的抬頭語，不自成一段
    if (i - cut <= 6) continue
    out.push(text.slice(cut, i))
    cut = i
  }
  out.push(text.slice(cut))
  return out.filter((p) => p.length)
}

// 走一遍全段，靠抬頭切成 71 個連續的年目段落
const runsArr = []
let current = null
for (const line of stream) {
  const m = HEADING_MARKER.exec(line.text)
  if (m) {
    current = { printedYear: Number(m[1]), printedHeadingLine: line.text, text: '', marks: [] }
    runsArr.push(current)
    current.marks.push({ bookPage: line.bookPage, offset: 0, source: line.source })
    continue
  }
  if (!current) fail(`第一個年目抬頭之前出現了正文（原書第 ${line.bookPage} 頁）：${line.text.slice(0, 20)}`)
  const lastMark = current.marks.at(-1)
  if (lastMark.bookPage !== line.bookPage || lastMark.source !== line.source) {
    current.marks.push({ bookPage: line.bookPage, offset: current.text.length, source: line.source })
  }
  // 原書的硬換行在漢字之間不留痕跡，接起來就是連續的正文；拉丁詞不同——一個詞組被
  // 換行切開時（原書第 368 頁「General Oberst / Von Secket」），直接相接會黏成
  // 「OberstVon」。前一行結尾與這一行開頭都是拉丁字母時補一個半形空格。
  if (/[A-Za-z]$/.test(current.text) && /^[A-Za-z]/.test(line.text)) current.text += ' '
  current.text += line.text
}
if (runsArr.length !== index.length) fail(`偵測到 ${runsArr.length} 個年目抬頭，年目索引記了 ${index.length} 個，兩者須相等`)

// 年目依位置對齊 page_index.csv：兩邊都是逐年遞增排列，順序本身就是核對依據
for (let i = 0; i < index.length; i += 1) runsArr[i].ce = index[i].ce

// 分段，並把頁碼／來源的字元位置換算到段落座標
const textByCe = new Map()
for (const run of runsArr) {
  const paragraphs = splitParagraphs(run.text)
  const rejoined = paragraphs.join('')
  if (rejoined !== run.text) fail(`${run.ce} 年分段後與原文不符（${rejoined.length} 對 ${run.text.length} 字）`)
  const bounds = []
  let at = 0
  for (const p of paragraphs) { bounds.push(at); at += p.length }
  const pageBreaks = run.marks.map(({ bookPage, offset, source }) => {
    let para = 0
    while (para + 1 < bounds.length && bounds[para + 1] <= offset) para += 1
    return { bookPage, para, offset: offset - bounds[para], source }
  })
  const sources = new Set(run.marks.map((m) => m.source))
  const transcriptionStatus = sources.size > 1 ? 'mixed' : [...sources][0]
  textByCe.set(run.ce, { paragraphs, pageBreaks, charCount: [...run.text].length, transcriptionStatus, run })
}

// ── 《言論集》的篇目掛到年上 ────────────────────────────────────────────────
const toc = JSON.parse(readFileSync(join(root, 'data/derived/toc_index.json'), 'utf8')).items
const piecesByCe = new Map()
for (const item of toc) {
  if (!item.dateIso) continue
  const ce = Number(item.dateIso.slice(0, 4))
  if (!Number.isInteger(ce)) continue
  piecesByCe.set(ce, [...(piecesByCe.get(ce) ?? []), setHonorField({
    id: item.id,
    title: '',
    part: item.part,
    dateIso: item.dateIso,
    dateLabel: dateLabel(item.dateIso, UNDATED_BOOK),
    bookStartPage: item.bookStartPage,
  }, 'title', item.title)])
}
// 年內的篇按原文日期排，同日再按原書頁次；目次的順序是部次，讀年表的人要的是這一年裡的先後
// （站主 2026-09-21 指出年內篇目沒按時間排）。dateIso 有只到年或月的，字串比較讓短的排在前。
for (const list of piecesByCe.values()) {
  list.sort((a, b) => (a.dateIso < b.dateIso ? -1 : a.dateIso > b.dateIso ? 1 : a.bookStartPage - b.bookStartPage))
}
const datedPieces = toc.filter((t) => t.dateIso).length
const placed = [...piecesByCe.values()].reduce((n, list) => n + list.length, 0)
if (placed !== datedPieces) fail(`帶日期的 ${datedPieces} 篇裡只掛上 ${placed} 篇`)

// ── 書外文獻掛到年上（2026-09-29 起）─────────────────────────────────────
// 《言論集》未收的文獻按 dateIso 的年份掛到各年目，點了進補編該件的錨點（related_index.json 的
// anchor）；刊名與卷期取 sources.json；dateIso 缺的件（原刊未署）不掛，數目另外對帳。
const relatedIndex = JSON.parse(readFileSync(join(root, 'data/derived/related_index.json'), 'utf8')).documents
const sourceList = JSON.parse(readFileSync(join(root, 'data/derived/sources.json'), 'utf8')).sources
const sourceById = new Map(sourceList.map((s) => [s.id, s]))
const externalByCe = new Map()
for (const doc of relatedIndex) {
  if (!doc.dateIso) continue
  const ce = Number(doc.dateIso.slice(0, 4))
  const src = sourceById.get(doc.sourceId)
  if (!doc.anchor) fail(`書外文獻 ${doc.id} 沒有 anchor`)
  if (!src) fail(`書外文獻 ${doc.id} 的來源 ${doc.sourceId} 不在 sources.json`)
  externalByCe.set(ce, [...(externalByCe.get(ce) ?? []), {
    id: doc.id,
    title: doc.title,
    author: doc.author ?? null,
    relation: doc.relation,
    dateIso: doc.dateIso,
    dateLabel: dateLabel(doc.dateIso, UNDATED_PRINT),
    // 年表列尾只印刊名（不折行），卷期在補編
    source: `《${src.title}》`,
    href: `/zhujiahua/part/supplement#${doc.anchor}`,
  }])
}
for (const list of externalByCe.values()) list.sort((a, b) => (a.dateIso < b.dateIso ? -1 : a.dateIso > b.dateIso ? 1 : a.id.localeCompare(b.id)))
const datedExternal = relatedIndex.filter((d) => d.dateIso).length
const placedExternal = [...externalByCe.values()].reduce((n, list) => n + list.length, 0)
if (placedExternal !== datedExternal) fail(`帶日期的書外文獻 ${datedExternal} 件裡只掛上 ${placedExternal} 件`)

const STATUS_LABEL = {
  verified: '人工逐頁校訂',
  gcv: 'Google Cloud Vision 未校辨讀稿',
  mixed: '人工逐頁校訂與 Google Cloud Vision 未校辨讀稿並存（本年條目跨越兩種材料的交界）',
}

// 人生階段：左欄年目樹的另一種分組（站主 2026-09-21 指出按十年分沒有意義）。分期是編輯判斷，
// 收在 data/materials/chronology/stages.json；這裡只驗它把 71 年切成頭尾相接、不重不漏的幾段。
const stagesFile = JSON.parse(readFileSync(join(root, 'data/materials/chronology/stages.json'), 'utf8'))
const stages = stagesFile.stages
const first = index[0].ce
const last = index.at(-1).ce
stages.forEach((s, i) => {
  if (!(Number.isInteger(s.from) && Number.isInteger(s.to) && s.from <= s.to)) fail(`階段 ${s.id} 的起訖年不對：${s.from}–${s.to}`)
  if (!s.label || !s.basis) fail(`階段 ${s.id} 缺 label 或 basis`)
  const expectFrom = i === 0 ? first : stages[i - 1].to + 1
  if (s.from !== expectFrom) fail(`階段 ${s.id} 起於 ${s.from}，應接在前一段之後起於 ${expectFrom}`)
})
if (stages.at(-1).to !== last) fail(`最後一個階段止於 ${stages.at(-1).to}，年目到 ${last}`)

// ── 勘誤掛到正文：anchor 找不到或不唯一即中止 ────────────────────────────────
const errataSource = JSON.parse(readFileSync(join(root, 'data/materials/chronology/errata.json'), 'utf8'))
const errataNotesByCe = resolveErrataNotes(textByCe, errataSource)

// ── 組出年目 ────────────────────────────────────────────────────────────────
const transcribedFirst = 353 // PDF 1，全書年目正文的起點
const transcribedLast = 417 // PDF 65；418 頁起是後記，不算年目正文
const maxPieces = Math.max(...[...piecesByCe.values()].map((l) => l.length))
const years = index.map((entry, i) => {
  const text = textByCe.get(entry.ce)
  const next = index[i + 1]
  const out = {
    ce: entry.ce,
    rocLabel: entry.rocLabel,
    bookPage: entry.bookPage,
    age: entry.ce - 1893,
  }
  if (entry.note) out.indexNote = entry.note
  // 左欄年目樹的分組標籤由資料層給，前端只挑一種印（十年是原書自己的刻度，人生階段見 stages）。
  // 每種分組是 { lead?, name }：lead 是起訖年，name 是名目，樹把兩者排成兩行各自不折——
  // 併成一串印在窄欄會折成第二行只剩兩個字（站主 2026-09-21 令禁）。
  const stage = stages.find((s) => entry.ce >= s.from && entry.ce <= s.to)
  out.groups = {
    stage: { lead: `${stage.from}–${stage.to}`, name: stage.label },
    decade: { name: `${Math.floor(entry.ce / 10) * 10} 年代` },
  }
  const pieces = piecesByCe.get(entry.ce) ?? []
  if (pieces.length) out.pieces = pieces
  const external = externalByCe.get(entry.ce) ?? []
  if (external.length) out.external = external
  // 左欄樹的一列：標籤、提示與列尾墨色小方塊的深淺（篇數對全書單年最大篇數線性映到 0.25–0.85）
  const hint = [
    pieces.length ? `《言論集》${pieces.length} 篇` : null,
    external.length ? `書外文獻 ${external.length} 件` : null,
  ].filter(Boolean).join('，')
  out.tree = {
    title: `${entry.ce}　${entry.rocLabel}`,
    hint: hint ? `本年收入${hint}` : null,
    mark: pieces.length ? 0.25 + 0.6 * (pieces.length / maxPieces) : null,
  }
  if (text) {
    // 只有最後一年（1963）會被切斷：條目續至 417 頁以後的後記與附錄，本站止於 417 頁
    const tailCut = next ? next.bookPage > transcribedLast : true
    out.text = {
      paragraphs: text.paragraphs,
      pageBreaks: text.pageBreaks,
      charCount: text.charCount,
      coverage: tailCut ? '部分' : '全年',
      transcriptionStatus: text.transcriptionStatus,
      transcriptionStatusLabel: STATUS_LABEL[text.transcriptionStatus],
    }
    if (errataNotesByCe.has(entry.ce)) out.text.notes = errataNotesByCe.get(entry.ce)
    if (tailCut) out.text.coverageNote = `本年的條目續至原書第 ${transcribedLast + 1} 頁以後（後記與附錄），本站的年目正文止於第 ${transcribedLast} 頁。`
    if (text.transcriptionStatus === 'mixed') {
      out.text.coverageNote = `${out.text.coverageNote ?? ''} 本年條目橫跨已校訂與未校訂的頁面，各段的來源逐段標明，引用前請先看清楚該段屬於哪一種。`.trim()
    }
  }
  return out
})

const withText = years.filter((y) => y.text)
const totalChars = withText.reduce((n, y) => n + y.text.charCount, 0)
const verifiedYears = years.filter((y) => y.text?.transcriptionStatus === 'verified').length
const gcvYears = years.filter((y) => y.text?.transcriptionStatus === 'gcv').length
const mixedYears = years.filter((y) => y.text?.transcriptionStatus === 'mixed').length

const doc = {
  schemaVersion: '2.0',
  generatedAt: new Date().toISOString().slice(0, 10),
  source: {
    title: '朱家驊先生年譜簡編',
    author: '胡頌平',
    publishedIn: '中央研究院歷史語言研究所集刊第三十五本（故院長朱家驊先生紀念論文集）',
    year: 1964,
    bookPages: '353–419',
    url: 'https://www1.ihp.sinica.edu.tw/Publications/Bulletin/888',
    pdfUrl: 'https://www11.ihp.sinica.edu.tw/storage/w2_file/4072VJcqaKL.pdf',
    note: '原書頁＝PDF 頁 ＋ 352。',
  },
  rights:
    '胡頌平 1904 年生、1988 年歿，本篇的著作財產權在我國存續至 2038 年底。本站標明出處並附史語所官方全文連結。朱家驊本人的著作已於 2013 年底進入公共領域。',
  materialNature: [
    '胡頌平在後記寫：「他晚年時常和我談起他生平的事蹟，可以說是他的回憶錄，我都保留住每次談話的紀錄。這裏採取的資料，大部分是根據這種紀錄的。不過他憑記憶記錯的地方也不少，我所知道的，都已設法查明改正了。」（原書 419）年譜的材料因此是朱家驊本人的回憶，編者更正的是他自己知道的錯處；所載的日期與事實要與獨立來源核對後才能引用。',
    '朱家驊遺下的檔案交由近代史研究所整理，到 1964 年 2 月只完成兩箱多的目錄，胡頌平寫年譜時原始檔案還不能用（原書 418）。',
    '1964 年 2 月 6 日陳槃提議編這份年譜，5 月底完成初稿約十八萬字，7 月初因紀念論文集篇幅所限重寫成六萬字的簡編，7 月 25 日夜寫定後記。',
  ],
  transcription: {
    bookPages: `${verifiedFirst}–${verifiedLast}`,
    pageCount: verifiedFiles.length,
    method:
      '辨讀底稿（原書 377–393 為 macOS Vision，其餘各頁為 Google Cloud Vision）加逐頁對照原頁圖的人工校訂表；校訂表每條在該頁必須剛好命中一次。用字保留原書字形（爲、敎、强、眞、欵、卽、衆），檢索與需要通用形的呈現在讀取端各自套異體字對照表。',
    paragraphing:
      '原書的年目正文連排不分段。本站的分段只在句號之後、下一句以日期起頭的位置斷開，字句一字未動；建置時逐年比對各段接回去與原頁的行接起來是否相同。',
  },
  unreviewedOcr: {
    engine: 'Google Cloud Vision（DOCUMENT_TEXT_DETECTION，languageHints: zh-Hant）',
    bookPages: pageRanges(gcvBaseFiles.map((f) => Number(f.match(/\d+/)[0]))),
    pageCount: gcvBaseFiles.length,
    note:
      '這批頁面以 Google Cloud Vision 辨讀稿為底稿，經過書眉、頁碼與版面雜訊的結構性剔除，標點依鄰字歸位為全形（含彎引號轉「」『』、句號串與重出），引號成對與否照辨讀稿原樣；各頁另有校訂表，為／爲、教／敎、強／强、真／眞、欸／欵、即／卽、眾／衆各組字形逐處回原頁圖核過，改回原書所排。全書未抽樣量測字準確率；要引用請先自行核對原頁圖。',
  },
  // 勘誤內容收在 data/materials/chronology/errata.json，本腳本不寫內容。
  errata: (({ note, ...rest }) => rest)(errataSource),
  stages: stages.map(({ id, label, from, to, basis }) => ({ id, label, from, to, basis })),
  groupings: [{ id: 'stage', label: '人生階段' }, { id: 'decade', label: '十年' }, { id: 'flat', label: '不分組' }],
  stats: {
    yearCount: years.length,
    yearsWithText: withText.length,
    verifiedYears,
    gcvYears,
    mixedYears,
    pieceCount: toc.length,
    datedPieceCount: datedPieces,
    yearsWithPieces: years.filter((y) => y.pieces).length,
  },
  years,
}

mkdirSync(dirname(OUT), { recursive: true })
writeFileSync(OUT, `${JSON.stringify(doc, null, 2)}\n`)
const paras = withText.reduce((n, y) => n + y.text.paragraphs.length, 0)
console.log(`年表 ${years.length} 個年目，其中 ${withText.length} 年帶正文（${totalChars.toLocaleString('en-US')} 字、${paras} 段）`)
console.log(`人工逐頁校訂 ${verifiedYears} 年、Google Cloud Vision 未校辨讀稿 ${gcvYears} 年、跨界混合 ${mixedYears} 年`)
console.log(`《言論集》${placed} 篇掛到 ${years.filter((y) => y.pieces).length} 個年目上 → ${OUT}`)
console.log(`書外文獻 ${placedExternal} 件掛到 ${years.filter((y) => y.external).length} 個年目上（另 ${relatedIndex.length - datedExternal} 件原刊未署日期，不掛）`)
