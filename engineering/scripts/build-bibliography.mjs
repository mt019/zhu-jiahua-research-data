#!/usr/bin/env node
// 朱家驊書目：彙整母本、投影條目、統一引用表、公開投影；--check 只比對不寫檔。
// 契約與檢查清單：docs/bibliography.md。
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import OpenCC from 'opencc-js';

// BIB_ROOT 只供 test-bibliography.mjs 在暫存複本上跑。
const ROOT = process.env.BIB_ROOT || path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const M = path.join(ROOT, 'data/materials/bibliography');
const OUT_DERIVED = path.join(ROOT, 'data/derived/bibliography');
const OUT_PUBLIC = path.join(ROOT, 'data/processed/bibliography');
const CITING_WORKS = path.join(ROOT, 'data/derived/archive-usage/citing-works.json');
const CHECK = process.argv.includes('--check');
const SCHEMA_VERSION = 1;
const IMH_BASE = 'https://archivesonline.mh.sinica.edu.tw';

const toHant = OpenCC.Converter({ from: 'cn', to: 'tw' });
const cornerQuotes = (s) => s.replace(/“/g, '「').replace(/”/g, '」').replace(/‘/g, '『').replace(/’/g, '』');
const hant = (s) => (s ? cornerQuotes(toHant(String(s))) : s);

const problems = [];
const report = (msg) => problems.push(msg);
const rel = (p) => path.relative(ROOT, p);
const readJson = (p) => JSON.parse(fs.readFileSync(p, 'utf8'));
const readTsv = (p) => {
  const lines = fs.readFileSync(p, 'utf8').split('\n').filter((l) => l && !l.startsWith('#'));
  const head = lines.shift().split('\t');
  return lines.map((l) => Object.fromEntries(l.split('\t').map((v, i) => [head[i], v])));
};
const dump = (o) => JSON.stringify(o, null, 1) + '\n';
// 大清單一筆一行：檔小、git diff 仍逐筆可讀。
const dumpLines = (o, key) => {
  const { [key]: rows, ...head } = o;
  const h = JSON.stringify(head);
  return `${h.slice(0, -1)},"${key}":[\n${rows.map((r) => JSON.stringify(r)).join(',\n')}\n]}\n`;
};

const LAYERS = { primary: ['著作', '檔案', '函電', '報刊', '書外文獻'], secondary: ['期刊論文', '專書', '專書論文', '學位論文', '回憶', '年譜'] };
const TYPES = new Set(['book', 'chapter', 'article-journal', 'article-newspaper', 'article-magazine', 'periodical', 'thesis', 'manuscript', 'collection', 'report', 'webpage', 'speech', 'personal_communication', 'legislation']);
const READ = new Set(['fulltext', 'abstract', 'biblio']);
const PRIVATE = ['x-localText', 'x-foundBy', 'x-privateNote', 'x-noIdReason', 'x-archiveUsage', 'snippet'];
const BKSY_TAKE = new Set(['講話', '題辭', '書信', '文章', '文藝作品']);

// ---------- 被引對象 ----------
const schemes = readJson(path.join(M, 'id-schemes.json')).schemes;
const units = new Map(); // prefix -> Map(id -> row)
let bksyRecords = new Map();
let bksyGenre = new Map();
let bksyRun = '';
for (const s of schemes) {
  const file = path.join(ROOT, s.file);
  const map = new Map();
  if (s.format === 'self') { units.set(s.prefix, map); continue; }
  if (!fs.existsSync(file)) { report(`id-schemes：${s.prefix} 的主檔不存在：${s.file}`); units.set(s.prefix, map); continue; }
  let rows;
  if (s.format === 'jsonl') rows = fs.readFileSync(file, 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l));
  else if (s.format === 'tsv') rows = readTsv(file);
  else if (s.format === 'json') rows = s.path.split('.').reduce((o, k) => o?.[k], readJson(file)) ?? [];
  else if (s.format === 'bksy-latest') {
    const latest = readJson(file);
    bksyRun = latest.run;
    const runDir = path.join(path.dirname(file), latest.run);
    rows = readJson(path.join(runDir, 'index.json')).records;
    const cl = readJson(path.join(runDir, 'classification/latest.json'));
    const cls = readJson(path.join(ROOT, cl.path, 'classification.json'));
    const clsRows = Array.isArray(cls) ? cls : Object.values(cls).find(Array.isArray);
    bksyGenre = new Map(clsRows.map((r) => [r.id, { group: r.genre_group, type: r.genre_type }]));
  }
  for (const r of rows) map.set(String(r[s.idField]), r);
  if (!map.size) report(`id-schemes：${s.prefix} 的主檔讀到 0 筆`);
  units.set(s.prefix, map);
  if (s.prefix === 'bksy') bksyRecords = map;
}

