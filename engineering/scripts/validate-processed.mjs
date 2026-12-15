import { readFile, readdir } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { checkDrafts } from '@phenomcanvas/prose-rules/ocr';
import { buildEditorialNotes } from '@phenomcanvas/prose-rules/editorial-notes';
import { dropHonorificSpace } from './lib/honorific-space.mjs';

const target = new URL('../../data/processed/zhu-jiahua-app.json', import.meta.url);
const data = JSON.parse(await readFile(target, 'utf8'));
const required = [
  'schemaVersion',
  'generatedAt',
  'source',
  'project',
  'materialCoverage',
  'researchQuestions',
  'tableOfContents',
  'verifiedTexts',
  'rights',
];

for (const key of required) {
  if (!(key in data)) throw new Error(`缺少必要欄位：${key}`);
}

// 著作權標示：五句各印在讀者這一端的一個位置，任一句空著，那個位置就印成空白而建置照樣綠。
for (const key of ['author', 'edition', 'transcription', 'frontMatter', 'verifiedFooter']) {
  if (typeof data.rights[key] !== 'string' || !data.rights[key].trim()) throw new Error(`rights.${key} 是空的——看 data/materials/rights.json`);
}
if ('note' in data.rights) throw new Error('rights.note 是寫給維護的人的，不進公開快照');

// 日期標示（站主 2026-09-29「年月日系統標示混亂」）：凡是帶 dateIso 的物件都要帶 dateLabel，
// 且 dateLabel 須等於 lib/date-label.mjs 由 dateIso 算出的值；dateLabel 只准「1942 年 7 月 28 日」「1944 年 2 月」
// 「1947 年」與兩句未署。舊欄名 date 不准與 dateIso 並存——它裝的是目次原文，已改叫 dateOriginal。
// 四份產物各自要看到物件，看到 0 個就是欄位改名或結構變了，而不是全部合格。
{
  const { DATE_LABEL_SHAPE, UNDATED_BOOK, UNDATED_PRINT, UNDATED_EVENT, dateLabelMatches } = await import('./lib/date-label.mjs');
  const labelOk = (label) => DATE_LABEL_SHAPE.test(label) || label === UNDATED_BOOK || label === UNDATED_PRINT || label === UNDATED_EVENT;
  // 判準自己先驗：好的過、ISO 與民國紀年都不過，精度不合的不過
  if (!dateLabelMatches('1942 年 7 月 28 日', '1942-07-28') || !dateLabelMatches('1944 年 2 月', '1944-02')
    || labelOk('1942-07-28') || labelOk('民國三十一年七月二十八日') || dateLabelMatches('1942 年', '1942-07-28')) {
    throw new Error('日期標示的判準自測沒過——看 lib/date-label.mjs');
  }
  // 敬空（敬稱前空一格）：產物照原書保留，另以 standoff 標出（docs/data-contract.md「敬空與標註型別」）。
  // 判準：有空格必有標註，有標註的位置必是空格；型別是封閉集合；列表、搜尋、SEO 用的純文字欄與
  // 檢索語料一律不含敬空。判準自己先拿記憶體裡的反例驗過，才去看真產物。
  {
    const { checkAnn, honorSpans, dropHonorificSpace: plain, ANN_TYPES, dateCodeAnnOfParagraphs } = await import('./lib/honorific-space.mjs');
    const { readdirSync } = await import('node:fs');
    const expect = (name, got, want) => {
      if (got !== want) throw new Error(`敬空判準自測沒過：${name}，錯誤數 ${got}，應為 ${want}`);
    };
    expect('有空格沒標註', checkAnn('t', '與　蔣主席', []).length, 1);
    expect('標註落在非空格上', checkAnn('t', '與　蔣主席', [{ type: 'honorificSpace', start: 0, end: 1 }, { type: 'honorificSpace', start: 1, end: 2 }]).length, 1);
    expect('標註與空格都對', checkAnn('t', '與　蔣主席', [{ type: 'honorificSpace', start: 1, end: 2 }]).length, 0);
    expect('未登記的型別', checkAnn('t', '與　蔣主席', [{ type: 'honorificSpace', start: 1, end: 2 }, { type: 'bogus', start: 0, end: 1 }]).length, 1);
    expect('區間超出文字', checkAnn('t', '與　蔣主席', [{ type: 'honorificSpace', start: 1, end: 2 }, { type: 'separator', start: 9, end: 10 }]).length, 1);
    expect('韻目與日數不符', checkAnn('t', '朱家驊午儉印。', [{ type: 'dateCode', start: 4, end: 5, day: 19 }]).length, 1);
    expect('韻目與日數相符', checkAnn('t', '朱家驊午儉印。', [{ type: 'dateCode', start: 4, end: 5, day: 28 }]).length, 0);
    expect('strict：非敬稱的空格也要標', checkAnn('t', '王聿均　中華民國', [], { strict: true }).length, 1);
    expect('strict：標了就過', checkAnn('t', '王聿均　中華民國', [{ type: 'separator', start: 3, end: 4 }], { strict: true }).length, 0);
    expect('韻目抽取', dateCodeAnnOfParagraphs(['朱家驊午儉印。']).length, 1);
    if (Object.keys(ANN_TYPES).length !== 5) throw new Error('ANN_TYPES 應為封閉的五個型別，與 docs/data-contract.md 對照');

    const errors = [];
    const tally = { honorificSpace: 0, titles: 0, dateCode: 0, verified: 0, drafts: 0 };
    const checkParagraphs = (where, paragraphs, ann = []) => {
      const byPara = new Map();
      for (const a of ann) {
        if (!Number.isInteger(a.para) || a.para < 0 || a.para >= paragraphs.length) { errors.push(`${where}：標註 para ${a.para} 不在段落範圍內`); continue }
        byPara.set(a.para, [...(byPara.get(a.para) ?? []), a]);
        if (a.type === 'honorificSpace') tally.honorificSpace += 1;
        if (a.type === 'dateCode') tally.dateCode += 1;
      }
      paragraphs.forEach((t, k) => errors.push(...checkAnn(`${where} 段 ${k}`, t, byPara.get(k) ?? [], { strict: true })));
    };
    // 純文字欄不含敬空；X + 'Original' 與 X + 'Ann' 成對，Original 去空格必須等於 X
    const PAIRED = new Set(['title', 'occasion']);
    const walk = (node, where) => {
      if (Array.isArray(node)) return node.forEach((v, i) => walk(v, `${where}[${i}]`));
      if (!node || typeof node !== 'object') return;
      for (const [key, value] of Object.entries(node)) {
        if (typeof value === 'string') {
          if (key.endsWith('Original') && PAIRED.has(key.slice(0, -8))) {
            const base = key.slice(0, -8);
            tally.titles += 1;
            errors.push(...checkAnn(`${where}.${key}`, value, node[`${base}Ann`]));
            if (plain(value) !== node[base]) errors.push(`${where}.${base} 與 ${key} 去敬空後不一致`);
            if (!honorSpans(value).length) errors.push(`${where}.${key} 沒有敬空卻帶了 Original`);
          } else if (honorSpans(value).length) errors.push(`${where}.${key}：純文字欄裡有敬稱前的空格「${value.slice(0, 20)}」`);
        } else walk(value, `${where}.${key}`);
      }
    };
    for (const rel of ['zhu-jiahua-app.json', 'chronology.json', 'related-documents.json']) {
      const root = JSON.parse(await readFile(new URL(`../../data/processed/${rel}`, import.meta.url), 'utf8'));
      const { verifiedTexts, ...rest } = root;
      walk(rest, rel);
      for (const v of verifiedTexts ?? []) {
        tally.verified += 1;
        checkParagraphs(`verifiedTexts ${v.id}`, v.paragraphs, v.ann);
        const { paragraphs, ann, ...others } = v;
        walk(others, `verifiedTexts ${v.id}`);
      }
    }
    const corpus = await readFile(new URL('../../data/processed/search-corpus.json', import.meta.url), 'utf8');
    if (honorSpans(corpus).length) errors.push(`search-corpus 的篇名或正文還有敬稱前的空格（${honorSpans(corpus).length} 處）`);
    let files = 0;
    for (const d of ['reading-drafts', 'external-drafts']) {
      for (const f of readdirSync(new URL(`../../data/processed/${d}`, import.meta.url)).filter((x) => x.endsWith('.json'))) {
        const doc = JSON.parse(await readFile(new URL(`../../data/processed/${d}/${f}`, import.meta.url), 'utf8'));
        if (!Array.isArray(doc.paragraphs)) continue;
        files += 1;
        tally.drafts += 1;
        const { paragraphs, ann, ...others } = doc;
        if (d === 'reading-drafts') {
          checkParagraphs(`${d}/${f}`, paragraphs, ann);
          walk(others, `${d}/${f}`);
        } else if (paragraphs.some((t) => honorSpans(t).length)) errors.push(`${d}/${f}：書外文獻的正文有敬稱前的空格，產線沒有標註它`);
      }
    }
    if (files < 200) throw new Error(`敬空檢查只看到 ${files} 個讀稿檔，讀稿目錄可能改名了`);
    // 看到的東西不能是 0：欄位改名或結構變了，檢查就等於沒跑
    if (tally.honorificSpace < 200 || tally.titles < 3 || tally.verified < 7 || tally.dateCode < 1) {
      throw new Error(`敬空檢查看到的東西太少（${JSON.stringify(tally)}），標註欄位可能改名了`);
    }
    if (errors.length) throw new Error(`敬空標註有 ${errors.length} 處不符：${errors.slice(0, 6).join('；')}`);
    console.log(`敬空標註 ok：讀稿 ${tally.honorificSpace} 處、篇名與場合 ${tally.titles} 處、韻目代日 ${tally.dateCode} 處，校訂稿 ${tally.verified} 篇`);
  }
  const files = ['zhu-jiahua-app.json', 'chronology.json', 'related-documents.json', 'search-corpus.json'];
  for (const name of files) {
    const root = JSON.parse(await readFile(new URL(`../../data/processed/${name}`, import.meta.url), 'utf8'));
    const bad = [];
    let seen = 0;
    const walk = (node, path) => {
      if (Array.isArray(node)) return node.forEach((v, i) => walk(v, `${path}[${i}]`));
      if (!node || typeof node !== 'object') return;
      const where = `${path}${node.id ? `(${node.id})` : ''}`;
      if ('dateIso' in node) {
        seen += 1;
        if (!('dateLabel' in node)) bad.push(`${where} 有 dateIso 沒有 dateLabel`);
        else if (!dateLabelMatches(node.dateLabel, node.dateIso, UNDATED_BOOK) && !dateLabelMatches(node.dateLabel, node.dateIso, UNDATED_PRINT) && !dateLabelMatches(node.dateLabel, node.dateIso, UNDATED_EVENT)) {
          bad.push(`${where} 的 dateLabel「${node.dateLabel}」與 dateIso ${node.dateIso} 對不上`);
        }
        if ('date' in node) bad.push(`${where} 還帶舊欄 date，原文紀年改叫 dateOriginal`);
      }
      if ('dateLabel' in node && !labelOk(node.dateLabel)) bad.push(`${where} 的 dateLabel「${node.dateLabel}」不是規定的形狀`);
      for (const [k, v] of Object.entries(node)) walk(v, `${path}.${k}`);
    };
    walk(root, name);
    if (!seen) throw new Error(`${name} 裡一個帶 dateIso 的物件都沒看到——欄位改名了，日期檢查等於沒跑`);
    if (bad.length) throw new Error(`日期標示不合（${bad.length} 處）：${bad.slice(0, 6).join('；')}`);
  }
}

