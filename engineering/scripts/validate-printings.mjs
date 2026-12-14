#!/usr/bin/env node
// 同文異本母本 data/materials/speeches/printings.tsv 的固定檢查。
// 一列一筆刊載：pieceId 須在言論集目次（data/derived/toc_index.json），bksyId 全表不重複且為「7:」加
// 32 位十六進位，relation 屬五類，year 為四位數，rawPdf 填了就須指到存在的檔。
// 目次讀到 0 篇、母本讀到 0 列都算失敗，不當作全部合格。
// 負向測試：第一個參數指到另一份 tsv 即檢查那一份（見 test-printings.mjs）。

import { readFileSync, existsSync } from 'node:fs'

const TSV = process.argv[2] || 'data/materials/speeches/printings.tsv'
const TOC = 'data/derived/toc_index.json'
const RELATIONS = new Set(['原刊', '重刊', '轉載', '節錄', '未定'])
const COLUMNS = ['pieceId', 'bksyId', 'titleInPrint', 'titleInPrintTc', 'periodical', 'year', 'issue', 'pages', 'relation', 'author2', 'basis', 'rawPdf']
const REQUIRED = ['pieceId', 'bksyId', 'titleInPrint', 'titleInPrintTc', 'periodical', 'year', 'pages', 'relation', 'basis']

const problems = []
const fail = (msg) => problems.push(msg)

const ids = new Set(JSON.parse(readFileSync(TOC, 'utf8')).items.map((x) => x.id))
if (ids.size === 0) {
  console.error(`${TOC} 讀不到任何篇目，目次是空的，檢查不成立`)
  process.exit(1)
}

const lines = readFileSync(TSV, 'utf8').split('\n').filter((l) => l.length > 0 && !l.startsWith('#'))
const header = (lines.shift() || '').split('\t')
if (header.join('\t') !== COLUMNS.join('\t')) fail(`欄名須為 ${COLUMNS.join('、')}，實際 ${header.join('、')}`)
if (lines.length === 0) {
  console.error(`${TSV} 沒有資料列，檢查不成立`)
  process.exit(1)
}

const seenBksy = new Map()
const pieces = new Set()
lines.forEach((line, n) => {
  const cells = line.split('\t')
  const where = `第 ${n + 1} 列（${cells[0] || '無 pieceId'}）`
  if (cells.length !== COLUMNS.length) { fail(`${where}：欄數 ${cells.length}，應為 ${COLUMNS.length}`); return }
  const row = Object.fromEntries(COLUMNS.map((c, i) => [c, cells[i]]))
  for (const c of REQUIRED) if (row[c].trim() === '') fail(`${where}：${c} 不得空`)
  if (!ids.has(row.pieceId)) fail(`${where}：pieceId 不在 ${TOC}`)
  pieces.add(row.pieceId)
  if (!/^7:[0-9a-f]{32}$/.test(row.bksyId)) fail(`${where}：bksyId「${row.bksyId}」格式不合`)
  if (seenBksy.has(row.bksyId)) fail(`${where}：bksyId 與第 ${seenBksy.get(row.bksyId)} 列重複`)
  seenBksy.set(row.bksyId, n + 1)
  if (!/^\d{4}$/.test(row.year)) fail(`${where}：year「${row.year}」須為四位數`)
  if (!RELATIONS.has(row.relation)) fail(`${where}：relation「${row.relation}」不在 ${[...RELATIONS].join('／')}`)
  if (row.relation !== '未定' && !row.basis.includes('；')) fail(`${where}：relation 為「${row.relation}」，basis 須附判定理由（以全形分號接在判屬依據之後）`)
  if (row.rawPdf !== '' && !existsSync(row.rawPdf)) fail(`${where}：rawPdf「${row.rawPdf}」不存在`)
})

if (problems.length > 0) {
  console.error(`同文異本母本有 ${problems.length} 處不合：`)
  for (const p of problems) console.error(`  ${p}`)
  process.exit(1)
}
console.log(`同文異本母本：${lines.length} 筆刊載、涵蓋 ${pieces.size} 篇，欄位合法。`)