// ---------- 母本 ----------
const works = [];
const workDir = path.join(M, 'works');
for (const f of fs.readdirSync(workDir).filter((f) => f.endsWith('.json')).sort()) {
  const w = readJson(path.join(workDir, f));
  if (w.id !== f.replace(/\.json$/, '')) report(`條目 ${f}：檔名與 id ${w.id} 不同`);
  works.push(w);
}
if (!works.length) report('書目母本讀到 0 筆，這支什麼都沒看');
// 母本若落在 .gitignore 的排除範圍，提交時不會有任何提示（2026-12-14 第一次提交即漏掉整個目錄）。
if (!process.env.BIB_ROOT || process.env.BIB_TEST_GITIGNORE) {
  const probe = process.env.BIB_TEST_GITIGNORE || path.join(M, 'id-schemes.json');
  const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
  const r = spawnSync('git', ['check-ignore', '-q', '--no-index', probe], { cwd: repo });
  if (r.status === 0) report(`書目母本被 .gitignore 排除，不會進版控：${rel(probe)}`);
}

// 投影：書外文獻刊物
for (const s of units.get('src').values()) {
  works.push({
    id: s.id, type: 'periodical', title: s.title, ...(s.issue ? { issue: s.issue } : {}),
    ...(s.volume ? { volume: String(s.volume) } : {}), ...(s.number ? { number: String(s.number) } : {}),
    ...(s.bookPages ? { page: String(s.bookPages) } : {}),
    issued: s.dateIso ? { 'date-parts': [s.dateIso.split('-').map(Number)] } : { literal: '年份未詳' },
    language: s.language || 'zh-Hant', 'x-layer': 'primary', 'x-kind': '書外文獻',
    'x-readstatus': 'fulltext', 'x-units': ['zjr'], 'x-projected': 'sources.json',
  });
}
// 投影：全國報刊索引逐筆收錄者
const decisions = new Map();
const decFile = path.join(M, 'bksy-decisions.tsv');
if (fs.existsSync(decFile)) for (const r of readTsv(decFile)) decisions.set(r.id, r);
for (const [id, d] of decisions) if (!bksyRecords.has(id)) report(`bksy-decisions：${id} 不在最新批 ${bksyRun}`);
// 已取全文的報刊索引紀錄（bib-import-bksy-fetched.py 自各處 bksy-records.json 匯入）
const fetched = new Map();
const fetchedFile = path.join(M, 'bksy-fetched.tsv');
if (fs.existsSync(fetchedFile)) for (const r of readTsv(fetchedFile)) fetched.set(r.id, r);
const holdingsSha = new Map();
const holdDir = path.join(ROOT, 'data/materials/holdings');
if (fs.existsSync(holdDir)) for (const f of fs.readdirSync(holdDir).filter((f) => f.endsWith('.json'))) {
  const h = readJson(path.join(holdDir, f));
  if (h.sha256) holdingsSha.set(h.sha256, h.sourceId);
}
// 原件目錄裡的 bksy-records.json 不進版控；本機有時核對是否都已匯入。
const rawDir = path.join(ROOT, 'data/raw');
const findRecords = (dir) => fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
  const p = path.join(dir, e.name);
  if (e.isDirectory() && !e.isSymbolicLink()) return findRecords(p);
  return e.name === 'bksy-records.json' ? [p] : [];
});
if (fs.existsSync(rawDir)) for (const f of findRecords(rawDir)) {
  const recs = readJson(f);
  for (const r of (Array.isArray(recs) ? recs : Object.values(recs).find(Array.isArray) || [])) {
    if (!fetched.has(r.id)) report(`報刊索引取件未匯入 bksy-fetched.tsv：${r.id}（${rel(f)}；跑 bib-import-bksy-fetched.py）`);
  }
}
const fetchedEntry = (id, f) => {
  const src = holdingsSha.get(f.sha256);
  return {
    'x-localText': f.localText, 'x-readstatus': 'fulltext',
    ...(src ? { 'x-status': 'merged', 'x-mergedInto': src } : {}),
  };
};
for (const [id, r] of bksyRecords) {
  const g = bksyGenre.get(id);
  const dec = decisions.get(id);
  const f = fetched.get(id);
  const take = f || (dec ? dec.take === 'yes' : g && BKSY_TAKE.has(g.group));
  if (!take) continue;
  const authors = [r.author1, r.author2, r.author3].filter(Boolean).map((a) => ({ literal: hant(a) }));
  works.push({
    id: `bksy-${id}`, type: 'article-newspaper', title: hant(r.title), 'x-titleOrig': r.title,
    ...(authors.length ? { author: authors } : {}), 'container-title': hant(r.publication),
    ...(r.volume ? { volume: String(r.volume) } : {}), ...(r.issue ? { issue: String(r.issue) } : {}),
    ...(r.pages ? { page: String(r.pages) } : {}),
    issued: r.year ? { 'date-parts': [[Number(r.year)]] } : { literal: '年份未詳' },
    genre: dec?.genre || g?.type || g?.group, language: 'zh-Hant', 'x-script': 'hans-index',
    'x-layer': 'primary', 'x-kind': '報刊', 'x-readstatus': 'biblio', 'x-bksy': id, 'x-projected': 'bksy',
    ...(f ? fetchedEntry(id, f) : {}),
  });
}
// 已取全文而不在朱家驊作者檢索裡的報刊（他人所撰、同時期報導）
for (const [id, f] of fetched) {
  if (bksyRecords.has(id)) continue;
  const vi = f.volume_issue || '';
  works.push({
    id: `bksy-${id}`, type: 'article-newspaper', title: hant(f.title), ...(hant(f.title) !== f.title ? { 'x-titleOrig': f.title } : {}),
    ...(f.author ? { author: f.author.split(/[;；,，]/).filter(Boolean).map((a) => ({ literal: hant(a.trim()) })) } : {}),
    'container-title': hant(f.publication), ...(vi ? { 'collection-number': vi } : {}), ...(f.pages ? { page: f.pages } : {}),
    issued: f.year ? { 'date-parts': [[Number(f.year)]] } : { literal: '年份未詳' },
    language: 'zh-Hant', 'x-script': 'hans-index', 'x-layer': 'primary', 'x-kind': '報刊',
    'x-bksy': id, 'x-projected': 'bksy-fetched', ...fetchedEntry(id, f),
  });
}

