// 人物專題頁：由 data/materials/register/person-pages/<id>.json（設定）與 <id>.tsv（時間軸各列）
// 產生 data/processed/persons/<id>.json，前端只讀後者。
//
// 每列的摘句必須在所指原文中逐字找得到（比對前兩邊都去掉空白與換行）：
//   fu     《傅斯年遺札》data/processed/fu-yizha/v{1,2,3}.json 該函全文（含附件）
//   zjh    《言論集》data/processed/reading-drafts/<篇號>.json
//   chron  年譜 data/derived/chronology/transcriptions/p<書頁>.md
//   lai    賴志偉碩論文字層 data/raw/books/lai-zhiwei-2004/（gitignore；不在本機時跳過並列出條數）
//   drnh   國史館檔案。有逐字轉錄者讀 data/materials/archives/drnh/<典藏號>.txt（# 行不計），
//          取前後文，doc 加 transcribed: true；無轉錄者退回目錄題名 data/raw/web/drnh/<典藏號>.txt（gitignore；同上）
//   art    報刊文章逐字轉錄 data/materials/articles/<id>.txt，著錄在同目錄 index.json；
//          〔頁 N〕頁界標記比對與取前後文前先去掉
// 稱呼一覽只數 fu、zjh、chron 三種（朱家驊、傅斯年與年譜本身的稱呼），在本頁所收各件全文中計，
// 長的稱呼先比，不重疊計數。
//
// 用法：node engineering/scripts/build-person-pages.mjs [--check]

