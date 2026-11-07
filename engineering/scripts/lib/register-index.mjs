// 人名索引：由人名表與出現處判定表產出索引 JSON，並核對 JSON 本身。框架無關，
// 前端索引頁與建置腳本共用同一份；不讀檔，檔案由呼叫端讀入後傳進來。
//
// 條目分兩種。本名條目帶 occurrences（判定為「是」的出現處數）、body（正文）、chronology（年表）；
// 互見條目只有 sort、display 與 see，指向本名條目的 sort。

export const INDEX_VERSION = '1.0'
const strokeOrder = new Intl.Collator('zh-TW-u-co-stroke')
export const RANGE_OVER = 5 // 同篇逾五處併成範圍

// 公開面不得出現的字串：validate-related.mjs 的 FRONT_WORDS 與 FRONT_ID、validate-processed.mjs 的 FRONTEND_FORBIDDEN，
// 再加上判定表的工程標記與本機路徑。
export const FORBIDDEN_WORDS = [
  '本倉', '快照', '資料層', '前端',
  'Google Cloud Vision', 'Vision', 'GCV', 'OCR', 'dpi', '腳本', '建置', 'commit', 'validate', 'JSON',
  '待判', '待核', 'verification_status', 'verified_external', 'project_attested', 'needs_verification',
  '/Users/', 'Documents/NTU',
]
const FRONT_ID = /(?:ZJ[HRC]|SRC|LEAD)-[\w-]+/
const HAN = /[一-鿿]/

const splitContext = (ctx) => {
  const m = ctx.match(/^(.*)⟦(.*)⟧(.*)$/s)
  if (!m) throw new Error(`出現處前後文缺 ⟦⟧：${ctx}`)
  return { before: m[1], hit: m[2], after: m[3] }
}

// 讀稿頁界：[{bookPage, para, offset}]，para 與 offset 是該頁起始處。
export function pageAt(pageBreaks, para, offset) {
  let cur = null
  for (const b of pageBreaks) {
    if (b.para < para || (b.para === para && b.offset <= offset)) cur = b
  }
  return cur?.bookPage ?? null
}

// 讀稿段落與檢索語料同一份才採用它的頁界；對不上就不給頁碼。
function pageSourceFor(record, draft) {
  if (!draft?.pageBreaks?.length) return null
  const same = draft.paragraphs.map((p) => p.trim()).filter(Boolean).join('\n') === record.text
  return same && draft.paragraphs.length === record.text.split('\n').length ? draft.pageBreaks : null
}

// 年目標題「1916　民國 5 年」取後半作標示。
function yearLabel(record) {
  const tail = record.title?.split('　')[1]
  return tail ? `${record.ce} 年（${tail}）` : `${record.ce} 年`
}

function collapse(locators, kind) {
  if (locators.length <= RANGE_OVER) return locators
  return [{ from: locators[0][kind], to: locators[locators.length - 1][kind] }]
}

// names：names.tsv 的列；occurrences：name-occurrences.tsv 的列；records：檢索語料的 records；
// drafts：{ id: 讀稿 }，只取其中的 paragraphs 與 pageBreaks。
export function buildIndex({ names, occurrences, records, drafts }) {
  const recById = new Map(records.map((r) => [r.id, r]))
  const order = new Map(records.map((r, i) => [r.id, i]))
  const known = new Set(names.map((n) => n.sort))
  for (const o of occurrences) {
    if (!known.has(o.sort)) throw new Error(`判定表的 sort「${o.sort}」不在人名表：${o.docId} ${o.context}`)
  }
  const entries = []
  for (const n of names) {
    const yes = occurrences.filter((o) => o.sort === n.sort && o.verdict === '是')
    if (!yes.length) continue
    const body = new Map()
    const chron = new Map()
    for (const o of yes) {
      const rec = recById.get(o.docId)
      if (!rec) throw new Error(`${n.sort}：出現處的篇「${o.docId}」不在檢索語料`)
      if (rec.type === 'chronology') {
        const g = chron.get(rec.ce) ?? { ce: rec.ce, label: yearLabel(rec), count: 0 }
        g.count += 1
        chron.set(rec.ce, g)
        continue
      }
      const paras = rec.text.split('\n')
      const para = Number(o.para)
      const { before, hit, after } = splitContext(o.context)
      const at = paras[para]?.indexOf(before + hit + after)
      if (at === undefined || at < 0) throw new Error(`${n.sort}：${o.docId} 段 ${para} 找不到前後文，回原頁重判：${o.context}`)
      const page = pageAt(pageSourceFor(rec, drafts[o.docId]) ?? [], para, at + before.length)
      const g = body.get(o.docId) ?? { id: o.docId, title: rec.title, count: 0, hits: [] }
      g.count += 1
      g.hits.push({ para, page })
      body.set(o.docId, g)
    }
    const bodyGroups = [...body.values()]
      .sort((a, b) => order.get(a.id) - order.get(b.id))
      .map((g) => {
        const byPage = g.hits.every((h) => h.page !== null)
        const kind = byPage ? 'page' : 'para'
        const keys = [...new Set(g.hits.map((h) => (byPage ? h.page : h.para + 1)))].sort((a, b) => a - b)
        const locators = collapse(keys.map((k) => ({ [kind]: k })), kind)
        return { id: g.id, title: g.title, count: g.count, locators }
      })
    const chronGroups = [...chron.values()].sort((a, b) => a.ce - b.ce)
    const entry = { sort: n.sort, display: n.display, role: n.role }
    if (n.gloss) entry.gloss = n.gloss
    entry.occurrences = yes.length
    entry.body = bodyGroups
    entry.chronology = chronGroups
    entries.push(entry)
  }
  // 字號與別稱：比對式裡除本名以外的純字串，立互見條目。
  const have = new Set(entries.map((e) => e.sort))
  for (const n of names) {
    if (!have.has(n.sort)) continue
    const raw = n.patterns_zh?.trim()
    if (!raw || raw === '-') continue
    for (const p of raw.split(';').map((s) => s.trim()).filter(Boolean)) {
      if (p === n.display || p === n.sort || /[\\^$.*+?()[\]{}|]/.test(p)) continue
      entries.push({ sort: p, display: p, see: n.sort })
    }
  }
  entries.sort((a, b) => strokeOrder.compare(a.sort, b.sort) || (a.see ? 1 : 0) - (b.see ? 1 : 0))
  return {
    schemaVersion: INDEX_VERSION,
    kind: 'persons',
    stats: { entries: entries.length, mainEntries: entries.filter((e) => !e.see).length, occurrences: entries.reduce((s, e) => s + (e.occurrences ?? 0), 0) },
    entries,
  }
}