// ---------- 條目檢查 ----------
const byId = new Map();
for (const w of works) {
  if (byId.has(w.id)) report(`條目 ${w.id}：id 重複`);
  byId.set(w.id, w);
  units.get('work').set(w.id, w);
  if (!/^[A-Za-z0-9-]+$/.test(w.id)) report(`條目 ${w.id}：id 只能用拉丁字母、數字、連字號`);
  for (const k of ['type', 'title', 'issued', 'language', 'x-layer', 'x-kind', 'x-readstatus']) if (!w[k]) report(`條目 ${w.id}：缺 ${k}`);
  if (w.type && !TYPES.has(w.type)) report(`條目 ${w.id}：type ${w.type} 不是本倉採用的 CSL 類型`);
  if (w['x-layer'] && !LAYERS[w['x-layer']]?.includes(w['x-kind'])) report(`條目 ${w.id}：x-kind ${w['x-kind']} 與 x-layer ${w['x-layer']} 不合`);
  if (w['x-readstatus'] && !READ.has(w['x-readstatus'])) report(`條目 ${w.id}：x-readstatus ${w['x-readstatus']} 不在 fulltext／abstract／biblio`);
  if (w['x-readstatus'] === 'fulltext' && w['x-projected'] !== 'sources.json') {
    if (!w['x-localText']) report(`條目 ${w.id}：fulltext 而沒有 x-localText`);
    else if (!fs.existsSync(path.join(ROOT, w['x-localText']))) report(`條目 ${w.id}：本機全文不存在：${w['x-localText']}`);
  }
  for (const k of ['x-mergedInto', 'x-replacedBy']) if (w[k] && !works.some((o) => o.id === w[k])) report(`條目 ${w.id} 指向不存在的 ${w[k]}（${k}）`);
  for (const x of [].concat(w['x-sameAs'] || [])) if (!works.some((o) => o.id === x)) report(`條目 ${w.id} 指向不存在的 ${x}（x-sameAs）`);
  if (w['x-relation'] && !works.some((o) => o.id === w['x-relation'].target)) report(`條目 ${w.id} 指向不存在的 ${w['x-relation'].target}（x-relation）`);
  for (const p of w['x-units'] || []) if (!units.has(p)) report(`條目 ${w.id}：x-units 的前綴 ${p} 未登記在 id-schemes.json`);
}