// 研究流程紀錄留在資料倉（engineering/LOG.md 與 data/derived），不進公開快照。
// 這條是使用者的全局規則：canvas 公開面連未渲染的 JSON 欄位都不放工程作業語言。
const internalOnly = ['methodPlan', 'riskRegister', 'immediateNextWork', 'contentProgress', 'materialSegments'];
for (const key of internalOnly) {
  if (key in data) throw new Error(`公開快照不得含工程作業欄位：${key}`);
}

// 篇目索引：數量、頁碼單調、全文連結指得到實際存在的校訂全文
const toc = data.tableOfContents;
if (toc.items.length !== toc.itemCount) throw new Error('tableOfContents.itemCount 與實際筆數不符');
// 公開錨點：原書起頁，同頁第二篇起加序號；唯一、與起頁相符（build-app-toc.mjs 產生，上線後不改）
{
  const seen = new Map();
  const used = new Set();
  for (const item of toc.items) {
    const n = (seen.get(item.bookStartPage) ?? 0) + 1;
    seen.set(item.bookStartPage, n);
    const want = n === 1 ? `p${item.bookStartPage}` : `p${item.bookStartPage}-${n}`;
    if (item.anchor !== want) throw new Error(`${item.id} 的 anchor「${item.anchor}」應為「${want}」——重跑 build-app-toc.mjs`);
    if (used.has(item.anchor)) throw new Error(`篇目錨點重複：${item.anchor}`);
    used.add(item.anchor);
  }
}
const readable = toc.items.filter((item) => item.textPath);
if (readable.length !== toc.readableCount) throw new Error('tableOfContents.readableCount 與帶 textPath 的筆數不符');
if (readable.length !== data.verifiedTexts.length) {
  throw new Error(`帶 textPath 的篇目 ${readable.length} 筆，校訂全文 ${data.verifiedTexts.length} 篇，兩者應一致`);
}
for (let i = 1; i < toc.items.length; i += 1) {
  if (toc.items[i].bookStartPage < toc.items[i - 1].bookStartPage) {
    throw new Error(`篇目起頁未依原書遞增：${toc.items[i].id}`);
  }
}

// 篇目索引的單一事實來源是 data/derived/toc_index.json，公開快照只是它的投影。
// 先前兩邊各存一份，起頁更正之後快照沒有跟著動，前端讀到的還是舊頁碼。
const tocIndex = JSON.parse(
  await readFile(new URL('../../data/derived/toc_index.json', import.meta.url), 'utf8'),
);
if (tocIndex.items.length !== toc.items.length) {
  throw new Error(`快照篇目 ${toc.items.length} 筆，toc_index.json ${tocIndex.items.length} 筆`);
}
for (let i = 0; i < tocIndex.items.length; i += 1) {
  const src = tocIndex.items[i];
  const out = toc.items[i];
  for (const [key, value] of [
    ['id', src.id],
    ['title', dropHonorificSpace(src.title)],
    ['part', src.part],
    ['bookStartPage', src.bookStartPage],
  ]) {
    if (out[key] !== value) {
      throw new Error(`${src.id} 的 ${key} 與 toc_index.json 不符：快照 ${out[key]}，索引 ${value}。跑 build-app-toc.mjs 重建`);
    }
  }
}