// 核對索引 JSON 自身：條目鍵、互見指向、出現處數與分組一致、公開面字串。回傳錯誤清單。
export function validateIndex(index) {
  const errors = []
  if (index.schemaVersion !== INDEX_VERSION) errors.push(`schemaVersion 應為 ${INDEX_VERSION}`)
  const sorts = new Set()
  for (const e of index.entries ?? []) {
    if (!e.sort || !e.display) errors.push(`條目缺 sort 或 display：${JSON.stringify(e)}`)
    if (sorts.has(e.sort)) errors.push(`sort 重複：${e.sort}`)
    sorts.add(e.sort)
  }
  const mains = new Set((index.entries ?? []).filter((e) => !e.see).map((e) => e.sort))
  let total = 0
  for (const e of index.entries ?? []) {
    if (e.see !== undefined) {
      if (!mains.has(e.see)) errors.push(`${e.sort}：「見」指向的 sort「${e.see}」不是索引中的本名條目`)
      if (e.body || e.chronology || e.occurrences !== undefined) errors.push(`${e.sort}：互見條目不得帶出現處`)
      continue
    }
    const sum = [...e.body, ...e.chronology].reduce((s, g) => s + g.count, 0)
    if (!(e.occurrences >= 1)) errors.push(`${e.sort}：本名條目沒有出現處`)
    if (sum !== e.occurrences) errors.push(`${e.sort}：出現處數 ${e.occurrences} 與分組合計 ${sum} 不同`)
    for (const g of e.body) if (!g.locators.length) errors.push(`${e.sort}：${g.id} 沒有定位`)
    total += e.occurrences
  }
  if (index.stats?.occurrences !== total) errors.push(`stats.occurrences ${index.stats?.occurrences} 與條目合計 ${total} 不同`)
  const scan = (v, path) => {
    if (typeof v === 'string') {
      const word = FORBIDDEN_WORDS.find((w) => v.includes(w))
      if (word) errors.push(`${path} 含公開面不得出現的字串「${word}」`)
      if (HAN.test(v) && FRONT_ID.test(v)) errors.push(`${path} 的文句帶工程編號`)
    } else if (Array.isArray(v)) v.forEach((x, i) => scan(x, `${path}[${i}]`))
    else if (v && typeof v === 'object') for (const [k, x] of Object.entries(v)) {
      const word = FORBIDDEN_WORDS.find((w) => k.includes(w))
      if (word) errors.push(`${path}.${k} 的鍵含「${word}」`)
      scan(x, `${path}.${k}`)
    }
  }
  scan(index, '$')
  return errors
}

// 逐人對帳：判定表判「是」的筆數與索引 occurrences。
export function reconcile(index, occurrences) {
  const yes = new Map()
  for (const o of occurrences) if (o.verdict === '是') yes.set(o.sort, (yes.get(o.sort) ?? 0) + 1)
  const inIndex = new Map(index.entries.filter((e) => !e.see).map((e) => [e.sort, e.occurrences]))
  const rows = [...new Set([...yes.keys(), ...inIndex.keys()])].map((sort) => ({ sort, tsv: yes.get(sort) ?? 0, json: inIndex.get(sort) ?? 0 }))
  return rows
}