// ---------- 排序鍵 ----------
const strokes = new Map();
const strokeFile = path.join(M, 'strokes.tsv');
if (fs.existsSync(strokeFile)) for (const l of fs.readFileSync(strokeFile, 'utf8').split('\n')) {
  if (l && !l.startsWith('#')) { const [c, n] = l.split('\t'); strokes.set(c, Number(n)); }
}
const missingStroke = new Set();
const nameOf = (w) => {
  const p = (w.author || w.editor || [])[0];
  return p ? (p.literal || [p.family, p.given].filter(Boolean).join(' ')) : w.title;
};
const yearOf = (w) => w.issued?.['date-parts']?.[0]?.[0] ?? 9999;
const sortKey = (w) => {
  const name = nameOf(w);
  const cjk = [...name].filter((c) => c >= '㐀' && c <= '鿿');
  if (!cjk.length) return `1-${name.toLowerCase()}-${yearOf(w)}`;
  const parts = cjk.map((c) => {
    if (!strokes.has(c)) { missingStroke.add(c); return '99'; }
    return String(strokes.get(c)).padStart(2, '0') + c.codePointAt(0).toString(16).padStart(5, '0');
  });
  return `0-${parts.join('')}-${yearOf(w)}`;
};
for (const w of works) w['x-sortKey'] = sortKey(w);
if (missingStroke.size) report(`筆畫表缺字：${[...missingStroke].sort().join('')}（跑 bib-strokes.py --from-check）`);
works.sort((a, b) => (a['x-sortKey'] < b['x-sortKey'] ? -1 : a['x-sortKey'] > b['x-sortKey'] ? 1 : a.id.localeCompare(b.id)));

