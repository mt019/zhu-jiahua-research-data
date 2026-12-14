#!/usr/bin/env node
// 第二期引用抽取：從登記論著的本機全文抽出對《朱家驊先生言論集》、《傅斯年遺札》、胡頌平《朱家驊年譜》的引用，
// 寫進進版控的 data/derived/bibliography/citations-extracted.jsonl，build-bibliography 讀這份。
// 全文不進版控，所以抽取結果要落檔；--check 在本機重抽比對，並報「提到書名、附近有頁碼卻抽不出」的寬鬆命中。
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = process.env.BIB_ROOT || path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const OUT = path.join(ROOT, 'data/derived/bibliography/citations-extracted.jsonl');
const EXCEPT = path.join(ROOT, 'data/materials/bibliography/extract-exceptions.tsv');
const CHECK = process.argv.includes('--check');
const problems = [];
const readTsv = (p) => {
  const lines = fs.readFileSync(p, 'utf8').split('\n').filter((l) => l && !l.startsWith('#'));
  const head = lines.shift().split('\t');
  return lines.map((l) => Object.fromEntries(l.split('\t').map((v, i) => [head[i], v])));
};

// 被引單位的頁碼對照
const toc = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/derived/toc_index.json'), 'utf8')).items
  .filter((i) => Number.isInteger(i.bookStartPage)).sort((a, b) => a.bookStartPage - b.bookStartPage);
// 注文在書名前帶〈篇名〉時以篇名為準（作者印的頁碼偶有錯置），找不到相近篇名才用頁碼推。
const norm = (t) => t.replace(/[\s〈〉《》「」、，。：:；（）()之的附]/g, '');
const bigrams = (t) => new Set([...Array(Math.max(t.length - 1, 0))].map((_, i) => t.slice(i, i + 2)));
const sim = (a, b) => { const A = bigrams(norm(a)); const B = bigrams(norm(b)); let n = 0; for (const x of A) if (B.has(x)) n += 1; return A.size && B.size ? n / Math.min(A.size, B.size) : 0; };
const zjhByTitle = (title) => {
  let best = null; let score = 0;
  for (const i of toc) { const v = sim(title, i.title); if (v > score) { score = v; best = i; } }
  return score >= 0.6 ? best.id : null;
};
const zjhAt = (p) => { let hit = null; for (const i of toc) { if (i.bookStartPage <= p) hit = i; else break; } return hit?.id; };
const letters = readTsv(path.join(ROOT, 'data/materials/fu-sinian-yizha/letters.tsv'))
  .map((r) => ({ id: r.id, vol: Number(r.volume), page: Number(r.book_page) })).filter((r) => r.vol && r.page);
const fuAt = (vol, p1, p2) => {
  const inVol = letters.filter((l) => l.vol === vol).sort((a, b) => a.page - b.page);
  const startBefore = inVol.filter((l) => l.page <= p1).map((l) => l.page).pop();
  return inVol.filter((l) => l.page === startBefore || (l.page > p1 && l.page <= p2)).map((l) => l.id);
};

const CN = { 一: 1, 二: 2, 三: 3, 1: 1, 2: 2, 3: 3 };
const RULES = [
  {
    name: '言論集', title: /《朱家[驊骅]先生言[論论]集》/g,
    re: /《朱家[驊骅]先生言[論论]集》[^《》]{0,40}?(?:頁|页|第)(\d{1,3})(?:[-–－~至](\d{1,3}))?/g,
    targets: (m, flat) => {
      const before = flat.slice(Math.max(0, m.index - 60), m.index);
      const t = [...before.matchAll(/〈([^〈〉]{2,40})[〉》]/g)].pop();
      const byTitle = t && zjhByTitle(t[1]);
      if (byTitle) return [`zjh:${byTitle}`];
      return [...new Set(range(m[1], m[2]).map(zjhAt).filter(Boolean))].map((id) => `zjh:${id}`);
    },
  },
  {
    name: '遺札', title: /《傅斯年[遺遗]札》/g,
    re: /《傅斯年[遺遗]札》[^《》]{0,12}?第?([一二三123])[卷冊册][^《》]{0,50}?(?:頁|页)(\d{1,4})(?:[-–－~至](\d{1,4}))?/g,
    targets: (m) => fuAt(CN[m[1]], Number(m[2]), Number(m[3] || m[2])).map((id) => `fu:${id}`),
  },
  {
    name: '朱家驊年譜', title: /《朱家[驊骅]年[譜谱]》/g,
    re: /《朱家[驊骅]年[譜谱]》[^《》]{0,40}?(?:頁|页|第)(\d{1,3})(?:[-–－~至](\d{1,3}))?/g,
    targets: () => ['work:hu-songping-1969'],
  },
];
function range(a, b) {
  const s = Number(a); const e = b ? Number(b) : s;
  return e >= s && e - s < 40 ? Array.from({ length: e - s + 1 }, (_, i) => s + i) : [s];
}

