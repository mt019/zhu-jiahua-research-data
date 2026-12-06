#!/usr/bin/env node
// 讀稿裡的西文段檢查（言論集 ZJH- 讀稿）。
//
// 辨讀稿的中文段靠字形與上下文糾錯，西文段另有一族錯法：英文段內混進全形標點與彎引號、
// 跨行連字號沒接回、兩個詞黏成一個、數字與字母互認（B1 認成 BL、1 認成 l）、rn／m 互認。
// 這支把五類形狀固定下來，建置（npm run validate）每次都跑。
//
// 規則：
//   cjk-punct   西文段內夾全形標點（「S. S. R。)」「We expect not a是的，」）；西文詞緊貼漢字句號
//               收句（「Wissenschaft。德文中」）不算
//   curly-quote 彎引號或直引號貼著拉丁字母（所有格與撇號一律半形 '）
//   hyphen-gap  跨行連字號後留著空格（「Reflecti- on」）
//   glued-word  拉丁詞不在字典裡，又能切成兩個字典詞（「heavenlypowers」）；或詞內小寫接大寫
//   stray-caps  全大寫的兩字母以上詞夾在中文裡（「言者JEN聽者」是疊字「諄諄」的誤認）
//   confusable  拉丁詞內含數字（維他命 B2 這類單一字母加數字不報）、大寫 I 夾在小寫裡、rn／m 互換後才在字典裡的小寫詞
//   （德文、拉丁文與專名不在英文字典裡，不報；這幾類靠對頁圖逐詞核，核過的登 latin-audited.tsv）
//
// 已回原頁圖核過、原書即如此的詞登在 data/materials/speeches/latin-audited.tsv
// （欄：篇號、詞、原書頁、核對註記）；登記的詞不報。登記表裡不再出現在讀稿的詞也擋，
// 免得表越積越髒。

import { readFileSync, readdirSync, existsSync } from 'node:fs'

const DIR = process.env.ZJH_DRAFT_DIR ?? 'data/processed/reading-drafts'
const AUDIT = 'data/materials/speeches/latin-audited.tsv'
const DICT = '/usr/share/dict/words'

const pending = new Set() // 註記以「待核」起頭的登記：未對上頁圖，先不擋，只在輸出裡計數
const audited = new Map() // `${id}\t${token}` → used?
if (existsSync(AUDIT)) {
  for (const line of readFileSync(AUDIT, 'utf8').split('\n')) {
    if (!line.trim() || line.startsWith('#')) continue
    const [id, token, , note] = line.split('\t')
    audited.set(`${id}\t${token}`, false)
    if (/^待核/.test(note ?? '')) pending.add(`${id}\t${token}`)
  }
}

