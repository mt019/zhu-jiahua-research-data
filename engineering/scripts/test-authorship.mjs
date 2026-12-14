#!/usr/bin/env node
// validate-authorship.mjs 的反例測試：每個壞檔都要被擋下，原檔要通過。
import { readFileSync, writeFileSync, mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { spawnSync } from 'node:child_process'

const SRC = 'data/materials/speeches/authorship.tsv'
const text = readFileSync(SRC, 'utf8')
const dir = mkdtempSync(join(tmpdir(), 'authorship-'))
const run = (name, body) => {
  const f = join(dir, name)
  writeFileSync(f, body)
  return spawnSync('node', ['engineering/scripts/validate-authorship.mjs', f], { encoding: 'utf8' })
}
const edit = (id, fn) => text.split('\n').map((l) => (l.startsWith(`${id}\t`) ? fn(l.split('\t')).join('\t') : l)).join('\n')

const cases = [
  ['代擬證據清空', edit('ZJH-111', (c) => { c[4] = ''; return c })],
  ['代擬依文體推定', edit('ZJH-005', (c) => { c[2] = '代擬'; c[5] = '推定'; c[4] = '依文體推定（講詞）'; return c })],
  ['記錄推定', edit('ZJH-060', (c) => { c[5] = '推定'; return c })],
  ['講詞推定親撰', edit('ZJH-005', (c) => { c[2] = '親撰'; c[5] = '推定'; c[4] = '依文體推定（講詞）'; return c })],
  ['未明無證據改代擬', edit('ZJH-164', (c) => { c[2] = '代擬'; c[5] = '確證'; c[4] = ''; return c })],
  ['記錄缺記錄者', edit('ZJH-060', (c) => { c[3] = ''; return c })],
  ['缺一列', text.split('\n').filter((l) => !l.startsWith('ZJH-100\t')).join('\n')],
  ['genre 不合法', edit('ZJH-010', (c) => { c[1] = '雜文'; return c })],
  ['pieceId 重複', text.replace(/\nZJH-011\t/, '\nZJH-010\t')],
]
let bad = 0
const ok = run('ok.tsv', text)
if (ok.status !== 0) { console.error('原檔應通過而未通過：', ok.stderr); bad++ }
for (const [name, body] of cases) {
  const r = run(`${name}.tsv`, body)
  if (r.status === 0) { console.error(`未擋下：${name}`); bad++ } else console.log(`擋下：${name}`)
}
if (bad > 0) process.exit(1)
console.log(`validate-authorship 反例 ${cases.length} 條皆擋下，原檔通過。`)
