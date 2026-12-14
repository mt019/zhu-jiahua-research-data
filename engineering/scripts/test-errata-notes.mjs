#!/usr/bin/env node
// resolveErrataNotes 的反例：anchor 找不到、重複、落在別頁、mark 不在 anchor 內，都要擲錯；
// 正例要換算出正確的段與字元範圍。
import assert from 'node:assert/strict'
import { resolveErrataNotes } from './lib/errata-notes.mjs'

const text = new Map([[1939, {
  paragraphs: ['甲乙丙丁。', '戊己庚辛壬。'],
  pageBreaks: [{ bookPage: 379, para: 0, offset: 0 }, { bookPage: 380, para: 1, offset: 0 }],
}]])
const mk = (anchor, mark, bookPage = 380) => ({
  official: { items: [{ bookPage, wrong: mark, right: '正', anchor, mark }] },
  foundHere: { items: [] },
})

const ok = resolveErrataNotes(text, mk('己庚辛', '庚')).get(1939)
assert.equal(ok.length, 1)
assert.deepEqual([ok[0].para, ok[0].start, ok[0].end, ok[0].kind], [1, 2, 3, 'editor'])
assert.equal(ok[0].note, '原書勘誤表：「庚」當作「正」。')

assert.throws(() => resolveErrataNotes(text, mk('己庚辛X', '庚')), /出現 0 次/)
assert.throws(() => resolveErrataNotes(new Map([[1939, { ...text.get(1939), paragraphs: ['己庚辛', '己庚辛'] }]]), mk('己庚辛', '庚')), /出現 2 次/)
assert.throws(() => resolveErrataNotes(text, mk('己庚辛', '庚', 379)), /與勘誤記的頁碼不符/)
assert.throws(() => resolveErrataNotes(text, mk('己庚辛', '甲')), /mark/)
console.log('errata-notes 測試通過（1 正例、4 反例）')
