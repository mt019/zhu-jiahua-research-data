#!/usr/bin/env node
// 人名索引：由 names.tsv 與 name-occurrences.tsv（只取判定為「是」者）產出 data/processed/register-index.json。
//
//   node engineering/scripts/build-register-index.mjs           # 重建並寫檔，印逐人對帳
//   node engineering/scripts/build-register-index.mjs --check   # 只比對現有 JSON 與重建結果，並核 JSON 自身
//
// 正文出現處的頁碼取自讀稿 data/processed/reading-drafts/<篇號>.json 的 pageBreaks（段序加段內位移對原書頁碼）；
// 讀稿與檢索語料的正文對不上，或沒有頁界的篇，改以段序定位。
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseTsv } from './lib/register-match.mjs'
import { buildIndex, validateIndex, reconcile } from './lib/register-index.mjs'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
const OUT = path.join(ROOT, 'data/processed/register-index.json')

export function loadSources(root = ROOT, overrides = {}) {
  const read = (rel) => fs.readFileSync(path.join(root, rel), 'utf8')
  const names = parseTsv(overrides.names ?? read('data/materials/register/names.tsv')).rows
  const occurrences = parseTsv(overrides.occurrences ?? read('data/materials/register/name-occurrences.tsv')).rows
  const corpus = JSON.parse(read('data/processed/search-corpus.json'))
  const drafts = {}
  for (const dir of ['reading-drafts', 'external-drafts']) {
    const full = path.join(root, 'data/processed', dir)
    if (!fs.existsSync(full)) continue
    for (const f of fs.readdirSync(full).filter((x) => /^ZJ[HR]-.*\.json$/.test(x))) {
      drafts[f.replace(/\.json$/, '')] = JSON.parse(fs.readFileSync(path.join(full, f), 'utf8'))
    }
  }
  return { names, occurrences, records: corpus.records, drafts }
}

export const render = (index) => JSON.stringify(index, null, 2) + '\n'

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const check = process.argv.includes('--check')
  const errors = []
  const src = loadSources()
  let index
  try {
    index = buildIndex(src)
  } catch (e) {
    console.error(`✗ ${e.message}`)
    process.exit(1)
  }
  errors.push(...validateIndex(index))
  const rows = reconcile(index, src.occurrences)
  for (const r of rows) if (r.tsv !== r.json) errors.push(`${r.sort}：判定表判「是」${r.tsv} 處，索引 ${r.json} 處`)
  const out = render(index)
  if (check) {
    const cur = fs.existsSync(OUT) ? fs.readFileSync(OUT, 'utf8') : null
    if (cur === null) errors.push('data/processed/register-index.json 不存在，不帶 --check 重跑本腳本')
    else if (cur !== out) errors.push('register-index.json 與重建結果不同，不帶 --check 重跑本腳本')
  } else if (!errors.length) {
    fs.writeFileSync(OUT, out)
  }
  if (!check) {
    console.log('對帳（人名：判定表判「是」／索引出現處）')
    for (const r of rows) console.log(`  ${r.sort}\t${r.tsv}\t${r.json}\t${r.tsv === r.json ? '相符' : '不符'}`)
  }
  const pending = src.occurrences.filter((o) => o.verdict === '待判').length
  console.log(`索引 ${index.stats.entries} 條（本名 ${index.stats.mainEntries}），出現處 ${index.stats.occurrences} 處${pending ? `；判定表尚有待判 ${pending} 處未收` : ''}`)
  if (errors.length) {
    for (const e of errors) console.error(`✗ ${e}`)
    process.exit(1)
  }
}
