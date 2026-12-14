// 年譜勘誤（data/materials/chronology/errata.json）掛到年表正文的編註。
// 每條帶 anchor 的勘誤，anchor 須在全部年目的正文段落合起來剛好出現一次，
// 且落在該條記的原書頁；mark 須在 anchor 內剛好出現一次。換算成
// { n, para, start, end, note, kind: 'editor', bookPage } 後掛到所在年目的 text.notes，
// 前端沿用言論集編者註的同一套標記。拿掉或改壞 anchor 即擲錯。

const noteText = (list, item) =>
  list === 'official' ? `原書勘誤表：「${item.wrong}」當作「${item.right}」。` : item.text

const count = (s, sub) => (sub ? s.split(sub).length - 1 : 0)

// textByCe：Map<ce, { paragraphs, pageBreaks: [{ bookPage, para, offset }] }>
export function resolveErrataNotes(textByCe, errata) {
  const byYear = new Map()
  for (const list of ['official', 'foundHere']) {
    for (const item of errata[list].items) {
      if (!item.anchor) continue
      const label = `errata.json ${list} 原書 ${item.bookPage} 頁「${item.anchor}」`
      if (count(item.anchor, item.mark) !== 1) throw new Error(`${label}：mark「${item.mark}」在 anchor 內須剛好出現一次`)
      const hits = []
      for (const [ce, t] of textByCe) {
        t.paragraphs.forEach((para, p) => {
          let k = para.indexOf(item.anchor)
          while (k >= 0) { hits.push({ ce, para: p, start: k, pageBreaks: t.pageBreaks }); k = para.indexOf(item.anchor, k + 1) }
        })
      }
      if (hits.length !== 1) throw new Error(`${label}：在年表正文出現 ${hits.length} 次，須剛好一次`)
      const h = hits[0]
      const start = h.start + item.anchor.indexOf(item.mark)
      // 該處所在的原書頁：最後一個位置不晚於它的頁碼記號
      const page = [...h.pageBreaks].reverse().find((b) => b.para < h.para || (b.para === h.para && b.offset <= start))?.bookPage
      if (page !== item.bookPage) throw new Error(`${label}：實落在原書 ${page} 頁，與勘誤記的頁碼不符`)
      if (!byYear.has(h.ce)) byYear.set(h.ce, [])
      byYear.get(h.ce).push({ para: h.para, start, end: start + item.mark.length, note: noteText(list, item), kind: 'editor', bookPage: item.bookPage })
    }
  }
  for (const [ce, list] of byYear) {
    list.sort((a, b) => a.para - b.para || a.start - b.start)
    byYear.set(ce, list.map((x, i) => ({ n: i + 1, ...x })))
  }
  return byYear
}