// ---------- 引用表 ----------
const citations = [];
const archiveCites = fs.readFileSync(path.join(ROOT, 'data/derived/archive-usage/citations.jsonl'), 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l));
// 同一論著在不同注引同一冊同一件，抽出來的列除 snippet 外相同；併成一列，count 記次數。
const archiveRows = new Map();
for (const c of archiveCites) {
  const row = {
    work: c.work, target: `arc:${c.id || '301'}`, targetKind: 'unit', locator: c.locator || '',
    item: c.item || '', date: c.date || '', printedId: c.printedId || '', printedOld: c.printedOld || '', how: c.how,
  };
  const k = JSON.stringify(row);
  if (archiveRows.has(k)) archiveRows.get(k).count += 1;
  else archiveRows.set(k, { ...row, count: 1 });
}
citations.push(...archiveRows.values());
// 第二期：extract-bibliography-citations.mjs 從論著全文抽出的言論集、遺札、年譜引用
const extractedFile = path.join(ROOT, 'data/derived/bibliography/citations-extracted.jsonl');
if (fs.existsSync(extractedFile)) for (const l of fs.readFileSync(extractedFile, 'utf8').split('\n').filter(Boolean)) {
  const r = JSON.parse(l);
  citations.push({
    work: r.work, target: r.target, targetKind: r.target.startsWith('work:') ? 'work' : 'unit', locator: r.locator,
    item: '', date: '', printedId: '', printedOld: '', how: 'extract', count: r.count,
  });
}
const manualFile = path.join(M, 'citations-manual.tsv');
if (fs.existsSync(manualFile)) for (const r of readTsv(manualFile)) {
  citations.push({
    work: r.work, target: r.target, targetKind: r.target.startsWith('work:') ? 'work' : 'unit', locator: r.locator || '',
    item: r.item || '', date: r.date || '', printedId: '', printedOld: '', how: 'manual', count: 1,
  });
}
if (!citations.length) report('引用表讀到 0 筆，這支什麼都沒看');
// 固定排序，產物不隨 citations.jsonl 的列序改變。
const ck = (c) => [c.work, c.target, c.item, c.date, c.locator, c.printedId, c.printedOld, c.how].join('\u0001');
citations.sort((a, b) => (ck(a) < ck(b) ? -1 : ck(a) > ck(b) ? 1 : 0));
const resolve = (t) => {
  const i = t.indexOf(':');
  const map = units.get(t.slice(0, i));
  return map ? map.get(t.slice(i + 1)) : undefined;
};
const seen = new Set();
for (const c of citations) {
  if (!byId.has(c.work)) report(`引用 ${c.work} → ${c.target}：引用者不在母本`);
  if (!resolve(c.target)) report(`引用 ${c.work} → ${c.target} 解不到`);
  const tw = c.targetKind === 'work' ? byId.get(c.target.slice(5)) : null;
  if (tw && tw['x-status'] && tw['x-status'] !== 'active') report(`條目 ${tw.id} 已撤（${tw['x-status']}），仍被 ${c.work} 引`);
  const key = JSON.stringify(c);
  if (seen.has(key)) report(`引用表有重複列：${c.work} → ${c.target} ${c.item}`);
  seen.add(key);
}

// ---------- 已取件未登記 ----------
// 檔名在 macOS 上可能是 NFD，條目裡寫的是 NFC；比對前一律正規化。
const nfc = (p) => p.normalize('NFC');
const covered = works.map((w) => w['x-localText']).filter(Boolean).map((p) => nfc(p).replace(/(\.(ocr|norm))?\.(txt|pdf)$/, ''));
const exFile = path.join(M, 'unregistered-ok.tsv');
const exceptions = fs.existsSync(exFile) ? readTsv(exFile).map((r) => r.path) : [];
const stem = (p) => p.replace(/(\.(ocr|norm))?\.(txt|pdf|meta\.json)$/, '');
// 一個路徑算已登記：條目的 x-localText 就是它（不計副檔名）、在條目所指的目錄裡，
// 或它是目錄而有條目指進來；例外表同此。
const isCovered = (raw) => {
  const p = nfc(raw).replace(/\/$/, '');
  const hit = (c) => stem(p) === c || p.startsWith(c + '/') || c.startsWith(p + '/');
  return covered.some(hit) || exceptions.map(nfc).some((e) => p === e || p.startsWith(e + '/'));
};
const unregistered = [];
const walk = (dir) => {
  for (const e of fs.readdirSync(path.join(ROOT, dir), { withFileTypes: true })) {
    const p = `${dir}/${e.name}`;
    if (e.isDirectory()) { walk(p); continue; }
    if (/\.pdf$/.test(e.name) && !isCovered(p)) unregistered.push(p);
  }
};
for (const d of ['data/raw/articles']) if (fs.existsSync(path.join(ROOT, d))) walk(d);
const booksDir = path.join(ROOT, 'data/raw/books');
if (fs.existsSync(booksDir)) for (const e of fs.readdirSync(booksDir, { withFileTypes: true })) {
  if (e.isDirectory() && !isCovered(`data/raw/books/${e.name}`)) unregistered.push(`data/raw/books/${e.name}/`);
}
if (unregistered.length) {
  const byDir = new Map();
  for (const p of unregistered) { const d = path.dirname(p.replace(/\/$/, '')); byDir.set(d, [...(byDir.get(d) || []), path.basename(p)]); }
  report(`已取件未登記 ${unregistered.length} 件（登進 works/ 或列入 unregistered-ok.tsv）：\n    ${[...byDir].map(([d, fs_]) => `${d}/（${fs_.length}）：${fs_.join('、')}`).join('\n    ')}`);
}

