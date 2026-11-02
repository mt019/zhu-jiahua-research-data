// 索引實體表的比對與出現處判定表的合併。框架無關：不 import 任何前端套件，
// 遷到 Vue 版或改由別的建置腳本呼叫時原樣沿用。
//
// 出現處的定位照哥德件 side-marks.tsv：篇號、段序、被比對到的字以⟦⟧界定並帶前後文，
// 不記字元位移。校訂改字之後重跑，前後文對不上的列就報出來，由人回原頁圖重判。

export const VERDICTS = ['是', '否', '待判']
export const OCC_COLUMNS = ['docId', 'para', 'sort', 'context', 'verdict', 'note']
export const CONTEXT_SPAN = 8
const CONTEXT_MAX = 24

// 讀 TSV：# 開頭的行是說明，第一個非說明行是表頭。
export function parseTsv(text) {
  const lines = text.split('\n').filter((l) => l.length && !l.startsWith('#'))
  if (!lines.length) return { header: [], rows: [] }
  const header = lines[0].split('\t')
  const rows = lines.slice(1).map((line, i) => {
    const cells = line.split('\t')
    if (cells.length > header.length) throw new Error(`第 ${i + 2} 個資料行有 ${cells.length} 欄，表頭只有 ${header.length} 欄`)
    return Object.fromEntries(header.map((h, j) => [h, cells[j] ?? '']))
  })
  return { header, rows }
}

export function commentLines(text) {
  return text.split('\n').filter((l) => l.startsWith('#'))
}

// 異體字折合：variants 是一對一的單字映射（取自檢索語料），折合前後等長，位置可共用。
export function fold(str, variants) {
  let out = ''
  for (const ch of str) out += variants[ch] ?? ch
  return out
}

// patterns_zh：分號分隔的正規式；「-」表示只作上位條目、不比對；空白時用 display。
export function compilePatterns(entity, variants) {
  const raw = entity.patterns_zh?.trim()
  if (raw === '-') return []
  const list = raw ? raw.split(';').map((p) => p.trim()).filter(Boolean) : [entity.display]
  return list.map((p) => new RegExp(fold(p, variants), 'gu'))
}

// 在一段文字裡找一個實體的所有命中；同一實體的幾個比對式重疊時只留最長的一處。
function entityHits(paragraph, folded, regexes) {
  const hits = []
  for (const re of regexes) {
    re.lastIndex = 0
    for (const m of folded.matchAll(re)) {
      if (!m[0].length) continue
      hits.push({ start: m.index, end: m.index + m[0].length })
    }
  }
  hits.sort((a, b) => a.start - b.start || b.end - a.end)
  const kept = []
  for (const h of hits) {
    const last = kept[kept.length - 1]
    if (last && h.start < last.end) continue
    kept.push(h)
  }
  return kept.map((h) => ({ ...h, text: paragraph.slice(h.start, h.end) }))
}

function contextString(paragraph, start, end, span) {
  return `${paragraph.slice(Math.max(0, start - span), start)}⟦${paragraph.slice(start, end)}⟧${paragraph.slice(end, end + span)}`
}

// 前後文在同一段裡重複時把窗口加寬，加到 CONTEXT_MAX 仍重複就報錯。
function uniqueContext(paragraph, hit, allHits) {
  for (let span = CONTEXT_SPAN; span <= CONTEXT_MAX; span += 4) {
    const ctx = contextString(paragraph, hit.start, hit.end, span)
    const same = allHits.filter((h) => contextString(paragraph, h.start, h.end, span) === ctx)
    if (same.length === 1) return ctx
  }
  throw new Error(`同一段裡有兩處前後 ${CONTEXT_MAX} 字都相同的命中：${contextString(paragraph, hit.start, hit.end, CONTEXT_SPAN)}`)
}

// records：[{ id, text }]，text 以換行分段，段序 0 起算（與讀稿 paragraphs 一致）。
export function findOccurrences(records, entities, variants) {
  const compiled = entities.map((e) => ({ sort: e.sort, regexes: compilePatterns(e, variants) }))
  const out = []
  for (const record of records) {
    record.text.split('\n').forEach((paragraph, para) => {
      const folded = fold(paragraph, variants)
      for (const { sort, regexes } of compiled) {
        if (!regexes.length) continue
        const hits = entityHits(paragraph, folded, regexes)
        for (const hit of hits) {
          out.push({ docId: record.id, para: String(para), sort, context: uniqueContext(paragraph, hit, hits), start: hit.start })
        }
      }
    })
  }
  return out
}

export const occurrenceKey = (o) => `${o.docId}\t${o.para}\t${o.sort}\t${o.context}`

// 把本次比對結果與既有判定合併：判定沿用，新命中記「待判」，
// 既有列在本次比對裡找不到的（校訂改了字、比對式改了）列為 stale，交人重判。
export function mergeOccurrences(found, existing, recordOrder) {
  const byKey = new Map(existing.map((row) => [occurrenceKey(row), row]))
  const seen = new Set()
  const rows = found.map((o) => {
    const key = occurrenceKey(o)
    seen.add(key)
    const prior = byKey.get(key)
    return { ...o, verdict: prior?.verdict || '待判', note: prior?.note || '' }
  })
  const stale = existing.filter((row) => !seen.has(occurrenceKey(row)))
  const order = new Map(recordOrder.map((id, i) => [id, i]))
  rows.sort((a, b) => (order.get(a.docId) - order.get(b.docId)) || (a.para - b.para) || (a.start - b.start) || a.sort.localeCompare(b.sort))
  return { rows, stale }
}

export function formatOccurrences(comments, rows) {
  const body = rows.map((r) => OCC_COLUMNS.map((c) => r[c] ?? '').join('\t'))
  return [...comments, OCC_COLUMNS.join('\t'), ...body].join('\n') + '\n'
}