import { dropHonorificSpace } from './lib/honorific-space.mjs'
import { readFileSync, writeFileSync, readdirSync, mkdirSync, existsSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = join(dirname(fileURLToPath(import.meta.url)), '../..')
const check = process.argv.includes('--check')
const cfgDir = join(root, 'data/materials/register/person-pages')
const outDir = join(root, 'data/processed/persons')
const fail = (msg) => {
  console.error(`✗ ${msg}`)
  process.exitCode = 1
}
const squash = (s) => s.replace(/[\s　]+/g, '')

// ── 原文 ──
const letters = {}
for (const v of ['v1', 'v2', 'v3']) {
  const d = JSON.parse(readFileSync(join(root, `data/processed/fu-yizha/${v}.json`), 'utf8'))
  for (const [id, rec] of Object.entries(d)) letters[id] = rec.body.map((p) => p.t).join('\n')
}
const letterMeta = Object.fromEntries(
  JSON.parse(readFileSync(join(root, 'data/processed/fu-yizha/index.json'), 'utf8')).letters.map((l) => [l.id, l]),
)

const draftDir = join(root, 'data/processed/reading-drafts')
const draft = (id) => {
  const f = join(draftDir, `${id}.json`)
  if (!existsSync(f)) return null
  const d = JSON.parse(readFileSync(f, 'utf8'))
  // 人物頁的摘句是純文字欄，不帶敬空（讀稿正文照原書保留，標註在 ann）
  return { meta: d, text: (d.paragraphs ?? []).map(dropHonorificSpace).join('\n') }
}

const chronPage = (page) => {
  const f = join(root, `data/derived/chronology/transcriptions/p${page}.md`)
  if (!existsSync(f)) return null
  return readFileSync(f, 'utf8')
    .replace(/^---[\s\S]*?---/, '')
    .replace(/<!--[\s\S]*?-->/g, '')
    .replace(/^#.*$/gm, '')
}

const artDir = join(root, 'data/materials/articles')
const artIndex = existsSync(join(artDir, 'index.json')) ? JSON.parse(readFileSync(join(artDir, 'index.json'), 'utf8')).items : {}
const article = (id) => {
  const f = join(artDir, `${id}.txt`)
  if (!artIndex[id] || !existsSync(f)) return null
  return readFileSync(f, 'utf8').replace(/〔頁 [^〕]*〕/g, '')
}

// 賴志偉文字層：按 PDF 頁切開；刊印頁＝PDF 頁 − 1（逐頁核過頁末頁碼）
const laiFile = join(root, 'data/raw/books/lai-zhiwei-2004/賴志偉-書生從政-2004.textlayer.txt')
const laiPages = {}
if (existsSync(laiFile)) {
  const parts = readFileSync(laiFile, 'utf8').split(/^===== \[PDF_PAGE_(\d+)\] =====$/m)
  for (let i = 1; i < parts.length; i += 2) {
    laiPages[Number(parts[i])] = parts[i + 1].replace(/^\s*\d+\s*$/gm, '')
  }
}
const laiSpan = (printed) => [printed + 1, printed + 2].map((p) => laiPages[p] ?? '').join('')

const drnhDir = join(root, 'data/raw/web/drnh')
const drnhTranscriptDir = join(root, 'data/materials/archives/drnh')
// 王世杰日記：逐則校訂稿 data/materials/wang-shijie-diary/entries/<日期>.txt（# 行不計），ref 為日期，page 為書頁
const wsjDir = join(root, 'data/materials/wang-shijie-diary/entries')

// 各來源所屬的書目條目（data/materials/bibliography/works/<id>.json）。每列的 source 帶 work 與 cite，
// cite 由書目母本產生，前端照印，不另寫書名；母本改了書名或出版資訊，重建即跟著改。
// art（報刊文章）的著錄在 data/materials/articles/index.json，不經此表。
const WORK_OF = {
  fu: 'fu-sinian-yizha-2011',
  zjh: 'zhu-jiahua-speeches-1977',
  chron: 'hu-songping-1964',
  lai: 'lai-zhiwei-2004',
  drnh: 'drnh-wang-zhaoming-shiliao',
  wsj: 'wang-shijie-diary-2012',
}
const worksDir = join(root, 'data/materials/bibliography/works')
const names = (list) => (list ?? []).map((a) => a.literal ?? [a.family, a.given].filter(Boolean).join('')).join('、')
const yearOf = (w) => w.issued?.['date-parts']?.[0]?.[0] ?? w.issued?.literal ?? ''
function citeOf(workId) {
  const f = join(worksDir, `${workId}.json`)
  if (!existsSync(f)) return null
  const w = JSON.parse(readFileSync(f, 'utf8'))
  switch (w.type) {
    case 'book':
      return `《${w.title}》`
    case 'chapter':
      return `${names(w.author)}，〈${w.title}〉，《${w['container-title']}》`
    case 'thesis':
      return `${names(w.author)}，《${w.title}》，${w.publisher}${w.genre ?? ''}，${yearOf(w)}`
    case 'collection':
      return `${w.archive}，${w.title}`
    default:
      return null
  }
}
const CITE = Object.fromEntries(Object.entries(WORK_OF).map(([kind, id]) => [kind, citeOf(id)]))
for (const [kind, id] of Object.entries(WORK_OF)) if (!CITE[kind]) fail(`書目母本缺 ${id}（來源 ${kind}），或其 type 未設出處格式`)

// 前後文：摘句所在的那一段（遺札、言論集）或摘句前後各兩句（年譜，原書不分段），
// 段落過長時同樣只取前後各兩句。回傳 { text, start, end, cutBefore, cutAfter }，
// start／end 是摘句在 text 中的位置，前端據以標出摘句。賴志偉、國史館不給前後文。
const quoteRe = (q) =>
  new RegExp([...squash(q)].map((c) => c.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('[\\s\\u3000]*'))
const SENT = /[。！？]/g
function sentenceWindow(text, start, end, n = 2) {
  const ends = [...text.matchAll(SENT)].map((m) => m.index + 1)
  const before = ends.filter((e) => e <= start)
  const after = ends.filter((e) => e >= end)
  const from = before.length > n ? before[before.length - 1 - n] : 0
  const to = after.length > n ? after[n] : text.length
  return { from, to }
}
function contextOf(paras, quote, { maxLen = 360, joinLines = false } = {}) {
  const re = quoteRe(quote)
  const pool = joinLines ? [paras.join('')] : paras
  for (const p of pool) {
    const m = re.exec(p)
    if (!m) continue
    let from = 0
    let to = p.length
    if (joinLines || p.length > maxLen) ({ from, to } = sentenceWindow(p, m.index, m.index + m[0].length))
    const text = p.slice(from, to).trim()
    const lead = p.slice(from, to).length - p.slice(from, to).trimStart().length
    const start = m.index - from - lead
    return { text, start, end: start + m[0].length, cutBefore: from > 0, cutAfter: to < p.length }
  }
  return null
}

// ── 建置 ──
const configs = readdirSync(cfgDir).filter((f) => f.endsWith('.json'))
if (!configs.length) fail(`${cfgDir} 底下沒有任何人物設定`)

for (const cfgFile of configs) {
  const cfg = JSON.parse(readFileSync(join(cfgDir, cfgFile), 'utf8'))
  const id = cfg.personId
  const tsv = readFileSync(join(cfgDir, `${id}.tsv`), 'utf8').trim().split('\n')
  const head = tsv.shift().split('\t')
  const rows = tsv.map((line) => Object.fromEntries(line.split('\t').map((v, i) => [head[i], v])))
  if (!rows.length) fail(`${id}.tsv 沒有任何列`)

  const skipped = { lai: 0, drnh: 0 }
  const prevFile = join(root, `data/processed/persons/${id}.json`)
  const prevContext = new Map()
  if (existsSync(prevFile)) for (const sec of JSON.parse(readFileSync(prevFile, 'utf8')).sections ?? []) for (const row of sec.rows) if (row.source.kind === 'lai' && row.context) prevContext.set(`${row.seq}|${row.quote}`, row.context)
  const docs = new Map() // 稱呼一覽所數的件：key → 全文
  const out = []
  let prevSection = null
  let verified = 0
  for (const r of rows) {
    const where = `${id}.tsv 第 ${r.seq} 列`
    let text = null
    let doc = {}
    if (r.source === 'fu') {
      text = letters[r.ref]
      const m = letterMeta[r.ref]
      if (!text || !m) { fail(`${where}：遺札無第 ${r.ref} 函`); continue }
      doc = { kind: 'fu', id: r.ref, heading: m.heading, year: m.year, date: m.date, volume: m.volume, page: m.page, status: m.status }
      docs.set(`fu:${r.ref}`, text)
    } else if (r.source === 'zjh') {
      const d = draft(r.ref)
      if (!d) { fail(`${where}：言論集無 ${r.ref}`); continue }
      text = d.text
      doc = { kind: 'zjh', id: r.ref, title: d.meta.title, dateOriginal: d.meta.dateOriginal ?? null, bookPages: d.meta.bookPages ?? null, status: d.meta.status ?? null }
      docs.set(`zjh:${r.ref}`, text)
    } else if (r.source === 'chron') {
      text = chronPage(r.page)
      if (!text) { fail(`${where}：年譜無第 ${r.page} 頁轉錄`); continue }
      doc = { kind: 'chron', bookPage: Number(r.page) }
      docs.set(`chron:${r.page}`, text)
    } else if (r.source === 'lai') {
      doc = { kind: 'lai', page: Number(r.page) }
      if (Object.keys(laiPages).length) text = laiSpan(Number(r.page))
      else skipped.lai++
    } else if (r.source === 'drnh') {
      doc = { kind: 'drnh', id: r.ref }
      const tf = join(drnhTranscriptDir, `${r.ref}.txt`)
      const f = join(drnhDir, `${r.ref}.txt`)
      if (existsSync(tf)) {
        doc.transcribed = true
        text = readFileSync(tf, 'utf8').split('\n').filter((l) => !l.startsWith('#')).join('\n')
      } else if (existsSync(f)) text = readFileSync(f, 'utf8')
      else skipped.drnh++
    } else if (r.source === 'wsj') {
      const f = join(wsjDir, `${r.ref}.txt`)
      if (!existsSync(f)) { fail(`${where}：王世杰日記無 ${r.ref} 的校訂稿`); continue }
      text = readFileSync(f, 'utf8').split('\n').filter((l) => !l.startsWith('#')).join('\n')
      const [y, m, d] = r.ref.split('-').map(Number)
      doc = { kind: 'wsj', id: r.ref, entryDate: `${y} 年 ${m} 月 ${d} 日`, page: Number(r.page) }
    } else if (r.source === 'art') {
      text = article(r.ref)
      if (!text) { fail(`${where}：報刊文章 ${r.ref} 未登記或無轉錄`); continue }
      const a = artIndex[r.ref]
      doc = { kind: 'art', id: r.ref, slug: a.slug, author: a.author, byline: a.byline, title: a.title, periodical: a.periodical, issue: a.issue, pages: a.pages, year: a.year }
    } else {
      fail(`${where}：來源「${r.source}」不在 fu、zjh、chron、lai、drnh、wsj、art 之內`)
      continue
    }
    if (text !== null) {
      if (squash(text).includes(squash(r.quote))) verified++
      else fail(`${where}：摘句在原文中找不到——${r.quote}`)
    }

    const section = r.date
      ? cfg.sections.find((s) => r.date.slice(0, s.from.length) >= s.from && r.date.slice(0, s.to.length) <= s.to)
      : prevSection
    if (!section) { fail(`${where}：日期 ${r.date || '（未署）'} 不在任何分段內`); continue }
    prevSection = section
    let context = null
    if (r.source === 'fu' || r.source === 'zjh' || r.source === 'art' || r.source === 'wsj' || (r.source === 'drnh' && doc.transcribed)) context = contextOf(text.split('\n'), r.quote)
    else if (r.source === 'chron') context = contextOf(text.split('\n').map((l) => l.trim()), r.quote, { joinLines: true })
    else if (r.source === 'lai') {
      // 賴志偉文字層只在本機（gitignore）：有就取摘句前後兩三句；沒有就沿用已提交產物裡的那段（--check 才不會因缺檔而報不同）
      if (text) context = contextOf(text.split('\n').map((l) => l.trim()).filter((l) => !/^\d+$/.test(l)), r.quote, { joinLines: true })
      else context = prevContext.get(`${r.seq}|${r.quote}`) ?? null
    }
    if ((['fu', 'zjh', 'chron', 'art'].includes(r.source) || doc.transcribed) && !context) fail(`${where}：取不到前後文`)
    if (WORK_OF[doc.kind]) Object.assign(doc, { work: WORK_OF[doc.kind], cite: CITE[doc.kind] })
    // 本站編註（tsv 的 note 欄）：注文中以「」引的原文，須在 note_ref 所指來源（fu:函號、zjh:篇號、chron:書頁）逐字找得到
    let note = null
    if (r.note) {
      const [nk, nid] = (r.note_ref ?? '').split(':')
      const nt = nk === 'fu' ? letters[nid] : nk === 'zjh' ? draft(nid)?.text : nk === 'chron' ? chronPage(nid) : null
      const quotes = [...r.note.matchAll(/「([^「」]+)」/g)].map((m) => m[1])
      if (quotes.length && !nt) fail(`${where}：編註引文的來源 ${r.note_ref || '（未填 note_ref）'} 取不到原文`)
      for (const q of quotes) if (nt && !squash(nt).includes(squash(q))) fail(`${where}：編註引文在 ${r.note_ref} 找不到——${q}`)
      note = { text: r.note }
    }
    out.push({ seq: Number(r.seq), date: r.date || null, section: section.id, quote: r.quote, source: doc, context, ...(note ? { note } : {}) })
  }
  const seqs = out.map((r) => r.seq)
  // seq 是各列的固定編號（前端 ?row= 連結用），新列取未用過的號，不為插列而重編；顯示順序照 tsv 的排列
  if (seqs.some((s) => !Number.isInteger(s) || s < 1)) fail(`${id}.tsv 的 seq 須為正整數`)
  if (new Set(seqs).size !== seqs.length) fail(`${id}.tsv 的 seq 有重複`)

  // 稱呼一覽
  const foldForms = (t) => t.replace(/衞/g, '衛')
  const forms = [...cfg.forms].sort((a, b) => b.length - a.length)
  const re = new RegExp(forms.map((f) => f.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|'), 'g')
  const tally = Object.fromEntries(cfg.forms.map((f) => [f, { fu: 0, zjh: 0, chron: 0 }]))
  for (const [key, text] of docs) {
    const kind = key.split(':')[0]
    // 稱呼按字形歸併後計數：原書排「衞」，稱呼表寫「衛」（2026-12-14 言論集逐頁校訂後改照原書字形）
    for (const m of foldForms(squash(text)).matchAll(re)) tally[m[0]][kind]++
  }
  const formCounts = cfg.forms
    .map((f) => ({ form: f, ...tally[f], total: tally[f].fu + tally[f].zjh + tally[f].chron }))
    .filter((f) => f.total)

  // 提醒句：中譯與原文各自回譯稿與底本逐字核（兩者在 ~/Documents/NTU/1142/ 底下的 Translation 倉；
  // 不在本機時跳過並列出）。輸出不帶 verify 路徑。
  const ntu = join(root, '..')
  const epigraphs = (cfg.epigraphs ?? []).map((e, i) => {
    for (const [field, path] of [['text', e.verifyText], ['original', e.verifyOriginal]]) {
      const f = join(ntu, path)
      if (!existsSync(f)) { console.log(`  提醒句 ${i + 1} 的 ${field} 未核：${path} 不在本機`); continue }
      const src = squash(readFileSync(f, 'utf8').replace(/\\orig page(break|margin)\{\d+\}/g, '').replace(/\\origpage(break|margin)\{\d+\}/g, ''))
      if (!src.includes(squash(e[field]))) fail(`${id} 提醒句 ${i + 1} 的 ${field} 在 ${path} 找不到——${e[field]}`)
    }
    return { text: e.text, original: e.original, source: e.source }
  })

  const result = {
    personId: id,
    slug: cfg.slug,
    name: cfg.name,
    styleName: cfg.styleName,
    born: cfg.born,
    died: cfg.died,
    lifeSource: cfg.lifeSource,
    lifeSourceHref: cfg.lifeSourceHref ?? null,
    scope: cfg.scope,
    epigraphs,
    formCounts,
    formDocs: { fu: [...docs.keys()].filter((k) => k.startsWith('fu:')).length, zjh: [...docs.keys()].filter((k) => k.startsWith('zjh:')).length, chron: [...docs.keys()].filter((k) => k.startsWith('chron:')).length },
    sections: cfg.sections.map(({ id: sid, label }) => ({ id: sid, label, rows: out.filter((r) => r.section === sid).map(({ section, ...r }) => r) })),
    openQuestions: cfg.openQuestions,
  }
  for (const s of result.sections) if (!s.rows.length) fail(`${id} 分段「${s.label}」沒有任何列`)

  const file = join(outDir, `${id}.json`)
  const json = `${JSON.stringify(result, null, 2)}\n`
  if (check) {
    if (!existsSync(file) || readFileSync(file, 'utf8') !== json) fail(`${file} 與重建結果不同；跑 node engineering/scripts/build-person-pages.mjs`)
  } else {
    mkdirSync(outDir, { recursive: true })
    writeFileSync(file, json)
  }
  console.log(`${id} ${cfg.name}：${out.length} 列，摘句逐字核過 ${verified} 列；賴志偉 ${skipped.lai} 列、國史館 ${skipped.drnh} 列因原件不在本機未核`)
  console.log(`  稱呼一覽：${formCounts.map((f) => `${f.form} ${f.total}`).join('、')}`)
}