// ---------- citing-works.json（archive-usage 的輸入）由母本產生 ----------
const chicago = (w) => {
  const who = (w.author || w.editor || []).map((p) => p.literal || [p.given, p.family].filter(Boolean).join(' ')).join('、');
  const y = w.issued?.['date-parts']?.[0];
  const when = y ? (y[1] ? `${y[0]} 年 ${y[1]} 月` : `${y[0]}`) : '';
  if (w.type === 'article-journal') return `${who}〈${w.title}〉，《${w['container-title'] || ''}》${w.volume ? `第 ${w.volume} 卷` : ''}${w.issue ? `第 ${w.issue} 期` : ''}${when ? `（${when}）` : ''}${w.page ? `，頁 ${w.page}` : ''}`;
  if (w.type === 'thesis') return `${who}〈${w.title}〉（${[w.publisher, w.genre, y?.[0]].filter(Boolean).join(' ')}）`;
  return `${who}《${w.title}》（${[w['publisher-place'], w.publisher].filter(Boolean).join('：')}${y ? `，${y[0]}` : ''}）`;
};
const archiveWorks = works.filter((w) => w['x-archiveUsage']);
if (!archiveWorks.length) report('母本沒有任何 x-archiveUsage 條目，citing-works.json 不能產生');
const citingWorksOut = {
  about: '朱家驊檔引用盤點所登記的論著；由 build-bibliography.mjs 自 data/materials/bibliography/works/ 產生，勿手改',
  works: archiveWorks.sort((a, b) => a.id.localeCompare(b.id)).map((w) => ({
    id: w.id, cite: chicago(w), text: w['x-localText'], foundBy: w['x-foundBy'] || '',
    ...(w['x-noIdReason'] ? { noIdReason: w['x-noIdReason'] } : {}),
  })),
};

