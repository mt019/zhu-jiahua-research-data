// 朱家驊歷任職務表的讀取與日期查詢。框架無關，不 import 任何套件。
// 資料：data/materials/register/zhu-offices.tsv（欄位說明見同目錄 README.md）。
//
// 日期一律寫成 YYYY、YYYY-MM 或 YYYY-MM-DD，位數即精度。
// queryOffices(rows, 日期) 回傳該日（或該月、該年）涉及的職務，每筆帶 status：
//   certain  整段查詢期間落在確定在任的區間內
//   possible 落在主說的區間內，但起點或終點只有年或月的精度，無法確定當日是否在任
//   disputed 近史所與年譜（或年譜前後文）對起訖日期說法不同，落在兩說之間

const COLUMNS = ['id', 'office', 'tier', 'start', 'start_precision', 'end', 'end_precision', 'end_kind',
  'start_source', 'end_source', 'alt_start', 'alt_end', 'alt_source', 'conflict', 'note']

export function parseZhuOffices(text) {
  const lines = text.split('\n').filter((l) => l.trim() && !l.startsWith('#'))
  const header = lines[0].split('\t')
  if (header.join('\t') !== COLUMNS.join('\t')) throw new Error(`zhu-offices.tsv 欄位與預期不符：${header.join(',')}`)
  return lines.slice(1).map((line) => {
    const cells = line.split('\t')
    if (cells.length !== COLUMNS.length) throw new Error(`欄數 ${cells.length}，應為 ${COLUMNS.length}：${cells[0]}`)
    return Object.fromEntries(COLUMNS.map((c, i) => [c, cells[i]]))
  })
}

const DAY = 86400000
const dayNumber = (y, m, d) => Math.round(Date.UTC(y, m - 1, d) / DAY)

// 一個日期字串涵蓋的第一天與最後一天（以日序數表示）。
export function bounds(s) {
  const m = /^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?$/.exec(s)
  if (!m) throw new Error(`日期格式不符：${JSON.stringify(s)}`)
  const y = Number(m[1])
  if (!m[2]) return { lo: dayNumber(y, 1, 1), hi: dayNumber(y, 12, 31) }
  const mo = Number(m[2])
  if (!m[3]) return { lo: dayNumber(y, mo, 1), hi: dayNumber(y, mo + 1, 1) - 1 }
  return { lo: dayNumber(y, mo, Number(m[3])), hi: dayNumber(y, mo, Number(m[3])) }
}

export function queryOffices(rows, date, { tiers } = {}) {
  const q = bounds(date)
  const found = []
  for (const row of rows) {
    if (tiers && !tiers.includes(row.tier)) continue
    const s = bounds(row.start), e = bounds(row.end)
    const as = row.alt_start ? bounds(row.alt_start) : null
    const ae = row.alt_end ? bounds(row.alt_end) : null
    const primary = { lo: s.lo, hi: e.hi }
    const union = { lo: Math.min(s.lo, as?.lo ?? Infinity), hi: Math.max(e.hi, ae?.hi ?? -Infinity) }
    const certain = { lo: Math.max(s.hi, as?.hi ?? -Infinity), hi: Math.min(e.lo, ae?.lo ?? Infinity) }
    const overlaps = (r) => q.hi >= r.lo && q.lo <= r.hi
    if (!overlaps(union)) continue
    let status
    if (q.lo >= certain.lo && q.hi <= certain.hi) status = 'certain'
    else if (row.alt_start || row.alt_end) status = 'disputed'
    else status = 'possible'
    found.push({ ...row, status })
  }
  const rank = { certain: 0, possible: 1, disputed: 2 }
  return found.sort((a, b) => rank[a.status] - rank[b.status] || (a.tier === b.tier ? 0 : a.tier === '主要' ? -1 : 1) || a.start.localeCompare(b.start))
}
