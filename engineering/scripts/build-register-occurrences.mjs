#!/usr/bin/env node
// 人名表 data/materials/register/names.tsv 對全站語料（檢索語料 search-corpus.json，含讀稿、
// 已校訂篇、書外件、年表）比對，產生或核對出現處判定表 name-occurrences.tsv。
//
//   node engineering/scripts/build-register-occurrences.mjs           # 合併新命中（記「待判」）後寫檔
//   node engineering/scripts/build-register-occurrences.mjs --check   # 只核對，表與重算結果不同即非零退出
//
// 既有判定在重算後找不到原列（校訂改字、比對式改動）時，寫檔模式停下不寫，列出那幾列；
// 確認要捨棄才加 --drop-stale。
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import {
  VERDICTS, OCC_COLUMNS, parseTsv, commentLines, findOccurrences, mergeOccurrences, formatOccurrences,
} from './lib/register-match.mjs'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
const NAMES = path.join(ROOT, 'data/materials/register/names.tsv')
const OCC = path.join(ROOT, 'data/materials/register/name-occurrences.tsv')
const CORPUS = path.join(ROOT, 'data/processed/search-corpus.json')
const GLOSS = path.join(ROOT, 'data/materials/register/names-gloss.tsv')
const GLOSS_COLUMNS = ['sort', '原文名', '生卒', '身分', 'quote', 'source_url', 'source_level', 'retrieved', 'gloss', 'note']

const NAME_COLUMNS = ['sort', 'display', 'patterns_en', 'patterns_de', 'role', 'note', 'works', 'patterns_zh', 'gloss', 'source', 'verification_status', 'person_id']
const STATUSES = ['project_attested', 'needs_verification', 'verified_external']
const OCC_HEADER = [
  '# 人名出現處判定表：names.tsv 的比對式在全站語料命中之處，逐處判定是否指該人。',
  '# 欄：docId、段序（0 起算，與讀稿 paragraphs 同）、sort（names.tsv 的鍵）、原文（⟦⟧界定命中字，前後各帶至多八字）、判定（是／否／待判）、註記。',
  '# 新命中由 engineering/scripts/build-register-occurrences.mjs 補進來並記「待判」；只改判定與註記兩欄，其餘欄由腳本產生。',
  '# 未校辨讀稿上的命中照站主 2026-11-02 裁定，逐處判定後才進索引；單姓稱呼同樣逐處判。',
]

const args = new Set(process.argv.slice(2))
const check = args.has('--check')
const errors = []

const corpus = JSON.parse(fs.readFileSync(CORPUS, 'utf8'))
const records = corpus.records.map((r) => ({ id: r.id, text: r.text }))
const recordIds = new Set(records.map((r) => r.id))

const namesTable = parseTsv(fs.readFileSync(NAMES, 'utf8'))
if (namesTable.header.join('\t') !== NAME_COLUMNS.join('\t')) {
  errors.push(`names.tsv 表頭應為 ${NAME_COLUMNS.join(', ')}`)
}
const entities = namesTable.rows
const sorts = new Set()
for (const e of entities) {
  if (!e.sort || !e.display) errors.push(`names.tsv 有一列缺 sort 或 display：${JSON.stringify(e)}`)
  if (sorts.has(e.sort)) errors.push(`names.tsv 的 sort 重複：${e.sort}`)
  sorts.add(e.sort)
  if (!STATUSES.includes(e.verification_status)) errors.push(`${e.sort}：verification_status「${e.verification_status}」不在 ${STATUSES.join('／')}`)
  for (const w of e.works.split(',').map((s) => s.trim()).filter(Boolean)) {
    if (!recordIds.has(w)) errors.push(`${e.sort}：works 所列「${w}」不在檢索語料`)
  }
}