// ---------- 公開投影 ----------
const publicWork = (w) => (process.env.BIB_TEST_LEAK ? { ...w } : Object.fromEntries(Object.entries(w).filter(([k]) => !PRIVATE.includes(k))));
const citedBy = new Map();
const cites = new Map();
for (const c of citations) {
  const ownerWork = c.targetKind === 'work' ? c.target.slice(5)
    : schemes.find((s) => s.prefix === c.target.split(':')[0])?.work
      || (c.target.startsWith('zjr:') ? resolve(c.target)?.sourceId : c.target.startsWith('src:') ? c.target.slice(4) : undefined);
  if (ownerWork) { if (!citedBy.has(ownerWork)) citedBy.set(ownerWork, new Set()); citedBy.get(ownerWork).add(c.work); }
  cites.set(c.work, (cites.get(c.work) || 0) + c.count);
}
const registeredCiting = new Set(citations.map((c) => c.work)).size;
// 「所登記 N 種論著中未見引用」只對做過引用抽取的對象成立：全宗 301（archive-usage）、言論集、遺札、
// 胡頌平《朱家驊年譜》（extract-bibliography-citations.mjs 的三條規則）。其餘條目沒抽過，前端不下這句。
const CHECKED = new Set(['zhu-jiahua-archive-301', 'zhu-jiahua-speeches-1977', 'fu-sinian-yizha-2011', 'hu-songping-1969']);
for (const id of CHECKED) if (!byId.has(id)) report(`citationChecked 名單的 ${id} 不在母本`);
const publicWorks = works.filter((w) => !w['x-status'] || w['x-status'] === 'active');
const indexOut = {
  schemaVersion: SCHEMA_VERSION,
  registeredCitingWorks: registeredCiting,
  counts: {
    works: publicWorks.length,
    primary: publicWorks.filter((w) => w['x-layer'] === 'primary').length,
    secondary: publicWorks.filter((w) => w['x-layer'] === 'secondary').length,
    citations: citations.reduce((n, c) => n + c.count, 0),
  },
  works: publicWorks.map((w) => ({
    ...publicWork(w),
    citationChecked: CHECKED.has(w.id),
    citedBy: [...(citedBy.get(w.id) || [])].sort(),
    citationCount: cites.get(w.id) || 0,
  })),
};
const titleOf = (t) => {
  const r = resolve(t);
  return r ? (r.title || r.heading || '') : '';
};
const citationsOut = {
  schemaVersion: SCHEMA_VERSION,
  citations: citations.map((c) => ({ ...c, targetTitle: titleOf(c.target) })),
};
// 全宗 301 冊目錄（依系列分層）
const catalog = [...units.get('arc').values()];
const oldIds = new Map(readTsv(path.join(ROOT, 'data/derived/archive-usage/old-ids-301.tsv')).map((r) => [r.id, r]));
const volCites = new Map();
for (const c of citations) if (c.target.startsWith('arc:')) {
  const id = c.target.slice(4);
  if (!volCites.has(id)) volCites.set(id, new Map());
  const m = volCites.get(id);
  m.set(c.work, (m.get(c.work) || 0) + c.count);
}
const fond = catalog.find((r) => r.level === '全宗');
// 冊頁用：被引的件（件名、日期、論著、次數），以及冊名裡的人名對人物權威檔（人才人事系列多以人名為冊名）。
const volItems = new Map();
for (const c of citations) if (c.target.startsWith('arc:') && c.target !== 'arc:301') {
  const id = c.target.slice(4);
  if (!volItems.has(id)) volItems.set(id, []);
  volItems.get(id).push({ work: c.work, item: c.item, date: c.date, printedId: c.printedId, count: c.count });
}
const personByName = new Map();
const personsFile = path.join(ROOT, 'data/materials/register/persons.tsv');
if (fs.existsSync(personsFile)) for (const r of readTsv(personsFile)) if (r.name && r.id) personByName.set(r.name, r.id);
const formsFile = path.join(ROOT, 'data/materials/register/person-names.tsv');
if (fs.existsSync(formsFile)) for (const r of readTsv(formsFile)) {
  if (r.form && r.form.length >= 2 && !r.ambiguous && !personByName.has(r.form)) personByName.set(r.form, r.person_id);
}
// 每人的稱呼取人物權威檔 person-names.tsv 的全部形式（本名、字號、別名、職務稱謂），與函電檢索的 persons.forms 同源；
// 冊檢索以此比對，故檢索「汪精衛」「精衛」可找到冊名只寫「汪兆銘」的冊。單字形式不收。
// 限定函號（scope）的敬稱、稱號（汪先生、汪公、汪逆）只在那幾函指此人，不收；本名、字號、異名、外文名、譯名照收。
const NAME_TYPES = new Set(['本名', '字', '號', '別名', '異名', '異寫', '外文名', '譯名']);
const formsOf = new Map();
if (fs.existsSync(formsFile)) for (const r of readTsv(formsFile)) {
  if (!r.person_id || !r.form || r.form.length < 2) continue;
  if (r.scope && !NAME_TYPES.has(r.type)) continue;
  if (!formsOf.has(r.person_id)) formsOf.set(r.person_id, []);
  if (!formsOf.get(r.person_id).includes(r.form)) formsOf.get(r.person_id).push(r.form);
}
const mainName = new Map();
if (fs.existsSync(personsFile)) for (const r of readTsv(personsFile)) if (r.id && r.name) mainName.set(r.id, r.name);
const personForms = (id) => {
  const fs_ = formsOf.get(id) ?? [];
  const main = mainName.get(id);
  return [...(main && main.length >= 2 ? [main] : []), ...fs_.filter((f) => f !== main)];
};
const personsIn = (title) => title.split(/[、，,]/).map((t) => t.replace(/[（(].*?[)）]/g, '').trim())
  .map((n) => (personByName.has(n) ? { name: n, id: personByName.get(n), forms: personForms(personByName.get(n)) } : null)).filter(Boolean);
