// 原書在敬稱之前空一格（挪抬）：「六十年來中國教育與　蔣主席」「簽呈　總裁報告⋯」「尤其是　中山先生」。
// 站主 2026-12-14：「敬稱前的空格？？語意標註沒有嗎？？」——產物照原書保留那個空格，另以區間標出，
// 與《傅斯年遺札》的 honorificSpace 同一套做法（前端滑過顯示「敬空」說明）。取代 2026-09-29 的
// 「建置時拿掉」。母本（toc_index.json、transcriptions/*.md、heads.tsv）照原書留著。
//
// 欄位約定（docs/data-contract.md「敬空與標註型別」）：
//   純文字欄 K（列表、搜尋、SEO 用，不含敬空）
//   K + 'Original'  照原書、含敬空的字串，僅在確有敬空時才有
//   K + 'Ann'       [{ type, start, end }]，區間是 K+'Original' 的 JavaScript 字串索引
//   讀稿與校訂稿正文：paragraphs 照原書含敬空，另帶 ann: [{ para, type, start, end }]
//   檢索語料（search-corpus）一律用去空格版。
//
// 只認敬稱前的全形空格。全形空格在本書另有用途：目次的空月（民國二十年　月）、年表的「1912　民國元年」、
// 章節編號「二　何謂組織」，都不動。

// 敬稱（後接哪些詞，前面的空格才是敬空）。2026-12-14 以辨讀底稿的版面（空格旗標加字距）清點：
// 原有九個詞之外，新增總統、領袖（含最高領袖、賢明領袖）、鈞座、委座、孫中山先生、孫先生、孫總理、貴國，
// 以及蔣公的「公」（限於公之、公於、公除、公賦、公致、公訓、公年、公立大志、公「）與「兄者」。
// 判準與樣本見 docs/data-contract.md「敬空與標註型別」。
export const HONOR_TERMS = [
  '蔣', '總裁', '主席', '國父', '總理', '委員長', '中山先生', '先總統', '元首',
  '總統', '最高領袖', '賢明領袖', '領袖', '鈞座', '委座', '孫中山先生', '孫先生', '孫總理', '貴國',
  '公(?=之|於|除|賦|致|訓|年|立大志|「)', '兄(?=者)',
].join('|')
export const HONOR_HEAD = new RegExp(`^(?:${HONOR_TERMS})`)
export const HONORIFIC_SPACE = new RegExp(`[\\u3000\\u0020]+(?=${HONOR_TERMS})`, 'g')

export const dropHonorificSpace = (s) => (typeof s === 'string' ? s.replace(HONORIFIC_SPACE, '') : s)

// 標註型別是封閉集合（照《傅斯年遺札》的 ANN_TYPES）：型別 → 必備屬性。新增型別只改這裡與 data-contract.md。
// honorificSpace 的 style：省略為空一格（挪抬）；'line' 為敬稱另起一行頂格（平抬），區間為零寬，插在行首之前。
export const ANN_TYPES = {
  honorificSpace: {},
  separator: {},
  nameAlign: {},
  spaceUnclassified: {},
  dateCode: { day: 'int' },
}
export const SPACE_TYPES = new Set(['honorificSpace', 'separator', 'nameAlign', 'spaceUnclassified'])

// 韻目代日（表同 data/materials/fu-sinian-yizha/README.md「電報日期」）
const DAY_GROUPS = [
  '東董送', '冬腫宋', '江講絳', '支紙寘', '微尾未', '魚語御', '虞麌遇', '齊薺霽', '佳蟹', '灰賄隊', '真軫震', '文吻問',
  '元阮願', '寒旱翰', '刪删潸諫', '先銑霰', '蕭篠嘯', '肴巧效', '豪皓號', '歌哿箇', '麻馬禡', '陽養', '庚漾梗', '青敬迥',
  '蒸徑有', '尤宥寢', '侵沁感', '覃勘儉', '鹽豔艷豏', '咸陷卅', '世引',
]
export const DAY_OF = new Map(DAY_GROUPS.flatMap((g, k) => [...g].map((c) => [c, k + 1])))

// 敬空的區間，索引指向傳入的字串
export const honorSpans = (s) =>
  typeof s === 'string' ? [...s.matchAll(HONORIFIC_SPACE)].map((m) => ({ type: 'honorificSpace', start: m.index, end: m.index + m[0].length })) : []

// 把一個欄位寫進 out：K 為去空格版（列表、搜尋、SEO），有敬空時另寫 KOriginal（照原書）與 KAnn
export function setHonorField(out, key, original) {
  const ann = honorSpans(original)
  out[key] = dropHonorificSpace(original)
  if (ann.length) {
    out[`${key}Original`] = original
    out[`${key}Ann`] = ann
  }
  return out
}

// 漢字之間的空格（全形空格，與漢字夾住的半形空格）。拉丁字之間的詞距不算。
const HAN = '[\\u3400-\\u9fff\\uf900-\\ufaff]'
export const SPACE_BETWEEN_HAN = new RegExp(`\\u3000+|(?<=${HAN}) +(?=${HAN})`, 'g')
const SERIAL_BEFORE = /(?:^|[^㐀-鿿豈-﫿])[一二三四五六七八九十甲乙丙丁戊己]{1,2}$/
const NAME_ALIGN = new RegExp(`(?<![\\u3400-\\u9fff\\uf900-\\ufaff])(?:${HAN})$`)
// 前面是不含句讀的短文字（篇題、小標、節名），其後接正文
const HEADING_BEFORE = /^[^，。；：！？、「」『』]{1,24}$/
const DATE_OR_SIGN_AFTER = /^(?:於|中華民國|民國|\d)/

