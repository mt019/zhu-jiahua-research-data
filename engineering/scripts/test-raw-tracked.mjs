#!/usr/bin/env node
// check-raw-tracked.mjs 的反向測試。複製 .git/index 到暫存檔，以 GIT_INDEX_FILE 指過去再塞假檔，
// 真索引（與別的 session 已暫存的改動）不動。假檔用 --info-only 只登記索引，不寫物件。

import { execFileSync, spawnSync } from 'node:child_process'
import { copyFileSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const gitDir = execFileSync('git', ['rev-parse', '--git-dir'], { encoding: 'utf8' }).trim()
const EMPTY_BLOB = 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391'
const tmp = mkdtempSync(join(tmpdir(), 'raw-tracked-'))
let failed = 0

function run(name, setup, expectFail, expectText) {
  const index = join(tmp, name + '.index')
  copyFileSync(join(gitDir, 'index'), index)
  const env = { ...process.env, GIT_INDEX_FILE: index }
  for (const args of setup) execFileSync('git', args, { env })
  const r = spawnSync('node', ['engineering/scripts/check-raw-tracked.mjs'], { env, encoding: 'utf8' })
  const ok = (r.status !== 0) === expectFail && (!expectText || (r.stdout + r.stderr).includes(expectText))
  console.log(`  ${ok ? '通過' : '失敗'}：${name}（退出碼 ${r.status}）`)
  if (!ok) { failed++; console.log(r.stdout + r.stderr) }
}

const add = (p) => ['update-index', '--add', '--info-only', '--cacheinfo', `100644,${EMPTY_BLOB},${p}`]
console.log('check-raw-tracked 反向測試')
run('現況通過', [], false)
run('書的 PDF 進版控', [add('data/raw/books/jiniance/假書.pdf')], true, '書的原件或全文進了版控')
run('書的辨讀全文進版控', [add('data/raw/books/jiniance/假書.ocr.txt')], true, '書的原件或全文進了版控')
run('書目錄下的非放行檔', [add('data/raw/books/jiniance/notes.md')], true, '不在放行清單上')
run('網頁層的全文進版控', [add('data/raw/web/假頁.txt')], true, '原始層的原件或全文進了版控')
run('閱覽室翻拍照片進版控', [add('data/raw/imh-reading-room/20261202-photos/IMG_0000.HEIC')], true, '原始層的原件或全文進了版控')
run('放行的著錄檔被撤出', [['update-index', '--force-remove', 'data/raw/books/index.md']], true, '放行清單上的著錄檔不在索引裡')
rmSync(tmp, { recursive: true, force: true })
if (failed) { console.error(`${failed} 項未如預期`); process.exit(1) }
console.log('  七項皆如預期。')
