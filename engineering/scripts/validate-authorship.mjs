#!/usr/bin/env node
// 撰稿情形母本 data/materials/speeches/authorship.tsv 的固定檢查。
// 母本一篇一列，category 標親撰、記錄、代擬或未明；記錄必須有直接證據（確證）；
// 代擬可標推定，但 evidence 須是文獻證據（2026-12-14 站主「標代擬（推定），放寬規則」）；
// 文體推定只准用在詩作的親撰。
// 篇單取 data/processed/reading-drafts/ZJH-NNN.json（不含 ZJH-FM-*），母本與它逐篇相等；
// 篇單讀到 0 篇即失敗，不當作全部合格。
// 負向測試：第一個參數指到另一份 tsv 即檢查那一份（見 test-authorship.mjs）。

import { readFileSync, readdirSync } from 'node:fs'

const TSV = process.argv[2] || 'data/materials/speeches/authorship.tsv'
const DRAFTS = 'data/processed/reading-drafts'
const GENRES = new Set(['書信', '詩作', '講詞', '文章', '公文', '電報', '序跋', '題辭', '其他'])
const CATEGORIES = new Set(['親撰', '記錄', '代擬', '未明'])
const CONFIDENCES = new Set(['確證', '推定'])
const COLUMNS = ['pieceId', 'genre', 'category', 'drafter', 'evidence', 'confidence']

const problems = []
const fail = (msg) => problems.push(msg)

const ids = readdirSync(DRAFTS)
  .map((n) => /^(ZJH-\d{3})\.json$/.exec(n)?.[1])
  .filter(Boolean)
  .sort()
if (ids.length === 0) {
  console.error(`${DRAFTS} 讀不到任何 ZJH-NNN.json，篇單是空的，檢查不成立`)
  process.exit(1)
}

const lines = readFileSync(TSV, 'utf8').split('\n').filter((l) => l.length > 0 && !l.startsWith('#'))
const header = (lines.shift() || '').split('\t')
if (header.join('\t') !== COLUMNS.join('\t')) fail(`欄名須為 ${COLUMNS.join('、')}，實際 ${header.join('、')}`)

const seen = new Map()
lines.forEach((line, n) => {
  const cells = line.split('\t')
  const where = `第 ${n + 1} 列（${cells[0] || '無 pieceId'}）`
  if (cells.length !== COLUMNS.length) { fail(`${where}：欄數 ${cells.length}，應為 ${COLUMNS.length}`); return }
  const [pieceId, genre, category, drafter, evidence, confidence] = cells
  if (seen.has(pieceId)) fail(`${where}：pieceId 重複`)
  seen.set(pieceId, true)
  if (!GENRES.has(genre)) fail(`${where}：genre「${genre}」不在 ${[...GENRES].join('／')}`)
  if (!CATEGORIES.has(category)) { fail(`${where}：category「${category}」不在 ${[...CATEGORIES].join('／')}`); return }
  if (confidence !== '' && !CONFIDENCES.has(confidence)) fail(`${where}：confidence「${confidence}」不在 確證／推定`)
  if (category === '未明') {
    if (confidence !== '') fail(`${where}：未明不填 confidence`)
    if (drafter !== '') fail(`${where}：未明不填 drafter`)
    return
  }
  if (confidence === '') fail(`${where}：${category}須填 confidence`)
  if (category === '代擬' || category === '記錄') {
    if (evidence.trim() === '') fail(`${where}：${category}的 evidence 不得空`)
    if (category === '記錄' && confidence === '推定') fail(`${where}：記錄須有直接證據，confidence 不得為推定`)
    if (category === '代擬' && confidence === '推定' && evidence.startsWith('依文體推定')) fail(`${where}：代擬推定須依文獻證據，不得依文體推定`)
  }
  if (category === '記錄' && drafter.trim() === '') fail(`${where}：記錄須填記錄者姓名`)
  if (category === '親撰') {
    if (drafter !== '') fail(`${where}：親撰不填 drafter`)
    const byGenre = genre === '書信' || genre === '詩作'
    if (!byGenre && confidence !== '確證') fail(`${where}：親撰而 genre 為「${genre}」，須 confidence 確證並附證據`)
    if (confidence === '確證' && evidence.trim() === '') fail(`${where}：親撰標確證，evidence 不得空`)
    if (confidence === '推定') {
      if (!byGenre) fail(`${where}：推定只用於書信與詩作`)
      if (!evidence.startsWith('依文體推定')) fail(`${where}：推定的 evidence 須以「依文體推定」起頭`)
    }
  }
})

for (const id of ids) if (!seen.has(id)) fail(`${id}：母本缺這一篇`)
for (const id of seen.keys()) if (!ids.includes(id)) fail(`${id}：母本有而 ${DRAFTS} 沒有`)

if (problems.length > 0) {
  console.error(`撰稿情形母本有 ${problems.length} 處不合：`)
  for (const p of problems) console.error(`  ${p}`)
  process.exit(1)
}
console.log(`撰稿情形母本：${ids.length} 篇逐篇相符，欄位合法。`)