const archiveOut = {
  schemaVersion: SCHEMA_VERSION,
  fond: { id: fond?.id, title: fond?.title, url: fond ? IMH_BASE + fond.detail : '', citedBy: Object.fromEntries(volCites.get('301') || []) },
  series: catalog.filter((r) => r.level === '系列').map((s) => {
    const vols = catalog.filter((v) => v.level === '冊' && v.id.startsWith(s.id + '-'));
    return {
      id: s.id, title: s.title, url: IMH_BASE + s.detail, volumeCount: vols.length,
      volumes: vols.map((v) => ({
        id: v.id, title: v.title, dateStart: v.dateStart || '', dateEnd: v.dateEnd || '',
        oldId: oldIds.get(v.id)?.oldId || '', pages: Number(oldIds.get(v.id)?.pages) || null,
        access: v.access || '', url: IMH_BASE + v.detail,
        citedBy: Object.fromEntries(volCites.get(v.id) || []),
        citedItems: volItems.get(v.id) || [],
        persons: personsIn(v.title),
      })),
    };
  }),
};
const volTotal = archiveOut.series.reduce((n, s) => n + s.volumes.length, 0);
if (volTotal !== catalog.filter((r) => r.level === '冊').length) report(`冊目錄依系列分層後 ${volTotal} 冊，目錄 ${catalog.filter((r) => r.level === '冊').length} 冊，有冊沒有歸到系列`);
// 全國報刊索引所收公文清單（按需載入）
const official = [];
for (const [id, r] of bksyRecords) {
  const g = bksyGenre.get(id);
  if (g?.group !== '公文' || decisions.get(id)?.take === 'yes' || fetched.has(id)) continue;
  official.push({ id, title: hant(r.title), ...(hant(r.title) !== r.title ? { titleOrig: r.title } : {}), publication: hant(r.publication), year: r.year || '', volume: r.volume || '', issue: r.issue || '', pages: r.pages || '', genre: g.type });
}
if (!official.length) report('全國報刊索引公文清單 0 筆，這支什麼都沒看');
const officialOut = { schemaVersion: SCHEMA_VERSION, run: bksyRun, note: '依篇名初判為公文者；篇名由索引的簡體轉正體，原題見 titleOrig', items: official };

// 公開投影不得帶不公開欄
for (const [name, obj] of [['index', indexOut], ['citations', citationsOut]]) {
  const s = JSON.stringify(obj);
  for (const k of PRIVATE) if (s.includes(`"${k}"`)) report(`公開投影 ${name}.json 帶了不公開欄 ${k}`);
}

// ---------- 寫出或比對 ----------
const outputs = [
  [path.join(OUT_DERIVED, 'works.json'), dump({ schemaVersion: SCHEMA_VERSION, works })],
  [path.join(OUT_DERIVED, 'citations.json'), dump({ schemaVersion: SCHEMA_VERSION, citations })],
  [CITING_WORKS, dump(citingWorksOut)],
  [path.join(OUT_PUBLIC, 'index.json'), dump(indexOut)],
  [path.join(OUT_PUBLIC, 'citations.json'), dump(citationsOut)],
  [path.join(OUT_PUBLIC, 'archive-301.json'), dump(archiveOut)],
  [path.join(OUT_PUBLIC, 'bksy-official.json'), dumpLines(officialOut, 'items')],
];
const citeTotal = citations.reduce((n, c) => n + c.count, 0);
const summary = `書目：${works.length} 條（一手 ${indexOut.counts.primary}、二手 ${indexOut.counts.secondary}），引用 ${citeTotal} 處（${citations.length} 列），全宗 301 ${archiveOut.series.length} 系列 ${volTotal} 冊，報刊索引公文 ${official.length} 筆`;
if (CHECK) {
  for (const [p, body] of outputs) {
    if (!fs.existsSync(p)) report(`產物不存在：${rel(p)}（跑 npm run build:bibliography）`);
    else if (fs.readFileSync(p, 'utf8') !== body) report(`產物過期：${rel(p)}（跑 npm run build:bibliography）`);
  }
} else if (!problems.length) {
  for (const [p, body] of outputs) { fs.mkdirSync(path.dirname(p), { recursive: true }); fs.writeFileSync(p, body); }
}
if (problems.length) {
  console.error(`${summary}\n書目檢查不通過，${problems.length} 項：\n- ${problems.join('\n- ')}`);
  process.exit(1);
}
console.log(summary);