// 校訂稿要宣告字形政策；沒有這一欄的視為未定，不得當成已經處理過（~/.claude/rules/轉錄體例.md）。
const GLYPH_KEYS = ['glyph_policy', 'glyphPolicy'];
const GLYPH_VALUES = ['原書字形', '通用字形', '未定'];
for (const dir of ['../../data/derived/transcriptions', '../../data/derived/chronology/transcriptions']) {
  const base = new URL(`${dir}/`, import.meta.url);
  let files;
  try {
    files = (await readdir(base)).filter((f) => f.endsWith('.md'));
  } catch {
    continue;
  }
  for (const file of files) {
    const text = await readFile(new URL(file, base), 'utf8');
    const line = text.split('\n').find((l) => GLYPH_KEYS.some((k) => l.startsWith(`${k}:`)));
    if (!line) throw new Error(`${dir}/${file} 沒有宣告字形政策`);
    const value = line.split(':').slice(1).join(':').trim();
    if (!GLYPH_VALUES.includes(value)) {
      throw new Error(`${dir}/${file} 的字形政策「${value}」不在 ${GLYPH_VALUES.join('、')} 之內`);
    }
  }
}

// 未校讀稿：全書辨讀底稿切成的 198 篇，2026-08-19 站主決定上站。它與校訂稿的差別要寫在
// 每一篇自己身上，讀者看得到；沒有標示的讀稿等於把未校文字當成正文，這道檢查擋的是那件事。
const DRAFT_DIR = new URL('../../data/processed/reading-drafts/', import.meta.url);
let draftFiles = [];
try {
  draftFiles = (await readdir(DRAFT_DIR)).filter((f) => f.endsWith('.json') && f !== 'index.json');
} catch {
  draftFiles = [];
}
// 書外文獻的讀稿（ZJR-）家在 data/processed/external-drafts/，由 validate-related.mjs 管；
// 放進本目錄會被下面的 198 對帳當成言論集的篇，先擋在門口。
for (const f of draftFiles) {
  if (!/^ZJH-/.test(f)) {
    throw new Error(`reading-drafts/${f} 放錯目錄：本目錄只收言論集的 ZJH- 讀稿，書外文獻在 external-drafts/`);
  }
}
// 書眉印的是部次名或節名，兩者都在目次裡；剝掉序數、頁碼與分隔符之後拿來比對。
const HEAD_NAMES = new Set(
  ['朱家驊先生言論集', ...tocIndex.items.flatMap((it) => [it.part, it.section, it.subsection])]
    .filter(Boolean)
    .map((raw) => (raw.includes('、') ? raw.split('、').slice(1).join('、') : raw))
    .map((n) => n.replace(/敎/g, '教')),
);
const headKey = (t) =>
  t
    .replace(/[敎]/g, '教')
    .replace(/[叄参]/g, '叁')
    .replace(/[（(][一二三四五六七八九十]+[）)]/g, '')
    .replace(/^[壹貳叁肆伍陸柒捌玖拾臺壺粜一二三四五六七八九十]{1,3}/, '')
    .replace(/[〇一二三四五六七八九十百]+$/, '')
    .replace(/[、,.．・\s【】\-—]/g, '');

