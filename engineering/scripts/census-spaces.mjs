#!/usr/bin/env node
// 辨讀底稿裡漢字之間的空位清點（2026-12-14，站主「語意標註做好做滿」）。
//
// 底層是 Google Cloud Vision 的符號串：原書敬稱前空的那一格不是字元，只在兩種痕跡裡——
//   (a) 符號帶 detectedBreak: SPACE（辨讀稿 txt 裡的「漢字 空格 漢字」，全書 929 處，都是半形空格）
//   (b) 同一欄相鄰兩字的中心距落在欄字距的 1.5 倍以上（掉字的空位也長這樣，單看字距分不開）
// 本支把 (a) 的 929 處逐處分類（classifySpace，型別與判準見 docs/data-contract.md「敬空與標註型別」），
// 平抬以「換欄、前一欄止於欄底兩個字距之上、後一欄頂格起排敬稱」計，只作有無的清點，不是標註。
// 另量 (b) 之中後接敬稱而沒有旗標者，以及平抬（敬稱另起一欄頂格）。只報數，不改檔。
//
//   node engineering/scripts/census-spaces.mjs            印計數並寫 data/derived/space-census.json
import { readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { HONOR_HEAD, classifySpace } from './lib/honorific-space.mjs'

const DIR = 'data/materials/speeches/gcv/txt/json'
const HAN = /[㐀-鿿豈-﫿]/
const dupes = new Map(JSON.parse(readFileSync('data/materials/speeches/gcv-duplicate-pages.json', 'utf8')).items.map((d) => [d.pdfPage, d.canonical]))
const seen = new Set()
const counts = { flagged: 0, byType: {}, flaggedNoGap: 0, geometryOnlyHonor: 0, lineStartHonor: 0 }
const samples = {}
const bump = (type, ctx) => {
  counts.byType[type] = (counts.byType[type] ?? 0) + 1
  ;(samples[type] ??= []).length < 6 && samples[type].push(ctx)
}
const median = (a) => [...a].sort((x, y) => x - y)[Math.floor(a.length / 2)]
const lineStartSamples = []

for (const f of readdirSync(DIR).sort()) {
  const n = Number(f.match(/(\d+)\.json$/)?.[1])
  if (!Number.isInteger(n)) continue
  if (dupes.has(n) && dupes.get(n) !== f && !f.includes(String(dupes.get(n)))) { /* 重頁以 canonical 為準，這裡只防重複計 */ }
  if (seen.has(n)) continue
  seen.add(n)
  const doc = JSON.parse(readFileSync(`${DIR}/${f}`, 'utf8'))
  for (const page of doc.fullTextAnnotation?.pages ?? []) {
    for (const block of page.blocks ?? []) {
      for (const par of block.paragraphs ?? []) {
        const syms = par.words.flatMap((w) => w.symbols)
        if (syms.length < 3) continue
        const box = syms.map((s) => {
          const v = s.boundingBox?.vertices ?? []
          const xs = v.map((q) => q.x ?? 0)
          const ys = v.map((q) => q.y ?? 0)
          return { cx: (Math.min(...xs) + Math.max(...xs)) / 2, cy: (Math.min(...ys) + Math.max(...ys)) / 2 }
        })
        const steps = []
        for (let i = 0; i + 1 < syms.length; i += 1) {
          const dy = box[i + 1].cy - box[i].cy
          if (Math.abs(box[i + 1].cx - box[i].cx) < 30 && dy > 0) steps.push(dy)
        }
        const pitch = steps.length >= 3 ? median(steps) : 0
        const text = syms.map((s) => s.text).join('')
        const bottom = Math.max(...box.map((b) => b.cy))
        for (let i = 0; i + 1 < syms.length; i += 1) {
          const sameCol = pitch > 0 && Math.abs(box[i + 1].cx - box[i].cx) < pitch * 0.5 && box[i + 1].cy > box[i].cy
          const d = sameCol ? (box[i + 1].cy - box[i].cy) / pitch : null
          const flag = syms[i].property?.detectedBreak?.type === 'SPACE'
          const bothHan = HAN.test(syms[i].text.slice(-1)) && HAN.test(syms[i + 1].text[0])
          const punctHan = /[」』）)，。、；：！？]/.test(syms[i].text.slice(-1)) && HAN.test(syms[i + 1].text[0])
          const after = text.slice(i + 1)
          const ctx = `${text.slice(Math.max(0, i - 5), i + 1)}｜${after.slice(0, 5)}（PDF ${n}）`
          if (flag && bothHan) {
            counts.flagged += 1
            if (d === null || d < 1.5) { counts.flaggedNoGap += 1; bump('noGap', ctx); continue }
            // 書眉與部名（「叁｜敎育言論」「拾參、書｜序」）是頁面的邊欄，不進正文，不屬於標註型別
            const before = text.slice(0, i + 1)
            bump(/[壹貳叁肆伍陸柒捌玖拾參]{1,2}(?:、.{0,2})?$/.test(before) ? 'pageChrome' : classifySpace(before, after), ctx)
          } else if (flag && punctHan && d !== null && d >= 1.5 && HONOR_HEAD.test(after.slice(0, 6))) {
            bump('honorificAfterPunct', ctx)
          } else if (!flag && d !== null && d >= 1.5 && d < 3.2 && (bothHan || punctHan) && HONOR_HEAD.test(after.slice(0, 6))) {
            counts.geometryOnlyHonor += 1
          }
          // 平抬：欄換了、前一欄沒到欄底（短欄）、後一欄頂格起排敬稱
          if (!sameCol && box[i + 1].cx < box[i].cx && HONOR_HEAD.test(after.slice(0, 6)) && pitch > 0 && box[i].cy < bottom - 2 * pitch) {
            counts.lineStartHonor += 1
            if (lineStartSamples.length < 8) lineStartSamples.push(ctx)
          }
        }
      }
    }
  }
}
const out = { generatedAt: '2026-12-14', pages: seen.size, ...counts, samples, lineStartSamples }
writeFileSync('data/derived/space-census.json', `${JSON.stringify(out, null, 2)}\n`)
console.log(JSON.stringify({ pages: out.pages, flagged: out.flagged, byType: out.byType, geometryOnlyHonor: out.geometryOnlyHonor, lineStartHonor: out.lineStartHonor }, null, 1))
