// 報刊文章全文頁：由 data/materials/articles/index.json（著錄）與 <id>.txt（依底本頁圖逐字轉錄）
// 產生 data/processed/articles/<id>.json 與 index.json，前端只讀後者。
//
// 轉錄體例：〔頁 N〕為底本頁界（N 照刊物所印頁碼），空行分段；行首 # 為註解不收。
// 產物的 paragraphs 不含頁界標記，頁界改記成 pageBreaks: [{page, para, offset}]，
// 與言論集讀稿同一套寫法，呈現端再標。對校表（<id>.collation.md）是工程文件，不進產物。
//
// 用法：node engineering/scripts/build-articles.mjs [--check]

import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = join(dirname(fileURLToPath(import.meta.url)), '../..')
const check = process.argv.includes('--check')
const matDir = join(root, 'data/materials/articles')
const outDir = join(root, 'data/processed/articles')
const fail = (m) => { console.error(`✗ ${m}`); process.exit(1) }

const reg = JSON.parse(readFileSync(join(matDir, 'index.json'), 'utf8')).items
const outputs = new Map()
const index = []
const slugs = new Set()
for (const [id, a] of Object.entries(reg)) {
  for (const k of ['slug', 'author', 'byline', 'title', 'periodical', 'issue', 'pages', 'year']) if (!a[k]) fail(`${id} 缺 ${k}`)
  if (slugs.has(a.slug)) fail(`slug 重複：${a.slug}`)
  slugs.add(a.slug)
  const f = join(matDir, `${id}.txt`)
  if (!existsSync(f)) fail(`${id} 無轉錄 ${f}`)
  const lines = readFileSync(f, 'utf8').split('\n').filter((l) => !l.startsWith('#'))
  const paras = lines.join('\n').split(/\n\s*\n/).map((p) => p.replace(/\n/g, '')).filter((p) => p.trim())
  const paragraphs = []
  const pageBreaks = []
  for (const raw of paras) {
    let t = ''
    for (const part of raw.split(/(〔頁 [^〕]+〕)/)) {
      const m = part.match(/^〔頁 ([^〕]+)〕$/)
      if (m) pageBreaks.push({ page: m[1], para: paragraphs.length, offset: t.length })
      else t += part
    }
    paragraphs.push(t)
  }
  if (!pageBreaks.length) fail(`${id} 沒有任何〔頁 N〕頁界`)
  const charCount = paragraphs.join('').replace(/\s/g, '').length
  const doc = { id, ...a, paragraphs, pageBreaks, charCount }
  outputs.set(`${id}.json`, JSON.stringify(doc, null, 2) + '\n')
  index.push({ id, slug: a.slug, author: a.author, title: a.title, periodical: a.periodical, issue: a.issue, pages: a.pages, year: a.year, charCount })
}
outputs.set('index.json', JSON.stringify({ schemaVersion: 1, items: index }, null, 2) + '\n')

if (check) {
  for (const [name, text] of outputs) {
    const f = join(outDir, name)
    if (!existsSync(f) || readFileSync(f, 'utf8') !== text) fail(`data/processed/articles/${name} 與母本重建結果不同；跑 node engineering/scripts/build-articles.mjs`)
  }
  const extra = existsSync(outDir) ? readdirSync(outDir).filter((n) => !outputs.has(n)) : []
  if (extra.length) fail(`data/processed/articles/ 有母本沒有的檔：${extra.join('、')}`)
  console.log(`報刊文章：${index.length} 篇，產物與母本一致`)
} else {
  mkdirSync(outDir, { recursive: true })
  for (const [name, text] of outputs) writeFileSync(join(outDir, name), text)
  console.log(`報刊文章：${index.length} 篇寫進 data/processed/articles`)
}
