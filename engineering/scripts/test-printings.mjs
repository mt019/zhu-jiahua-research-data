#!/usr/bin/env node
// validate-printings.mjs 的反例測試：每個壞檔都要被擋下，原檔要通過。
import { readFileSync, writeFileSync, mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { spawnSync } from 'node:child_process'

const SRC = 'data/materials/speeches/printings.tsv'
const text = readFileSync(SRC, 'utf8')
const dir = mkdtempSync(join(tmpdir(), 'printings-'))
const run = (name, body) => {
  const f = join(dir, name)
  writeFileSync(f, body)
  return spawnSync('node', ['engineering/scripts/validate-printings.mjs', f], { encoding: 'utf8' })
}
const lines = text.split('\n')
const firstData = lines.findIndex((l, i) => l && !l.startsWith('#') && i > 0 && !l.startsWith('pieceId\t'))
const edit = (idx, fn) => lines.map((l, i) => (i === idx ? fn(l.split('\t')).join('\t') : l)).join('\n')

const cases = [
  ['pieceId 不在目次', edit(firstData, (c) => { c[0] = 'ZJH-999'; return c })],
  ['bksyId 重複', lines.map((l, i) => (i === firstData + 1 ? l.split('\t').map((c, k) => (k === 1 ? lines[firstData].split('\t')[1] : c)).join('\t') : l)).join('\n')],
  ['relation 不合法', edit(firstData, (c) => { c[8] = '翻印'; return c })],
  ['rawPdf 指到不存在的檔', edit(firstData, (c) => { c[11] = 'data/raw/articles/不存在.pdf'; return c })],
  ['relation 判定而 basis 無理由', edit(firstData, (c) => { c[8] = '原刊'; c[10] = '篇名全同'; return c })],
]
let bad = 0
const ok = run('ok.tsv', text)
if (ok.status !== 0) { console.error('原檔應通過而未通過：', ok.stderr); bad++ }
for (const [name, body] of cases) {
  const r = run(`${name}.tsv`, body)
  if (r.status === 0) { console.error(`未擋下：${name}`); bad++ } else console.log(`擋下：${name}`)
}
if (bad > 0) process.exit(1)
console.log(`validate-printings 反例 ${cases.length} 條皆擋下，原檔通過。`)
