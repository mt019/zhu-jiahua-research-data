#!/usr/bin/env node
// 人名索引的負向測試：各壞一處，要求建置或核對報出來。接在 npm run validate 裡，通過時只印一行。
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { loadSources } from './build-register-index.mjs'
import { buildIndex, validateIndex } from './lib/register-index.mjs'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8')
const NAMES = read('data/materials/register/names.tsv')
const OCC = read('data/materials/register/name-occurrences.tsv')
const failures = []
const expect = (name, ok) => { if (!ok) failures.push(name) }

const base = buildIndex(loadSources())
expect('基準索引應通過自身核對', validateIndex(base).length === 0)
const countOf = (index, sort) => index.entries.find((e) => e.sort === sort && !e.see)?.occurrences

// 1. 判定表某列由「是」改「否」，該人出現處數減一。
{
  const lines = OCC.split('\n')
  const i = lines.findIndex((l) => l.split('\t')[2] === '貝倫子' && l.split('\t')[4] === '是')
  const cells = lines[i].split('\t'); cells[4] = '否'; lines[i] = cells.join('\t')
  const idx = buildIndex(loadSources(ROOT, { occurrences: lines.join('\n') }))
  expect('判定改否後出現處數減一', countOf(idx, '貝倫子') === countOf(base, '貝倫子') - 1)
  expect('改否不影響他人', countOf(idx, '端方') === countOf(base, '端方'))
}

// 2. names.tsv 刪一人（連同其判定列），索引無該條；只刪人名而留判定列則建置報錯。
{
  const noName = (text) => text.split('\n').filter((l) => l.split('\t')[0] !== '端方').join('\n')
  const noOcc = OCC.split('\n').filter((l) => l.split('\t')[2] !== '端方').join('\n')
  const idx = buildIndex(loadSources(ROOT, { names: noName(NAMES), occurrences: noOcc }))
  expect('刪一人後索引無該條', !idx.entries.some((e) => e.sort === '端方') && idx.stats.mainEntries === base.stats.mainEntries - 1)
  let threw = false
  try { buildIndex(loadSources(ROOT, { names: noName(NAMES) })) } catch { threw = true }
  expect('只刪人名而留判定列應報錯', threw)
}

// 3. 互見指向不存在的 sort。
{
  const bad = structuredClone(base)
  bad.entries.find((e) => e.see).see = '不存在的鍵'
  expect('互見指向不存在的 sort 應報錯', validateIndex(bad).some((m) => m.includes('不是索引中的本名條目')))
  const dup = structuredClone(base)
  dup.entries[0].occurrences += 1
  expect('出現處數與分組不符應報錯', validateIndex(dup).some((m) => m.includes('分組合計')))
}

// 4. 索引 JSON 含 FRONT_WORDS 字串時，validate-related 報錯；未動手腳的對照組要通過。
{
  const run = (mutate) => {
    const t = fs.mkdtempSync(path.join(os.tmpdir(), 'zjr-index-'))
    for (const rel of ['data/derived', 'data/processed/external-drafts', 'data/processed/related-documents.json', 'data/processed/register-index.json']) {
      fs.cpSync(path.join(ROOT, rel), path.join(t, rel), { recursive: true })
    }
    if (mutate) {
      const p = path.join(t, 'data/processed/register-index.json')
      const j = JSON.parse(fs.readFileSync(p, 'utf8'))
      mutate(j)
      fs.writeFileSync(p, JSON.stringify(j))
    }
    const r = spawnSync(process.execPath, [path.join(ROOT, 'engineering/scripts/validate-related.mjs'), '--root', t], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] })
    fs.rmSync(t, { recursive: true, force: true })
    return r.status
  }
  expect('對照組（未改動）validate-related 應通過', run(null) === 0)
  expect('索引含「資料層」validate-related 應報錯', run((j) => { j.entries[0].gloss = '見資料層。' }) !== 0)
  expect('自身核對也擋公開面字串', (() => { const b = structuredClone(base); b.entries[0].gloss = '待判'; return validateIndex(b).length > 0 })())
}

if (failures.length) {
  for (const f of failures) console.error(`✗ ${f}`)
  process.exit(1)
}
console.log('人名索引負向測試通過（判定改否、刪一人、互見錯指、公開面字串）。')
