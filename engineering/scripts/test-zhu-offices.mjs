// 朱家驊歷任職務表：資料檢查與日期查詢測試。
// 檢查一：每個引用的近史所列號都存在、姓名是朱家驊、日期與該列所載相符。
// 檢查二：欄位精度與日期位數一致，起訖次序合理。
// 檢查三：已知日期的查詢結果。
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseZhuOffices, queryOffices, bounds } from './lib/zhu-offices.mjs'

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..')
const rows = parseZhuOffices(readFileSync(join(root, 'data/materials/register/zhu-offices.tsv'), 'utf8'))
const mh = readFileSync(join(root, 'data/materials/register/mhpeople-offices.tsv'), 'utf8').split('\n')
assert.ok(rows.length >= 40, `職務列數 ${rows.length}`)

const iso = (d) => d.split('/').map((p, i) => (i ? p.padStart(2, '0') : p)).join('-')
const precisionOf = (s) => ({ 4: 'year', 7: 'month', 10: 'day' })[s.length]

for (const r of rows) {
  assert.equal(r.start_precision, precisionOf(r.start), `${r.id} start_precision`)
  assert.equal(r.end_precision, precisionOf(r.end), `${r.id} end_precision`)
  assert.ok(bounds(r.start).lo <= bounds(r.end).hi, `${r.id} 起點晚於終點`)
  assert.ok(['exact', 'last_seen', 'inferred'].includes(r.end_kind), `${r.id} end_kind`)
  assert.ok(['主要', '兼任'].includes(r.tier), `${r.id} tier`)
  assert.ok(r.start_source && r.end_source, `${r.id} 缺出處`)
  if (r.alt_start || r.alt_end) assert.ok(r.alt_source && r.conflict, `${r.id} 有另說但沒標出處或衝突`)
  const values = [r.start, r.end, r.alt_start, r.alt_end].filter(Boolean)
  for (const src of [r.start_source, r.end_source]) {
    for (const part of src.split('；').filter((p) => p.startsWith('近史所'))) {
      for (const n of (part.match(/\d+/g) || []).map(Number)) {
        const line = mh[n - 1]
        assert.ok(line, `${r.id} 引用 L${n} 不存在`)
        const [name, date] = line.split('\t')
        assert.equal(name, '朱家驊', `${r.id} L${n} 姓名是 ${name}`)
        const d = iso(date)
        // 近史所列的日期須等於本列某個日期，或與年、月精度的日期同年同月。
        const ok = values.some((v) => v === d || d.startsWith(v) || v.startsWith(d))
        assert.ok(ok, `${r.id} L${n} 日期 ${d} 與 ${values.join('、')} 不符`)
      }
    }
  }
}

const names = (date, opts) => queryOffices(rows, date, opts).map((x) => `${x.status}:${x.office}`)
const has = (list, status, office) => list.some((s) => s.startsWith(`${status}:`) && s.includes(office))
const lacks = (list, office) => !list.some((s) => s.includes(office))

let a = names('1949-02')
assert.ok(has(a, 'certain', '行政院 政務委員（不管部會）'))
assert.ok(has(a, 'certain', '中央研究院 院長'))
assert.ok(lacks(a, '行政院 副院長'))
assert.ok(lacks(a, '教育部 部長'))

// 1949-06-20：副院長的起點近史所與年譜不同，列為 disputed。
a = names('1949-06-20')
assert.ok(has(a, 'disputed', '行政院 副院長'))
assert.ok(has(a, 'certain', '中央研究院 院長'))

a = names('1945-01-10')
assert.ok(has(a, 'certain', '教育部 部長（第二次）'))
assert.ok(lacks(a, '交通部 部長'))

// 1933-01：交通部部長在任，教育部部長（第一次）的終點兩說，列為 disputed。
a = names('1933-01-10')
assert.ok(has(a, 'certain', '交通部 部長'))
assert.ok(has(a, 'disputed', '教育部 部長（第一次）'))

a = names('1937-06-01')
assert.ok(has(a, 'certain', '浙江省政府 主席'))
assert.ok(has(a, 'certain', '中央研究院 總幹事'))

// 1960 年：總統府資政與院士；中央研究院院長已卸任。
a = names('1960-05-05')
assert.ok(has(a, 'certain', '總統府 資政'))
assert.ok(has(a, 'certain', '中央研究院 院士'))
assert.ok(lacks(a, '中央研究院 院長'))

assert.ok(has(names('1927-12-10'), 'certain', '浙江省政府 民政廳長'))
assert.ok(lacks(names('1927-12-09'), '浙江省政府 民政廳長'))

a = names('1949-02', { tiers: ['主要'] })
assert.ok(lacks(a, '稽勳委員會'))
assert.ok(has(a, 'certain', '中央研究院 院長'))

assert.equal(queryOffices(rows, '1963-01-04').length, 0)

console.log(`朱家驊歷任職務表：${rows.length} 列，檢查通過。`)
