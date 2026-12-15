#!/usr/bin/env node
// 由辨讀底稿 ＋ 逐頁人工校訂表，組出年譜的校訂全文。全書只有這一條產線；
// 年表（build-chronology.mjs）與其他讀取端都讀它的輸出，不再自己讀底稿。
//
// 輸入：data/materials/chronology/vision/pg-NN.txt      PDF 25–41（原書 377–393）：macOS Vision 底稿
//                                                        （每頁首行頁眉、末行頁碼），套下面的字形正規化
//       data/materials/chronology/gcv/txt/pg-NN.txt     其餘各頁：Google Cloud Vision 底稿，
//                                                        經 lib/gcv-lines.mjs 剔除書眉、頁碼、版面雜訊並標點歸位，
//                                                        再套 corrections/gcv-common.tsv
//       data/materials/chronology/corrections/pg-NN.tsv 人工校訂表，每行「誤<TAB>正」；
//                                                        校訂表是對各頁自己那一種底稿寫的，不可換底稿
// 輸出：data/derived/chronology/transcriptions/p<原書頁>.md
//
// 校訂表沒有的頁一律不輸出——沒校過的辨讀稿不算原文，不得進 derived。
// 每條校訂在該頁必須剛好命中一次；命中零次或多次即中止，避免安靜地改錯地方。