const works = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/derived/archive-usage/citing-works.json'), 'utf8')).works;
const exceptions = fs.existsSync(EXCEPT) ? readTsv(EXCEPT) : [];
const rows = [];
let textsRead = 0;
for (const w of works) {
  const file = path.join(ROOT, w.text);
  if (!fs.existsSync(file)) { problems.push(`${w.id}：本機全文不存在，無法抽取：${w.text}`); continue; }
  textsRead += 1;
  const flat = fs.readFileSync(file, 'utf8').replace(/\s+/g, '');
  for (const rule of RULES) {
    const covered = new Set();
    for (const m of flat.matchAll(rule.re)) {
      covered.add(m.index);
      const locator = `p${m[rule.name === '遺札' ? 2 : 1]}${m[rule.name === '遺札' ? 3 : 2] ? `-${m[rule.name === '遺札' ? 3 : 2]}` : ''}`;
      const vol = rule.name === '遺札' ? `v${CN[m[1]]}-` : '';
      for (const target of rule.targets(m, flat)) rows.push({ work: w.id, target, locator: vol + locator, rule: rule.name });
    }
    // 寬鬆命中：書名之後 30 字內出現「頁」或「第…頁」，卻不在上面抽到的位置
    for (const t of flat.matchAll(rule.title)) {
      if (covered.has(t.index)) continue;
      const after = flat.slice(t.index, t.index + 40);
      if (!/(頁|页)\d|第\d+(頁|页)/.test(after)) continue;
      const key = after.slice(0, 30);
      if (exceptions.some((e) => e.work === w.id && key.includes(e.contains))) continue;
      problems.push(`${w.id}：提到${rule.name}且附近有頁碼，抽不出：「${key}」（改規則，或登進 extract-exceptions.tsv）`);
    }
  }
}
if (!textsRead) problems.push('一篇全文都沒讀到，這支什麼都沒看');
const seen = new Map();
for (const r of rows) {
  const k = `${r.work}\t${r.target}\t${r.locator}`;
  seen.set(k, { ...r, count: (seen.get(k)?.count || 0) + 1 });
}
const out = [...seen.values()].sort((a, b) => (a.work + a.target + a.locator).localeCompare(b.work + b.target + b.locator));
const body = out.map((r) => JSON.stringify(r)).join('\n') + '\n';
const summary = `抽取：讀 ${textsRead}/${works.length} 篇全文，引用 ${out.length} 列（${out.reduce((n, r) => n + r.count, 0)} 處）`;
if (CHECK) {
  if (!fs.existsSync(OUT) || fs.readFileSync(OUT, 'utf8') !== body) problems.push(`產物過期：${path.relative(ROOT, OUT)}（跑 node engineering/scripts/extract-bibliography-citations.mjs）`);
} else if (!problems.length) {
  fs.mkdirSync(path.dirname(OUT), { recursive: true });
  fs.writeFileSync(OUT, body);
}
if (problems.length) {
  console.error(`${summary}\n引用抽取不通過，${problems.length} 項：\n- ${problems.join('\n- ')}`);
  process.exit(1);
}
console.log(summary);
