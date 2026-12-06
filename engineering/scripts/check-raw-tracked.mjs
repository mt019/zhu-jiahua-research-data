#!/usr/bin/env node
// data/raw 底下進版控的檔案只准是著錄（index.md、清單 JSON），不准是原件或全文。
//
// 本倉是 GitHub 公開倉。data/raw/books 收站主藏書的整本 PDF 與整本辨讀稿，只准放在本機；
// 擋它們的是 .gitignore，而 .gitignore 擋不住 `git add -f`，也擋不住日後有人在 .gitignore
// 加一行放行規則時寫得太寬。這支檢查看的是索引裡實際有什麼（git ls-files），不看 .gitignore。
//
// 兩道閘：
//   一、data/raw/books 底下進版控的檔案必須在 BOOKS_ALLOW 清單上；清單上的檔也必須在索引裡，
//       所以索引讀不到東西（不在 git 工作樹、路徑寫錯）時會失敗，不會在空清單上通過。
//   二、整個 data/raw 底下，副檔名屬於原件或全文（.pdf、.txt 等）的檔一律不准進版控。
// 另查本機：data/raw/books 的每個子目錄在 index.md 都要有一節（目錄不在本機時這項略過）。
//
// 反向測試在 test-raw-tracked.mjs：以暫存的 GIT_INDEX_FILE 塞假檔，真索引不動。

import { execFileSync } from 'node:child_process'
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs'
import { join } from 'node:path'

const BOOKS = 'data/raw/books'
const BOOKS_ALLOW = [
  'data/raw/books/.gitkeep',
  'data/raw/books/index.md',
  'data/raw/books/reminiscences/index.md',
  'data/raw/books/reminiscences/目錄.md',
]
// heic、heif：站主手機翻拍的檔案照片（data/raw/imh-reading-room，2026-12-07 起）
const CONTENT_EXT = /\.(pdf|epub|mobi|azw3|djvu|txt|gz|zip|rar|7z|jpe?g|png|tiff?|jp2|heic|heif|html?|docx?)$/i

const out = execFileSync('git', ['ls-files', '-z', '--', 'data/raw'], { encoding: 'utf8' })
const tracked = out.split('\0').filter(Boolean)
const problems = []

const trackedBooks = tracked.filter((f) => f.startsWith(BOOKS + '/'))
for (const f of trackedBooks) {
  if (CONTENT_EXT.test(f)) problems.push(`書的原件或全文進了版控：${f}（以 git rm --cached 撤出，公開倉的歷史另行處理）`)
  else if (!BOOKS_ALLOW.includes(f)) problems.push(`${BOOKS} 底下有不在放行清單上的檔進了版控：${f}（著錄檔要進版控，先加進 BOOKS_ALLOW 與 .gitignore 的放行行）`)
}
for (const f of BOOKS_ALLOW) {
  if (!tracked.includes(f)) problems.push(`放行清單上的著錄檔不在索引裡：${f}（索引讀不到或檔案被撤，這支檢查等於什麼都沒看）`)
}
for (const f of tracked) {
  if (!f.startsWith(BOOKS + '/') && CONTENT_EXT.test(f)) problems.push(`原始層的原件或全文進了版控：${f}`)
}

// 本機：每個書目錄在 index.md 有一節
let dirs = 0
if (existsSync(join(BOOKS, 'index.md'))) {
  const idx = readFileSync(join(BOOKS, 'index.md'), 'utf8')
  for (const d of readdirSync(BOOKS)) {
    if (!statSync(join(BOOKS, d)).isDirectory()) continue
    dirs++
    if (!idx.includes('`' + d + '/`')) problems.push(`${BOOKS}/${d}/ 在 index.md 沒有一節（標題寫成 \`${d}/\`）`)
  }
}

console.log(`原始層版控檢查：data/raw 進版控 ${tracked.length} 檔，其中 books ${trackedBooks.length} 檔（放行清單 ${BOOKS_ALLOW.length} 檔）；本機書目錄 ${dirs} 個。`)
if (tracked.length === 0) problems.push('git ls-files data/raw 是空的：不在 git 工作樹裡執行，或路徑錯了。')
if (problems.length) {
  for (const p of problems) console.error('  ' + p)
  process.exit(1)
}
console.log('  通過：沒有原件或全文進版控。')