import { readFileSync, writeFileSync, existsSync, mkdirSync, readdirSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { linesFromGcv } from './lib/gcv-lines.mjs'

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..')
const visionDir = join(root, 'data/materials/chronology/vision')
const corrDir = join(root, 'data/materials/chronology/corrections')
const outDir = join(root, 'data/derived/chronology/transcriptions')
const PAGE_OFFSET = 352
// 校訂表當初是對 Vision 底稿寫的那十七頁；其餘各頁的校訂表對 GCV 底稿寫
const VISION_PDF_PAGES = new Set(Array.from({ length: 17 }, (_, i) => 25 + i))
// PDF 68 是半色調遺像照片頁，只有圖說，沒有書眉與頁碼
const PLATE_PDF_PAGES = new Set([68])
// GCV 頁中，為／爲、教／敎、強／强、真／眞、欸／欵、税／稅 六組字形已逐處對原頁圖核過的 36 頁
// （2026-12-15，glyph-sheet.py 裁核對圖；核過 302 處，原書全部排右式，通用形已逐處在校訂表改回）。
// 其餘 GCV 頁沒有做過這項核對，仍標未定。
const GLYPH_CHECKED_PDF_PAGES = new Set([
  ...Array.from({ length: 10 }, (_, i) => 1 + i), ...Array.from({ length: 5 }, (_, i) => 12 + i),
  ...Array.from({ length: 5 }, (_, i) => 18 + i), ...Array.from({ length: 4 }, (_, i) => 42 + i),
  ...Array.from({ length: 4 }, (_, i) => 48 + i), 54, 55, 57, 58, ...Array.from({ length: 4 }, (_, i) => 60 + i),
])
const gcvCommonHits = new Map()

const fail = (msg) => { console.error(`✗ ${msg}`); process.exit(1) }

if (!existsSync(corrDir)) fail(`找不到校訂表目錄 ${corrDir}`)
mkdirSync(outDir, { recursive: true })

const pages = readdirSync(corrDir).filter((f) => /^pg-\d+\.tsv$/.test(f)).sort()
if (!pages.length) fail('校訂表目錄是空的')

let written = 0
for (const file of pages) {
  const pdfPage = Number(file.match(/pg-(\d+)/)[1])
  const bookPage = pdfPage + PAGE_OFFSET
  const isVision = VISION_PDF_PAGES.has(pdfPage)
  let body
  if (!isVision) {
    body = linesFromGcv(pdfPage, bookPage, gcvCommonHits, { plate: PLATE_PDF_PAGES.has(pdfPage) }).join('\n')
  } else {
  const src = join(visionDir, `pg-${String(pdfPage).padStart(2, '0')}.txt`)
  if (!existsSync(src)) fail(`pg-${pdfPage}：找不到 Vision 底稿 ${src}`)

  let lines = readFileSync(src, 'utf8').split('\n').map((l) => l.trimEnd()).filter((l) => l.trim())

  // 末行是頁碼，且必須認得出本頁的原書頁碼；首行是頁眉。兩者都不進正文。
  const footer = lines.at(-1).replace(/\D/g, '')
  if (!footer.includes(String(bookPage))) fail(`pg-${pdfPage}：末行 ${JSON.stringify(lines.at(-1))} 認不出原書頁 ${bookPage}`)
  lines = lines.slice(1, -1)

  // 三條全篇正規化，每條都在原頁圖上核過：
  //   為→爲  Vision 時而還原、時而輸出「為」（底稿 64 : 198），原書排的一律是「爲」。
  //   偽→僞  同上（底稿 0 : 10），原書排「僞蒙軍」「僞組織」。
  //   叉→又  Vision 的固定誤讀。底稿 11 處全部是「又」（又發、又任、又從、又增派…），
  //           沒有一處是真的「叉」；有真「叉」的頁出現時要改成逐頁校訂。
  //   欸→欵  同上（底稿 27 : 28），全部出現在賠欵、撥欵、借欵、捐欵、條欵的位置。
  body = lines
    .map((l) => l.replace(/^[：:.,，、•·]+/, '')) // 掃描頁邊的髒點會被讀成行首標點
    .join('\n')
    .replaceAll('為', '爲')
    .replaceAll('偽', '僞')
    .replaceAll('叉', '又')
    .replaceAll('欸', '欵')
    //   底稿裡另有四組同樣的一字兩形，同樣以原頁圖為準（括號內是底稿的兩形出現次數）：
    .replaceAll('丢', '丟') //  0 : 3
    .replaceAll('双', '又') // 12 處全部是「又」，沒有一處是真的「双」
    .replaceAll('真', '眞') //  8 : 6
    .replaceAll('靑', '青') //  2 : 18
  }

  // GCV 頁的校訂表已在 linesFromGcv 內套過（標點歸位之後、逐頁至少命中一次）
  const rules = isVision ? readFileSync(join(corrDir, file), 'utf8').split('\n') : []
  rules.forEach((raw, i) => {
    const line = raw.replace(/\r$/, '')
    if (!line.trim() || line.startsWith('#')) return
    // 校訂條目可用 \n 表示換行，才改得掉跨行的錯字與整行的掃描雜訊
    const [wrongRaw, rightRaw = ''] = line.split('\t')
    if (wrongRaw === undefined) fail(`${file}:${i + 1} 格式不對，應為「誤<TAB>正」`)
    const wrong = wrongRaw.replaceAll('\\n', '\n')
    const right = rightRaw.replaceAll('\\n', '\n')
    const hits = body.split(wrong).length - 1
    if (hits !== 1) fail(`${file}:${i + 1}「${wrong}」在本頁命中 ${hits} 次，須剛好 1 次`)
    body = body.replace(wrong, right)
  })

  const out = [
    '---',
    `bookPage: ${bookPage}`,
    `pdfPage: ${pdfPage}`,
    // 上面那幾條正規化都往原書排的那一形收，所以本批的字形政策是原書字形。
    // 體例見 ~/.claude/rules/轉錄體例.md：檢索與需要通用形的呈現在讀取端各自套對照表。
    ...(isVision
      ? ['glyphPolicy: 原書字形', 'transcriptionStatus: 人工逐頁對照原頁圖校訂']
      : ['source: gcv', `glyphPolicy: ${GLYPH_CHECKED_PDF_PAGES.has(pdfPage) ? '原書字形' : '未定'}`, 'transcriptionStatus: 辨讀稿加逐處校訂表']),
    '---',
    '',
    `# 《朱家驊先生年譜簡編》原書第 ${bookPage} 頁`,
    '',
    `<!-- 胡頌平，《中央研究院歷史語言研究所集刊》第三十五本，1964。PDF 第 ${pdfPage} 頁。 -->`,
    ...(PLATE_PDF_PAGES.has(pdfPage) ? ['<!-- 本頁是半色調遺像照片頁，無書眉與頁碼；原書頁碼 420 依 PDF 頁序推得，只錄圖說。 -->'] : []),
    `<!-- ${isVision ? 'Vision OCR 底稿 ＋ 逐頁對照原頁圖人工校訂' : 'Google Cloud Vision 底稿 ＋ 對照原頁圖人工校訂'}。校訂表：data/materials/chronology/corrections/${file} -->`,
    '',
    body,
    '',
  ].join('\n')
  writeFileSync(join(outDir, `p${bookPage}.md`), out)
  written += 1
}

// gcv-common.tsv 每一條在全書至少命中一次，否則它已失效（底稿換過或已被別的表改掉）
const commonFile = join(corrDir, 'gcv-common.tsv')
if (existsSync(commonFile)) {
  for (const row of readFileSync(commonFile, 'utf8').split('\n')) {
    const t = row.trim()
    if (!t || t.startsWith('#')) continue
    const wrong = t.split('\t')[0]
    if (!gcvCommonHits.get(wrong)) fail(`gcv-common.tsv 的「${wrong}」全書 0 命中`)
  }
}

console.log(`年譜校訂全文輸出 ${written} 頁 → data/derived/chronology/transcriptions/`)