// names.tsv 的 gloss 只能抄自 names-gloss.tsv 的 A、B 級來源；C、D 級只是線索，不得寫進 gloss。
const glossTable = parseTsv(fs.readFileSync(GLOSS, 'utf8'))
if (glossTable.header.join('\t') !== GLOSS_COLUMNS.join('\t')) errors.push(`names-gloss.tsv 表頭應為 ${GLOSS_COLUMNS.join(', ')}`)
const glossBySort = new Map()
for (const g of glossTable.rows) {
  if (!sorts.has(g.sort)) errors.push(`names-gloss.tsv 的 sort「${g.sort}」不在 names.tsv`)
  if (!['A', 'B', 'C', 'D'].includes(g.source_level)) errors.push(`names-gloss.tsv ${g.sort}：source_level「${g.source_level}」不在 A／B／C／D`)
  if (!g.quote || !/^https?:\/\//.test(g.source_url)) errors.push(`names-gloss.tsv ${g.sort}：缺 quote 或 source_url`)
  if (['A', 'B'].includes(g.source_level)) {
    if (!g.gloss) errors.push(`names-gloss.tsv ${g.sort}：A、B 級來源要寫 gloss`)
    if (glossBySort.has(g.sort)) errors.push(`names-gloss.tsv ${g.sort}：A、B 級列只能有一列`)
    glossBySort.set(g.sort, g.gloss)
  } else if (g.gloss) errors.push(`names-gloss.tsv ${g.sort}：${g.source_level} 級來源不得寫 gloss`)
}
for (const e of entities) {
  const expected = glossBySort.get(e.sort) ?? ''
  if (e.gloss !== expected) errors.push(`${e.sort}：names.tsv 的 gloss 與 names-gloss.tsv 的 A、B 級列不一致（應為「${expected}」）`)
  if ((e.verification_status === 'verified_external') !== glossBySort.has(e.sort)) {
    errors.push(`${e.sort}：verification_status 為 verified_external 若且唯若 names-gloss.tsv 有 A、B 級列`)
  }
}

const occText = fs.existsSync(OCC) ? fs.readFileSync(OCC, 'utf8') : ''
const occTable = occText ? parseTsv(occText) : { header: OCC_COLUMNS, rows: [] }
if (occTable.header.join('\t') !== OCC_COLUMNS.join('\t')) errors.push(`name-occurrences.tsv 表頭應為 ${OCC_COLUMNS.join(', ')}`)
for (const row of occTable.rows) {
  if (!VERDICTS.includes(row.verdict)) errors.push(`判定「${row.verdict}」不在 ${VERDICTS.join('／')}：${row.docId} ${row.context}`)
  if (!sorts.has(row.sort)) errors.push(`判定表的 sort「${row.sort}」不在 names.tsv：${row.docId} ${row.context}`)
}

const found = findOccurrences(records, entities, corpus.variants)
const { rows, stale } = mergeOccurrences(found, occTable.rows, records.map((r) => r.id))
const dropStale = !check && args.has('--drop-stale')
for (const row of dropStale ? [] : stale) {
  errors.push(`判定表這一列在重算後找不到（校訂改字或比對式改動，回原頁圖重判）：${row.docId} 段 ${row.para} ${row.sort} ${row.context} → ${row.verdict}`)
}

// works 所列各篇：判完而沒有一處「是」就是比對式或判定出了錯。
const pending = []
for (const e of entities) {
  for (const w of e.works.split(',').map((s) => s.trim()).filter(Boolean)) {
    const mine = rows.filter((r) => r.sort === e.sort && r.docId === w)
    if (!mine.length) errors.push(`${e.sort}：works 列了 ${w}，比對不到任何一處`)
    else if (!mine.some((r) => r.verdict === '是')) {
      if (mine.some((r) => r.verdict === '待判')) pending.push(`${e.sort}@${w}`)
      else errors.push(`${e.sort}：works 列了 ${w}，該篇的命中全判「否」`)
    }
  }
}

const comments = commentLines(occText)
const output = formatOccurrences(comments.length ? comments : OCC_HEADER, rows)
const tally = Object.fromEntries(VERDICTS.map((v) => [v, rows.filter((r) => r.verdict === v).length]))
const docs = new Set(rows.map((r) => r.docId))
console.log(`人名 ${entities.length} 條；命中 ${rows.length} 處、${docs.size} 篇（是 ${tally['是']}、否 ${tally['否']}、待判 ${tally['待判']}）`)
if (pending.length) console.log(`works 所列而尚待判定：${pending.join('、')}`)

if (check) {
  if (output !== occText) errors.push('name-occurrences.tsv 與重算結果不同（有新命中未補進表），不帶 --check 重跑本腳本')
} else if (!errors.length) {
  fs.writeFileSync(OCC, output)
  console.log(`寫入 ${path.relative(ROOT, OCC)}${dropStale && stale.length ? `，捨棄 ${stale.length} 列舊判定` : ''}`)
}

if (errors.length) {
  for (const e of errors) console.error(`✗ ${e}`)
  process.exit(1)
}