// 一個空格屬於哪一類。判準照《傅斯年遺札》「漢字間半形空格的分類」，依本書情形調整：
//   honorificSpace  其後是敬稱（HONOR_TERMS）
//   separator       署名與日期、地點之間（其後為於、民國、中華民國），條列序號與正文之間（其前是單獨的一二三、甲乙丙），
//                   篇題、小標與正文之間（其前是不含句讀的短文字）
//   nameAlign       兩字人名中間的排版對齊（前後各一字、兩側都不是漢字）
//   spaceUnclassified 其餘
export function classifySpace(before, after) {
  if (HONOR_HEAD.test(after)) return 'honorificSpace'
  if (DATE_OR_SIGN_AFTER.test(after) || SERIAL_BEFORE.test(before) || HEADING_BEFORE.test(before)) return 'separator'
  if (NAME_ALIGN.test(before) && new RegExp(`^${HAN}(?!${HAN})`).test(after)) return 'nameAlign'
  return 'spaceUnclassified'
}

// 多段文字的空格標註：[{ para, type, start, end }]
export const spaceAnnOfParagraphs = (paragraphs) =>
  paragraphs.flatMap((t, para) =>
    [...t.matchAll(SPACE_BETWEEN_HAN)].map((m) => ({
      para,
      type: classifySpace(t.slice(0, m.index), t.slice(m.index + m[0].length)),
      start: m.index,
      end: m.index + m[0].length,
    })),
  )
export const honorAnnOfParagraphs = spaceAnnOfParagraphs

// 驗收用：檢查一段文字的標註，回傳錯誤字串陣列。
//   每個敬稱前的空格必須有 honorificSpace 標註；空格類標註切出來必須是空白；dateCode 必須是韻目字且 day 對得上；型別必須登記
export function checkAnn(where, text, ann = [], { strict = false } = {}) {
  const errors = []
  if (typeof text !== 'string') return [`${where}：沒有文字`]
  const key = (a) => `${a.start}-${a.end}`
  const marked = new Set()
  const spaceMarked = new Set()
  for (const a of ann) {
    if (!ANN_TYPES[a.type]) { errors.push(`${where}：未登記的標註型別「${a.type}」`); continue }
    if (!Number.isInteger(a.start) || !Number.isInteger(a.end) || a.start < 0 || a.end > text.length || a.end < a.start) {
      errors.push(`${where}：標註 ${a.type} 的區間 ${a.start}–${a.end} 不在文字範圍內`)
      continue
    }
    const cut = text.slice(a.start, a.end)
    if (SPACE_TYPES.has(a.type)) {
      if (a.style === 'line') {
        if (a.type !== 'honorificSpace' || a.end !== a.start) errors.push(`${where}：style 'line' 只用於零寬的 honorificSpace`)
      } else if (!cut || !/^[　 ]+$/.test(cut)) errors.push(`${where}：${a.type} 標註 ${a.start}–${a.end} 切出「${cut}」，不是空格`)
      spaceMarked.add(key(a))
      if (a.type === 'honorificSpace') marked.add(key(a))
    } else if (a.type === 'dateCode') {
      if ([...cut].length !== 1 || DAY_OF.get(cut) !== a.day) errors.push(`${where}：dateCode ${a.start}–${a.end}「${cut}」與 day ${a.day} 不符`)
    }
  }
  // strict（讀稿與校訂稿正文）：漢字之間的每個空格都要有空格類標註，敬稱前的另須是 honorificSpace
  if (strict) {
    for (const m of text.matchAll(SPACE_BETWEEN_HAN)) {
      if (!spaceMarked.has(`${m.index}-${m.index + m[0].length}`)) errors.push(`${where}：漢字間的空格（${m.index}–${m.index + m[0].length}）沒有標註`)
    }
  }
  for (const h of honorSpans(text)) {
    if (!marked.has(key(h))) errors.push(`${where}：敬稱前的空格（${h.start}–${h.end}）沒有 honorificSpace 標註`)
  }
  return errors
}

// 電報末的韻目代日：署名之後「地支（時辰）＋韻目字＋印」（「朱家驊午儉印」）。只標韻目字，時辰與「印」不標。
// 規則窄，只認署名後緊接這一形；別的長相不標（《遺札》同）。
const TELEGRAM_TAIL = /(?:朱家驊|家驊)[^。]{0,4}?[子丑寅卯辰巳午未申酉戌亥]([^。印])印。?$/
export function dateCodeAnnOfParagraphs(paragraphs) {
  const out = []
  paragraphs.forEach((t, para) => {
    const m = TELEGRAM_TAIL.exec(t)
    if (!m || !DAY_OF.has(m[1])) return
    const start = m.index + m[0].lastIndexOf(m[1])
    out.push({ para, type: 'dateCode', start, end: start + 1, day: DAY_OF.get(m[1]) })
  })
  return out
}