if (draftFiles.length) {
  const ids = new Set(tocIndex.items.map((it) => it.id));
  const reviewedById = new Map(
    JSON.parse(
      await readFile(new URL('../../data/materials/speeches/reviewed.json', import.meta.url), 'utf8'),
    ).items.map((r) => [r.pieceId, r]),
  );
  // 卷首的獻詞與緣起不在目次的 198 篇裡，各自一份讀稿，用 frontMatter 一欄標出來。
  const drafts = [];
  for (const file of draftFiles) {
    drafts.push([file, JSON.parse(await readFile(new URL(file, DRAFT_DIR), 'utf8'))]);
  }
  // 嚴重度「擋」的形狀是機器判得出對錯的，命中就中止；「待核」要回原頁圖看，
  // 由 audit-drafts.mjs 列出來，不在這裡擋。
  const { results } = checkDrafts(drafts.map(([file, d]) => ({ path: file, paragraphs: d.paragraphs })));
  for (const r of results) {
    for (const f of r.findings) {
      if (f.severity !== '擋') continue;
      throw new Error(`${r.path} 第 ${f.paragraph} 段是辨讀稿殘留（${f.rule}）：「${f.sample}」`);
    }
  }
  const front = drafts.filter(([, d]) => d.frontMatter);
  if (drafts.length - front.length !== ids.size) {
    throw new Error(`讀稿 ${drafts.length - front.length} 篇，篇目 ${ids.size} 篇，兩者應一致`);
  }
  if (front.length !== 2) {
    throw new Error(`卷首讀稿應為獻詞與緣起兩篇，實得 ${front.length} 篇`);
  }
  for (const [file, draft] of front) {
    if (!draft.author) throw new Error(`${file} 是卷首的文字，要寫明作者是誰`);
    if (draft.part !== null) throw new Error(`${file} 不屬於原書的十四個部次，part 應為 null`);
  }
  for (const [file, draft] of drafts) {
    if (!draft.frontMatter && !ids.has(draft.id)) throw new Error(`讀稿 ${file} 的 id 不在篇目索引裡`);
    // 讀稿的狀態只有兩種：未校，或全篇逐頁核過。核過的要在 reviewed.json 有一條，
    // 而且那一條記的起訖頁要與該篇的頁範圍相同——「改了幾個字」與「每一頁都比對過」
    // 是兩件事，光看校訂表的條數分不出來。
    const review = reviewedById.get(draft.id) ?? null;
    if (draft.status === '逐頁核過的辨讀稿') {
      if (!review) throw new Error(`${file} 標成逐頁核過，而 reviewed.json 裡沒有這一篇`);
      const want = `${review.bookFrom}–${review.bookTo}`;
      if (draft.bookPages !== want) {
        throw new Error(`${file} 的頁範圍是 ${draft.bookPages}，reviewed.json 記的是 ${want}，核過的不是整篇`);
      }
      if (!draft.statusNote || !draft.statusNote.includes('逐欄回原頁圖核過')) {
        throw new Error(`${file} 沒有寫明怎麼核的`);
      }
    } else if (draft.status !== '未校辨讀稿') {
      throw new Error(`${file} 的 status 是「${draft.status}」，讀稿只有未校辨讀稿與逐頁核過的辨讀稿兩種`);
    } else {
      if (review) throw new Error(`${file} 在 reviewed.json 裡有一條，而讀稿還標著未校`);
      if (!draft.statusNote || !draft.statusNote.includes('未經逐字人工校訂')) {
        throw new Error(`${file} 沒有寫明未經逐字人工校訂`);
      }
    }
    if (!Array.isArray(draft.paragraphs) || draft.paragraphs.length === 0) {
      throw new Error(`${file} 沒有正文`);
    }
    // 頁碼改記成段落裡的字元位置（原書的分頁不是分段），指到不存在的段或超出段長就是壞的
    if (!Array.isArray(draft.pageBreaks) || draft.pageBreaks.length === 0) {
      throw new Error(`${file} 沒有原書頁碼的位置`);
    }
    for (const brk of draft.pageBreaks) {
      const para = draft.paragraphs[brk.para];
      if (typeof para !== 'string' || brk.offset > para.length) {
        throw new Error(`${file} 的頁碼位置 ${JSON.stringify(brk)} 指不到正文`);
      }
    }
    // 書眉與書根併進正文的殘留：頁碼的中文數字不該出現在該頁起頭
    const CN = ['〇', '一', '二', '三', '四', '五', '六', '七', '八', '九'];
    for (const brk of draft.pageBreaks) {
      if (!(brk.bookPage >= 100)) continue;
      const cn = String(brk.bookPage).split('').map((d) => CN[Number(d)]).join('');
      if (draft.paragraphs[brk.para].slice(brk.offset).startsWith(cn)) {
        throw new Error(`${file} 原書第 ${brk.bookPage} 頁的書根併進正文了`);
      }
    }
    // 辨讀稿的殘留形狀在共用層判（~/.claude/skills/cjk-print-ocr/ocr_shapes.py，經
    // @phenomcanvas/prose-rules/ocr 呼叫），本檔不再抄一份 regex：陳寅恪、德川、iias、
    // court 幾個倉讀的是同一份，共用層加一條形狀，各倉下一次執行就吃得到。
    // 書眉那一條留在這裡，它要拿本書的目次才判得出來。
    const titleInBody = (t) => t.length > 16 && /朱家.先生言.集/.test(t);
    if (!titleInBody('朱家驊先生言論集四、地質研究所該所自遷移以來') || titleInBody('四、地質研究所該所自遷移以來，卽着重輔助')) {
      throw new Error('書名書眉的檢查自測失敗：該報的沒報，或不該報的報了');
    }
    for (const [i, para] of draft.paragraphs.entries()) {
      const t = para.trim();
      if (t.length <= 16 && HEAD_NAMES.has(headKey(t))) {
        throw new Error(`${file} 第 ${i} 段是書眉殘留：「${t}」`);
      }
      // 書名那一種書眉黏在段裡（原書 80 頁「朱家驊先生言論集四、地質研究所」）：本書正文
      // 不會寫出自己的書名，卷首兩篇提到時只寫「言論集」。共用層認不得書名，留在這裡。
      if (titleInBody(t)) {
        throw new Error(`${file} 第 ${i} 段夾著書眉的書名：「${t.slice(0, 30)}」`);
      }
    }
    if (draft.missingBookPages?.length && !draft.missingNote) {
      throw new Error(`${file} 有缺頁卻沒有寫明是哪一頁`);
    }
    const text = JSON.stringify(draft);
    for (const forbidden of ['/Users/', 'Documents/NTU', 'z-library']) {
      if (text.includes(forbidden)) throw new Error(`${file} 含禁止字串：${forbidden}`);
    }
  }

  // ── 全書對帳 ──────────────────────────────────────────────────────────────
  // 上面各條看的是單篇內部。三道對帳跨篇看整本書：2026-08-24 那次，末篇的訖頁是空的，
  // ZJH-198 原書 745–750 只收到 745 那一頁、少掉 3,674 字，而每一道既有檢查都是綠的。
  // 例外寫在 data/materials/speeches/coverage-exceptions.json，不寫死在這裡。
  const pageMap = JSON.parse(
    await readFile(new URL('../../data/derived/page_map.json', import.meta.url), 'utf8'),
  );
  const pieceHeads = JSON.parse(
    await readFile(new URL('../../data/derived/piece_heads.json', import.meta.url), 'utf8'),
  );
  // 人工核過的篇界同時驗產物，防止只刪缺頁旗標卻仍混入下一節。
  const boundaryReviews = JSON.parse(await readFile(new URL('../../data/materials/speeches/boundary-reviews.json', import.meta.url), 'utf8')).reviews;
  for (const review of boundaryReviews) {
    const head = pieceHeads.items.find((item) => item.id === review.pieceId);
    const next = pieceHeads.items.find((item) => item.id === review.nextPieceId);
    const draft = drafts.find(([, item]) => item.id === review.pieceId)?.[1];
    if (!draft || head?.endPdfPage !== review.endPdfPage || head?.endBookPage !== review.endBookPage || next?.sharesStartPage !== false
      || !draft.paragraphs.at(-1)?.endsWith(review.lastText)
      || draft.pageBreaks.some((mark) => mark.bookPage > review.endBookPage)
      || review.nonBodyGaps.some((page) => draft.missingBookPages.includes(page))) {
      throw new Error(`已核定篇界與讀稿不符：${review.pieceId}`);
    }
    if (review.nonBodyGaps.some((page) => !pageMap.gaps.some((gap) => gap.bookPage === page))) {
      throw new Error(`原始頁碼跳號記錄被移除：${review.pieceId}`);
    }
  }
  const exceptions = JSON.parse(
    await readFile(new URL('../../data/materials/speeches/coverage-exceptions.json', import.meta.url), 'utf8'),
  );
  const skipPdf = exceptions.items.filter((e) => e.check === '篇目涵蓋');
  const skipPage = exceptions.items.filter((e) => e.check === '逐頁字數');

  // 一、正文頁全被篇目涵蓋。這一道不靠 endPdfPage 算得對，反過來查它。
  const covered = new Set();
  for (const h of pieceHeads.items) {
    const to = h.endPdfPage ?? h.pdfPage;
    for (let p = h.pdfPage; p <= to; p += 1) covered.add(p);
  }
  const orphans = pageMap.items
    .filter((it) => it.bookPage !== null || it.bookPageInferred !== null)
    .map((it) => it.pdfPage)
    .filter((p) => !covered.has(p))
    .filter((p) => !skipPdf.some((e) => p >= e.pdfFrom && p <= e.pdfTo));
  if (orphans.length) {
    throw new Error(
      `PDF 第 ${orphans.join('、')} 頁有正文卻不屬於任何一篇：某一篇的起訖頁算錯了，`
      + '或例外清單少登記一段（data/materials/speeches/coverage-exceptions.json）',
    );
  }

  // 二、篇中間頁的字數對帳。首頁與末頁不算，篇從頁中起、末頁讓給下一篇，本來只佔半頁。
  // 差額的底是書眉八字加部次名：實測 395 個中間頁，中位數 10、平均 9.4，門檻取 20。
  // 讀稿的頁碼與 page_map 由相鄰頁推得的頁碼在六處差一（page_map.json 的 caveats 有記），
  // 所以哪一頁對哪一張辨讀稿不按頁碼配，按內容配：拿該頁正文開頭的字去該篇的頁區間裡找。
  const PAGE_CHAR_GAP = 20;
  const CJK_ALL = /[\u4e00-\u9fff\uf900-\ufaff]/g;
  const cjkCount = (t) => (t.match(CJK_ALL) ?? []).length;
  const cjkOnly = (t) => (t.match(CJK_ALL) ?? []).join('');
  const GCV_TXT = new URL('../../data/materials/speeches/gcv/txt/', import.meta.url);
  const gcvPrefix = '朱家驊先生言論集 (王聿均,孫斌合编)-';
  const pageText = new Map();
  const readPage = async (pdfPage) => {
    if (pageText.has(pdfPage)) return pageText.get(pdfPage);
    const name = `${gcvPrefix}${String(pdfPage).padStart(3, '0')}.txt`;
    let raw;
    try {
      raw = await readFile(new URL(encodeURIComponent(name), GCV_TXT), 'utf8');
    } catch {
      throw new Error(
        `讀不到辨讀稿 ${name}：逐頁字數對帳跑不了。辨讀稿不進版控，`
        + '要先把 data/materials/speeches/gcv/txt/ 補齊再驗',
      );
    }
    pageText.set(pdfPage, raw);
    return raw;
  };
  const headById = new Map(pieceHeads.items.map((h) => [h.id, h]));
  const thin = [];
  const unaligned = [];
  let reconciled = 0;
  for (const [file, draft] of drafts) {
    if (draft.frontMatter) continue;
    const h = headById.get(draft.id);
    if (!h) continue;
    const brks = draft.pageBreaks;
    if (brks.length < 3) continue;
    const at = (b) => draft.paragraphs.slice(0, b.para).reduce((n, t) => n + t.length, 0) + b.offset;
    const marks = brks.map(at).concat(draft.paragraphs.reduce((n, t) => n + t.length, 0));
    const whole = draft.paragraphs.join('');
    const lastPdf = h.endPdfPage ?? h.pdfPage;
    let cursor = h.pdfPage;
    for (let i = 1; i < brks.length - 1; i += 1) {
      const bookPage = brks[i].bookPage;
      const segment = cjkOnly(whole.slice(marks[i], marks[i + 1]));
      // 該頁開頭的字去辨讀稿裡找；GCV 在換欄處偶爾掉頭一兩個字，所以備三個位置的鑰匙
      const keys = [segment.slice(0, 8), segment.slice(16, 24), segment.slice(40, 48)]
        .filter((k) => k.length === 8);
      let pdfPage = null;
      for (let p = cursor; p <= lastPdf && pdfPage === null; p += 1) {
        const raw = cjkOnly(await readPage(p));
        if (keys.some((k) => raw.includes(k))) pdfPage = p;
      }
      if (pdfPage === null) {
        if (draft.missingBookPages?.includes(bookPage)) continue;
        unaligned.push(`${draft.id} 原書第 ${bookPage} 頁：正文開頭在 PDF ${cursor}–${lastPdf} 都找不到`);
        continue;
      }
      cursor = pdfPage + 1;
      if (skipPage.some((e) => e.pieceId === draft.id && bookPage >= e.bookFrom && bookPage <= e.bookTo)) continue;
      reconciled += 1;
      const drafted = segment.length;
      const recognised = cjkCount(await readPage(pdfPage));
      if (recognised - drafted > PAGE_CHAR_GAP) {
        thin.push(`${draft.id} 原書第 ${bookPage} 頁（PDF ${pdfPage}）讀稿 ${drafted} 字、辨讀稿 ${recognised} 字，差 ${recognised - drafted}`);
      }
    }
  }
  if (unaligned.length) {
    throw new Error(`有 ${unaligned.length} 頁對不到辨讀稿，逐頁字數無從核起：\n  ${unaligned.join('\n  ')}`);
  }
  if (thin.length) {
    throw new Error(`逐頁字數對不上，${thin.length} 頁：\n  ${thin.join('\n  ')}`);
  }

  // 三、篇的頁數與 pageBreaks 數對得上。共用起頁（該頁只排得下標題行）與共用訖頁
  // （末頁讓給下一篇）各准少一個。
  for (const [file, draft] of drafts) {
    if (draft.frontMatter) continue;
    const h = headById.get(draft.id);
    if (!h) continue;
    const span = (h.endPdfPage ?? h.pdfPage) - h.pdfPage + 1;
    const allowed = span - (h.sharesStartPage ? 1 : 0) - (h.sharesEndPage ? 1 : 0);
    if (draft.pageBreaks.length < allowed) {
      throw new Error(
        `${file} 佔 ${span} 個 PDF 頁，讀稿只記到 ${draft.pageBreaks.length} 頁`
        + `（共用起頁 ${Boolean(h.sharesStartPage)}、共用訖頁 ${Boolean(h.sharesEndPage)}，至少該有 ${allowed} 頁）`,
      );
    }
  }
  console.log(`全書對帳：正文頁 0 孤兒、逐頁字數核過 ${reconciled} 頁、篇的頁數 ${drafts.length - 2} 篇對得上。`);
}