const words = new Set()
if (existsSync(DICT)) {
  for (const w of readFileSync(DICT, 'utf8').split('\n')) if (w.length > 1 || 'aAI'.includes(w)) words.add(w.toLowerCase())
}
const inDict = (w) => words.has(w.toLowerCase()) || words.has(w.toLowerCase().replace(/(?:'s|s|es|ed|ing|ly)$/, ''))
const splitsIntoWords = (w) => {
  const s = w.toLowerCase()
  for (let i = 4; i <= s.length - 4; i += 1) if (words.has(s.slice(0, i)) && words.has(s.slice(i))) return [s.slice(0, i), s.slice(i)]
  return null
}

// 西文段：拉丁字母起頭、可含空格與西文標點、拉丁字母或數字收尾
const RUN = /[A-Za-z0-9][A-Za-z0-9'’‘"“”\-.,;:!?()\s]*[A-Za-z0-9]/g
const FULL = '。，：；！？'
if (words.size < 1000) { console.error(`字典 ${DICT} 讀不到，glued-word 與 rn／m 兩條規則會靜默失效，停下`); process.exit(2) }
const files = readdirSync(DIR).filter((n) => /^ZJH-.*\.json$/.test(n)).sort()
if (files.length < 100) { console.error(`${DIR} 只有 ${files.length} 篇讀稿，檢查沒看到東西，停下`); process.exit(2) }
const findings = []
const add = (id, para, rule, sample) => findings.push({ id, para, rule, sample })

for (const f of files) {
  const d = JSON.parse(readFileSync(`${DIR}/${f}`, 'utf8'))
  d.paragraphs.forEach((t, p) => {
    const text = typeof t === 'string' ? t : t.text
    const around = (i, j) => text.slice(Math.max(0, i - 6), j + 6)
    // cjk-punct：西文字母＋全形標點＋西文字母或右括號
    for (const m of text.matchAll(new RegExp(`[A-Za-z]\\s?[${FULL}]\\s?(?:[A-Za-z]|[)）])`, 'g')))
      add(d.id, p, 'cjk-punct', around(m.index, m.index + m[0].length))
    for (const m of text.matchAll(new RegExp(`[A-Za-z]{2,}[ ]?[${FULL}]{1,2}[ ]?[A-Za-z]{2,}`, 'g')))
      add(d.id, p, 'cjk-punct', around(m.index, m.index + m[0].length))
    // curly-quote
    for (const m of text.matchAll(/[A-Za-z][’‘"”“]|[’‘"“”][A-Za-z]/g))
      add(d.id, p, 'curly-quote', around(m.index, m.index + m[0].length))
    // hyphen-gap
    for (const m of text.matchAll(/[A-Za-z]- [a-z]/g)) add(d.id, p, 'hyphen-gap', around(m.index, m.index + m[0].length))
    for (const m of text.matchAll(/[\p{Script=Latin}][\p{Script=Latin}']*/gu)) {
      const w = m[0]
      if (w.length < 4) continue
      const key = `${d.id}\t${w}`
      if (audited.has(key)) { audited.set(key, true); continue }
      let rule = null
      if (/[a-z][A-Z]/.test(w) && !/^(?:Mc|Mac)/.test(w)) rule = 'glued-word'
      else if (/^[a-z]/.test(w) && !inDict(w)) {
        if (splitsIntoWords(w)) rule = 'glued-word'
        else {
          // rn／m 互認：互換之後才是字典詞
          const alt = [w.replace(/rn/g, 'm'), w.replace(/m/g, 'rn')]
          if (alt.some((a) => a !== w && inDict(a))) rule = 'confusable'
        }
      }
      if (rule) add(d.id, p, rule, `${w}｜${around(m.index, m.index + w.length)}`)
    }
    // stray-caps：全大寫的 2 個字母以上、前後不是拉丁字母或句點（縮寫「U.N.」「S.S.R.」不算）
    for (const m of text.matchAll(/(?<![A-Za-z.])[A-Z]{2,}(?![A-Za-z.])/g)) {
      const key = `${d.id}\t${m[0]}`
      if (audited.has(key)) { audited.set(key, true); continue }
      add(d.id, p, 'stray-caps', `${m[0]}｜${around(m.index, m.index + m[0].length)}`)
    }
    for (const m of text.matchAll(/(?<![A-Za-z])[A-Za-z]{2,}[0-9]+[A-Za-z]*|[0-9]+[A-Za-z]{2,}|[a-z]I[a-z]|[A-Z]l[A-Z]|(?<![A-Za-z])B[Ll](?![A-Za-z])/g)) {
      const key = `${d.id}\t${m[0]}`
      if (audited.has(key)) { audited.set(key, true); continue }
      add(d.id, p, 'confusable', `${m[0]}｜${around(m.index, m.index + m[0].length)}`)
    }
  })
}
const stale = [...audited].filter(([, used]) => !used).map(([k]) => k.replace('\t', ' '))

const byRule = {}
for (const x of findings) byRule[x.rule] = (byRule[x.rule] ?? 0) + 1
if (process.argv.includes('--list')) for (const x of findings) console.log(`${x.id} ¶${x.para} ${x.rule} ${x.sample}`)
console.log(`西文段檢查：${findings.length} 處`, JSON.stringify(byRule), pending.size ? `（登記表另有 ${pending.size} 個待核詞：${[...pending].join('、').replace(/\t/g, ' ')}）` : '', stale.length ? `登記表有 ${stale.length} 個詞已不在讀稿：${stale.join('、')}` : '')
if (findings.length || stale.length) process.exit(1)