// ── 年表 ────────────────────────────────────────────────────────────────────
// 底本是胡頌平的年譜，著作權存續至 2038 年底，公開的條件是標明出處；材料性質（口述紀錄
// 為主、成書倉促）與尚未校訂的五十頁也要寫在資料裡，前端才印得出來。
let chronology = null;
try {
  chronology = JSON.parse(
    await readFile(new URL('../../data/processed/chronology.json', import.meta.url), 'utf8'),
  );
} catch {
  chronology = null;
}
if (chronology) {
  for (const key of ['source', 'rights', 'materialNature', 'transcription', 'unreviewedOcr', 'errata', 'years']) {
    if (!(key in chronology)) throw new Error(`chronology.json 缺少必要欄位：${key}`);
  }
  if (!chronology.source.url) throw new Error('chronology.json 沒有官方全文連結');
  if (!chronology.rights.includes('胡頌平')) throw new Error('chronology.json 的著作權說明沒有指名作者');
  if (chronology.years.length !== chronology.stats.yearCount) {
    throw new Error('chronology.json 的 stats.yearCount 與實際年目數不符');
  }
  // 71 個年目全部存在，且每一個都有正文（無來源缺口）
  if (chronology.years.length !== 71) throw new Error(`chronology.json 應有 71 個年目，實得 ${chronology.years.length}`);
  for (const y of chronology.years) {
    if (!y.text) throw new Error(`${y.ce} 年沒有正文，也沒有明確的來源缺口說明`);
  }
  // 1893 與 1963 兩端年目要看得到正文
  const first = chronology.years.find((y) => y.ce === 1893);
  const last = chronology.years.find((y) => y.ce === 1963);
  if (!first?.text?.charCount) throw new Error('1893 年沒有正文');
  if (!last?.text?.charCount) throw new Error('1963 年沒有正文');
  // 1937 不得再以跨頁殘句開頭：第一段須以年目抬頭語（歲數）或日期起頭，不是承接前頁的半句
  const y1937 = chronology.years.find((y) => y.ce === 1937);
  if (y1937?.text && /^的/.test(y1937.text.paragraphs[0])) {
    throw new Error('1937 年正文第一段疑似跨頁殘句（以「的」開頭）');
  }
  // 年表的正文與言論集的讀稿走同一套辨讀稿殘留形狀。先前這道閘只掃 reading-drafts，
  // 年表 50,501 字沒有任何東西在看：2026-08-25 那批標點糾察裡，年譜 356 頁的「。。」與
  // 360 頁的「！。」是臨時寫的腳本才找到的，不是閘報出來的。
  {
    const items = chronology.years
      .filter((y) => y.text && y.text.paragraphs)
      // 原書 379、386 頁印了 U+23C76「𣱶」（擴充 B 區），共用閘的正文字元表不含擴充區；
      // 檢查前把它換成單一漢字，只為讓它過「非正文字元」，不改產物。字型是否畫得出由 phenom-ui 的缺字對照表與檢查負責。
      .map((y) => ({ path: `${y.ce} 年`, paragraphs: y.text.paragraphs.map((p) => p.replaceAll('𣱶', '卜')) }));
    const { results } = checkDrafts(items);
    for (const r of results) {
      for (const f of r.findings) {
        if (f.severity !== '擋') continue;
        throw new Error(`年表 ${r.path} 第 ${f.paragraph} 段是辨讀稿殘留（${f.rule}）：「${f.sample}」`);
      }
    }
  }
  // 勘誤編註：errata.json 每條帶 anchor 的勘誤都要掛在正文上，notes 的範圍文字須等於 mark
  {
    const errata = JSON.parse(await readFile(new URL('../../data/materials/chronology/errata.json', import.meta.url), 'utf8'));
    const want = [...errata.official.items, ...errata.foundHere.items].filter((i) => i.anchor);
    const hung = chronology.years.flatMap((y) => (y.text?.notes ?? []).map((n) => ({ y, n })));
    if (!want.length || hung.length !== want.length) {
      throw new Error(`年表正文掛上 ${hung.length} 條勘誤編註，errata.json 帶 anchor 的有 ${want.length} 條，兩者須相等且不為 0`);
    }
    for (const { y, n } of hung) {
      const span = y.text.paragraphs[n.para]?.slice(n.start, n.end);
      if (!want.some((i) => i.mark === span && i.bookPage === n.bookPage)) {
        throw new Error(`${y.ce} 年勘誤編註範圍「${span}」（原書 ${n.bookPage} 頁）與 errata.json 的 mark 不符`);
      }
    }
  }
  // 377–393 頁（人工逐頁校訂範圍）落在的年目，transcriptionStatus 必須是 verified 或 mixed，不能被 gcv 蓋掉
  for (const y of chronology.years) {
    if (!y.text) continue;
    const touchesVerifiedRange = y.text.pageBreaks.some((b) => b.bookPage >= 377 && b.bookPage <= 393);
    if (touchesVerifiedRange && !['verified', 'mixed'].includes(y.text.transcriptionStatus)) {
      throw new Error(`${y.ce} 年的內容落在原書 377–393 頁，transcriptionStatus 卻是 ${y.text.transcriptionStatus}`);
    }
    if (!['verified', 'gcv', 'mixed'].includes(y.text.transcriptionStatus)) {
      throw new Error(`${y.ce} 年的 transcriptionStatus 不是已知值：${y.text.transcriptionStatus}`);
    }
    for (const b of y.text.pageBreaks) {
      // 來源標記看有沒有逐頁校訂表：有表的頁 source 是 verified，沒表的才是 gcv
      const hasTable = existsSync(new URL(`../../data/materials/chronology/corrections/pg-${String(b.bookPage - 352).padStart(2, '0')}.tsv`, import.meta.url));
      if (hasTable !== (b.source === 'verified')) {
        throw new Error(`${y.ce} 年原書第 ${b.bookPage} 頁${hasTable ? '有' : '沒有'}校訂表，pageBreak 的 source 卻是 ${b.source}`);
      }
    }
  }
  const pieceIds = new Set(tocIndex.items.map((it) => it.id));
  const punctIssues = [];
  for (let i = 0; i < chronology.years.length; i += 1) {
    const y = chronology.years[i];
    const prev = chronology.years[i - 1];
    if (prev && y.ce <= prev.ce) throw new Error(`年目未依年遞增：${y.ce}`);
    if (prev && y.bookPage < prev.bookPage) throw new Error(`年目起頁未依原書遞增：${y.ce}`);
    // 民國紀年與西元必須相差 1911；原書誤植的兩處已在建置時以民國紀年為準改正
    const roc = /民國 (\d+) 年/.exec(y.rocLabel);
    const before = /民前 (\d+) 年/.exec(y.rocLabel);
    const implied = y.rocLabel === '民國元年' ? 1912
      : roc ? Number(roc[1]) + 1911
        : before ? 1912 - Number(before[1]) : null;
    if (implied === null) throw new Error(`年目的民國紀年寫法認不出來：${y.rocLabel}`);
    if (implied !== y.ce) throw new Error(`${y.rocLabel} 換算應為 ${implied}，年目寫的是 ${y.ce}`);
    for (const piece of y.pieces ?? []) {
      if (!pieceIds.has(piece.id)) throw new Error(`${y.ce} 年掛的篇目 ${piece.id} 不在篇目索引裡`);
      if (Number(piece.dateIso.slice(0, 4)) !== y.ce) {
        throw new Error(`${piece.id} 的日期是 ${piece.dateIso}，卻掛在 ${y.ce} 年`);
      }
    }
    if (!y.text) continue;
    const joined = y.text.paragraphs.join('');
    if ([...joined].length !== y.text.charCount) throw new Error(`${y.ce} 年的字數與正文不符`);
    if (!joined.length) throw new Error(`${y.ce} 年有 text 卻沒有正文`);
    for (const brk of y.text.pageBreaks) {
      const para = y.text.paragraphs[brk.para];
      if (typeof para !== 'string' || brk.offset > para.length) {
        throw new Error(`${y.ce} 年的頁碼位置 ${JSON.stringify(brk)} 指不到正文`);
      }
    }
    // 只有一截在已校訂範圍內的年，要寫明缺的是哪一段；不寫就等於把半年當成全年
    if (y.text.coverage === '部分' && !y.text.coverageNote) {
      throw new Error(`${y.ce} 年的正文只有一部分，卻沒有寫明缺哪一段`);
    }
    if (y.text.printedHeading && !y.text.printedHeadingNote) {
      throw new Error(`${y.ce} 年的原書抬頭有誤植，卻沒有寫明錯在哪裡`);
    }
    // 標點糾察（站主 2026-08-24 令，起因是「首都革命」缺閉引號、「地質學概論'」的半形撇、
    // 「各地旅行」段末無句讀）。年目是完整的敘事單位，引號括號在年內不成對就是辨讀錯——
    // 原書跨段引文的兩半各在同一年的兩段裡，join 起來仍然成對。一次收齊全部再報，
    // 修正走 corrections/pg-NN.tsv，逐處回原頁圖。
    for (const [open, close] of [['「', '」'], ['『', '』'], ['（', '）']]) {
      const no = joined.split(open).length - 1;
      const nc = joined.split(close).length - 1;
      if (no !== nc) punctIssues.push(`${y.ce} 年的 ${open}${close} 不成對：${no} 對 ${nc}`);
    }
    // 貼著漢字的半形撇、引號、角括號與半形括號——中西成對符號各取一半（「巴達帕斯特
    // （Budapest)」）就在這裡現形。拉丁文自己的半形括號（「(Zeche Hollandine)」）與
    // d'Alembert 的撇號兩側都不是漢字，原書就那樣排，不報。成對且括號裡沒有漢字的
    // 半形括號即使貼著漢字也不報——括號的寬度照這一對的內容定（lib/punctuation.mjs 的
    // 定寬規則），原書拉丁人名的括號就排半形（「將軍 (General Faupel)，」，19、50 頁核過）。
    const latinParen = new Set();
    {
      const stack = [];
      for (let i = 0; i < joined.length; i += 1) {
        if (joined[i] === '(') stack.push(i);
        else if (joined[i] === ')' && stack.length) {
          const j = stack.pop();
          if (!/[一-鿿]/.test(joined.slice(j + 1, i))) { latinParen.add(j); latinParen.add(i); }
        }
      }
    }
    for (const m of joined.matchAll(/(?<=[一-鿿。，「」（）])['"<>()]|['"<>()](?=[一-鿿。，「」（）])/g)) {
      if (latinParen.has(m.index)) continue;
      punctIssues.push(`${y.ce} 年正文有散的半形字元「${m[0]}」：…${joined.slice(Math.max(0, m.index - 8), m.index + 9)}…`);
    }
    // 夾在漢字或全形標點之間的半形標點（widen 的鄰居判斷漏掉的）
    for (const m of joined.matchAll(/[一-鿿。，；：」』）][,.;:!?][一-鿿「『（]/g)) {
      punctIssues.push(`${y.ce} 年正文夾著半形標點：…${joined.slice(Math.max(0, m.index - 6), m.index + 9)}…`);
    }
    // 段末要有句讀（GCV 會掉段末句號：「⋯各地旅行」）。收在冒號上的段是引起下段的引文，
    // 照留；碑文落款（1963 年墓表的「陸翰芹敬書」）原書就沒有句讀，也照留。
    for (const para of y.text.paragraphs) {
      const t = para.trim();
      if (t && !/[。！？：，；」』）…⋯]$/.test(t) && !/敬書$|敬立$|拜撰$/.test(t)) {
        punctIssues.push(`${y.ce} 年有一段收在「${t.slice(-8)}」，段末無句讀`);
      }
    }
  }
  if (punctIssues.length) {
    throw new Error(`年譜標點糾察 ${punctIssues.length} 處：\n  ${punctIssues.join('\n  ')}`);
  }
  const chronText = JSON.stringify(chronology);
  for (const forbidden of ['/Users/', 'Documents/NTU', 'z-library']) {
    if (chronText.includes(forbidden)) throw new Error(`chronology.json 含禁止字串：${forbidden}`);
  }
}

// 編輯體例頁：前端渲染的是 data/processed/editorial-notes.json，而它的母本是
// data/materials/editorial-notes.md。這裡拿母本重組一次跟產物比對——只驗「檔案在不在」的話，
// 母本改了而沒重跑 build 的情形照樣全綠，讀者看到的仍是舊的體例。
{
  const markdown = await readFile(new URL('../../data/materials/editorial-notes.md', import.meta.url), 'utf8');
  const fresh = buildEditorialNotes({ markdown, label: 'data/materials/editorial-notes.md' });
  let built;
  try {
    built = JSON.parse(await readFile(new URL('../../data/processed/editorial-notes.json', import.meta.url), 'utf8'));
  } catch {
    throw new Error('editorial-notes.json 不在，跑 build-editorial-notes.mjs');
  }
  if (JSON.stringify(built) !== JSON.stringify(fresh)) {
    throw new Error('editorial-notes.json 與母本對不上，跑 build-editorial-notes.mjs 重建');
  }
  if (!built.intro.length || built.sections.some((s) => !s.paragraphs.length)) {
    throw new Error('editorial-notes.json 有一節沒有正文');
  }
}

// 前端印得出來的散文不准帶工程語言（站主 2026-08-26：「工程語言禁上前端」）。核對過程用的
// 辨讀引擎、解析度、建置與腳本，是維護的紀錄，家在 engineering/LOG.md 與校訂表；讀者要的是
// 這一篇改了哪幾處。校訂全文的 statusNote 留著當內部紀錄，前端印的是 correctionNote。
const FRONTEND_FORBIDDEN = [
  'Google Cloud Vision', 'GCV', 'OCR', 'dpi', '腳本', '建置', 'commit', 'validate', 'JSON',
];
{
  const notes = JSON.parse(
    await readFile(new URL('../../data/processed/editorial-notes.json', import.meta.url), 'utf8'),
  );
  const prose = [
    ...data.verifiedTexts.map((v) => [`${v.id} correctionNote`, v.correctionNote ?? '']),
    ...notes.intro.map((para, i) => [`editorial-notes 引言第 ${i + 1} 段`, para]),
    ...notes.sections.flatMap((s) => s.paragraphs.map((para) => [`editorial-notes「${s.heading}」`, para])),
  ];
  for (const [where, text] of prose) {
    for (const word of FRONTEND_FORBIDDEN) {
      if (text.includes(word)) throw new Error(`${where} 帶工程語言「${word}」，那一句不上前端`);
    }
  }
  for (const v of data.verifiedTexts) {
    if (v.statusNote && !v.correctionNote) {
      throw new Error(`${v.id} 有 statusNote 而沒有 correctionNote，前端會退回沒有內容的說明`);
    }
  }
}

// ── 全文檢索的語料 ────────────────────────────────────────────────────────
// 三件事分開查，因為它們的下一步不同：檔在不在（沒產）、與母本一不一致（母本改了沒重產）、
// 覆蓋範圍對不對（來源目錄的形狀變了，而建置與驗證會一起錯過同一批檔）。
// 一致性用重建比對，判準只有 build-search-corpus.mjs 那一份——驗證器不另寫一遍怎麼收。
{
  const { buildSearchCorpus, OUT, TYPES, REVIEWS } = await import('./build-search-corpus.mjs');
  let onDisk;
  try {
    onDisk = JSON.parse(await readFile(OUT, 'utf8'));
  } catch {
    throw new Error('search-corpus.json 不在，跑 build-search-corpus.mjs');
  }

  const { supersededTocIds, ...fresh } = buildSearchCorpus();
  const { generatedAt, ...stored } = onDisk;
  if (JSON.stringify(stored) !== JSON.stringify(fresh)) {
    throw new Error('search-corpus.json 與母本對不上，跑 build-search-corpus.mjs 重建');
  }

  // 來源各自數一次，數的是各層的登記表，不是目錄裡的檔。照建置那支的 glob 再數一遍是不行的：
  // glob 哪天不再匹配，建置與驗證會一起漏掉同一批檔，而數目照樣相等。
  const verified = toc.items.filter((item) => item.textPath).length;
  const chronologyYears = JSON.parse(
    await readFile(new URL('../../data/processed/chronology.json', import.meta.url), 'utf8'),
  ).years.length;
  const relatedDocs = JSON.parse(
    await readFile(new URL('../../data/processed/related-documents.json', import.meta.url), 'utf8'),
  ).documents.length;
  const expected = {
    verified,
    draft: toc.items.length - verified,
    'front-matter': data.tableOfContents.frontMatter.filter((entry) => entry.id).length,
    chronology: chronologyYears,
    external: relatedDocs,
  };
  for (const type of TYPES) {
    const got = stored.stats.byType[type];
    if (got !== expected[type]) {
      throw new Error(`語料的 ${type} 收了 ${got} 筆，來源實數是 ${expected[type]} 筆`);
    }
    if (!got) throw new Error(`語料的 ${type} 一筆都沒有——來源目錄空了或收錄的形狀變了`);
  }

  const blank = stored.records.filter((record) => !record.text?.trim());
  if (blank.length) throw new Error(`語料有 ${blank.length} 筆正文是空的：${blank.slice(0, 5).map((r) => r.id).join('、')}`);
  const ids = new Set(stored.records.map((record) => record.id));
  if (ids.size !== stored.records.length) throw new Error('語料的 id 有重複');

  // 分類的筆數加起來要等於總筆數。TYPES 少一個字串，那一類就同時從 byType、建置的空類檢查
  // 與上面那圈覆蓋檢查裡消失，三處一起瞎掉而總筆數不動。
  const typeSum = TYPES.reduce((sum, type) => sum + (stored.stats.byType[type] ?? 0), 0);
  if (typeSum !== stored.records.length) {
    throw new Error(`語料分類的筆數合計 ${typeSum}，總筆數 ${stored.records.length}——有一類不在 TYPES 裡`);
  }

  // ── 正文有沒有被截掉 ──────────────────────────────────────────────────
  // 上面那道重建比對問的是「產物是不是這支建置的最新輸出」，不是「這支建置讀對了沒有」。
  // 抽取本身寫錯時兩邊一起錯，等式照樣成立。以下四項都拿別支腳本的產物當對照。
  const recordById = Object.fromEntries(stored.records.map((record) => [record.id, record]));

  // 讀稿、卷首與年譜：字數對回各自母本記的 charCount（段落以換行相接，故差 段數 − 1）。
  const chronology = JSON.parse(
    await readFile(new URL('../../data/processed/chronology.json', import.meta.url), 'utf8'),
  );
  const draftIndex = JSON.parse(
    await readFile(new URL('../../data/processed/reading-drafts/index.json', import.meta.url), 'utf8'),
  );
  // 已有校訂稿的那幾篇，語料收的是校訂稿，字數本來就與讀稿不同——比對只對還走讀稿的那些做。
  const charCountOf = [
    ...draftIndex.items.map((item) => [item.id, item.charCount, ['draft', 'front-matter']]),
    ...chronology.years.map((year) => [`year-${year.ce}`, year.text.charCount, ['chronology']]),
  ];
  const truncated = [];
  for (const [id, want, types] of charCountOf) {
    const record = recordById[id];
    if (!record || !types.includes(record.type)) continue;
    const chars = [...record.text].length - (record.text.split('\n').length - 1);
    if (chars !== want) truncated.push(`${id} 語料 ${chars} 字、母本 ${want} 字`);
  }
  if (truncated.length) {
    throw new Error(`語料的正文與母本字數不符（${truncated.length} 筆）：${truncated.slice(0, 5).join('；')}`);
  }

  // 校訂稿與書外文獻沒有可比的字數欄，改查每一段都還在。校訂稿的正文靠一行 --- 切掉校訂記錄，
  // 排印件的水平線落在正文中段就會把後面整段切掉，而筆數與空正文檢查都看不到。
  const missing = [];
  for (const verified of data.verifiedTexts) {
    const record = recordById[verified.id];
    if (!record) { missing.push(`${verified.id} 不在語料裡`); continue; }
    for (const para of verified.paragraphs) {
      // 語料一律不含敬空，校訂稿正文則照原書帶著，比對前先去掉
      if (!record.text.includes(dropHonorificSpace(para).trim())) missing.push(`${verified.id}「${para.trim().slice(0, 16)}⋯」`);
    }
  }
  for (const record of stored.records.filter((row) => row.type === 'external')) {
    const source = JSON.parse(
      await readFile(new URL(`../../data/processed/external-drafts/${record.id}.json`, import.meta.url), 'utf8'),
    );
    for (const para of source.paragraphs) {
      const text = para.trim();
      if (text && !record.text.includes(text)) missing.push(`${record.id}「${text.slice(0, 16)}⋯」`);
    }
  }
  if (missing.length) {
    throw new Error(`語料漏掉母本的段落（${missing.length} 處）：${missing.slice(0, 5).join('；')}`);
  }

  // 欄位改名不會報錯，只會讓那一欄靜靜變成 null（建置端一律 ?? null）。日期是其中最容易
  // 掉的一欄，拿篇目登記的日期筆數對它。
  const datedPieces = toc.items.filter((item) => item.dateOriginal).length;
  const datedRecords = stored.records.filter(
    (record) => (record.type === 'draft' || record.type === 'verified') && record.dateOriginal,
  ).length;
  if (datedRecords !== datedPieces) {
    throw new Error(`語料帶日期的 ${datedRecords} 筆，篇目登記有日期的 ${datedPieces} 篇——母本的欄位可能改名了`);
  }

  // 母本的狀態欄帶著辨讀引擎的名字，讀者看到的那句話由前端照代碼給；語料裡留下自由文字，
  // 遲早有一天會被原樣印到頁面上（站主 2026-08-26：「工程語言禁上前端」）。
  const stray = stored.records.filter((record) => !REVIEWS.includes(record.review) || 'status' in record);
  if (stray.length) {
    throw new Error(`語料的校訂狀態欄不合規：${stray.slice(0, 5).map((r) => r.id).join('、')}`);
  }

  const forms = Object.entries(stored.variants);
  // 只查非空的話，對照表從 18 組砍到 1 組照樣通過，而寬鬆模式會安靜地退化。下限往上調是加組，
  // 往下調要有人動這個數字——刻意撤掉某一組時連同這裡一起改。
  const VARIANT_FLOOR = 18;
  if (forms.length < VARIANT_FLOOR) {
    throw new Error(`語料的異體字只有 ${forms.length} 形，少於下限 ${VARIANT_FLOOR}——對照表被砍過，或者讀到的不是正本`);
  }
  for (const [from, to] of forms) {
    if ([...from].length !== 1 || [...to].length !== 1) {
      throw new Error(`異體字對照「${from}→${to}」不是單一字元對單一字元，命中位置會與原文對不上`);
    }
  }
  console.log(
    `檢索語料：${stored.stats.records} 筆、${stored.stats.chars.toLocaleString('en-US')} 字（`
    + TYPES.map((type) => `${type} ${stored.stats.byType[type]}`).join('、')
    + `），異體字 ${forms.length} 形`,
  );
}

const serialized = JSON.stringify(data);
for (const forbidden of ['/Users/', 'Documents/NTU', 'z-library', '1lib.sk', 'z-lib.sk']) {
  if (serialized.includes(forbidden)) throw new Error(`公開資料含禁止字串：${forbidden}`);
}

// 篇端題下資訊母本（data/materials/speeches/heads.tsv）：2026-12-14 加。機器抽的「場合」靠辨讀稿的行格式猜，
// ZJH-074、077 的副題被當成正文第一段，078 的整個不見。人工依頁圖核定的寫在母本，這道檢查擋三件事：
// 母本列了目次沒有的篇；核定的副題仍留在正文首段；母本宣告「# coverage: complete」後還有篇未列。
{
  const headsText = await readFile(new URL('../../data/materials/speeches/heads.tsv', import.meta.url), 'utf8');
  const lines = headsText.split('\n').filter((l) => l.trim());
  const complete = lines.some((l) => /^#\s*coverage:\s*complete\s*$/.test(l));
  const rows = lines.filter((l) => !l.startsWith('#'));
  const cols = rows.shift()?.split('\t') ?? [];
  if (cols.join(',') !== 'pieceId,occasion,dateInText,bookPage,how') throw new Error(`heads.tsv 欄位應為 pieceId、occasion、dateInText、bookPage、how，實為 ${cols.join('、')}`);
  const tocIds = new Set(tocIndex.items.map((it) => it.id));
  const seen = new Set();
  const sq = (t) => String(t ?? '').replace(/\s/g, '');
  for (const l of rows) {
    const r = Object.fromEntries(cols.map((c, i) => [c, (l.split('\t')[i] ?? '').trim()]));
    if (!tocIds.has(r.pieceId)) throw new Error(`heads.tsv 的 ${r.pieceId} 不在目次`);
    if (seen.has(r.pieceId)) throw new Error(`heads.tsv 的 ${r.pieceId} 重複`);
    seen.add(r.pieceId);
    if (!/^\d+$/.test(r.bookPage)) throw new Error(`heads.tsv 的 ${r.pieceId} 缺核對所依的原書頁`);
    if (r.occasion) {
      const draft = JSON.parse(await readFile(new URL(`../../data/processed/reading-drafts/${r.pieceId}.json`, import.meta.url), 'utf8'));
      if (sq(draft.paragraphs?.[0]) === sq(r.occasion)) {
        throw new Error(`${r.pieceId} 的題下副題「${r.occasion}」仍是正文第一段；在 corrections/${r.pieceId}.tsv 刪去`);
      }
    }
  }
  if (complete) {
    const missing = [...tocIds].filter((id) => !seen.has(id));
    if (missing.length) throw new Error(`heads.tsv 宣告全數核定，但有 ${missing.length} 篇未列：${missing.slice(0, 8).join('、')}`);
  }
  console.log(`篇端題下資訊：${seen.size}/${tocIds.size} 篇已依頁圖核定${complete ? '（全數）' : ''}`);
}

console.log('公開資料驗證通過。');
