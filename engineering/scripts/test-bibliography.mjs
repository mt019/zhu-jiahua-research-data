#!/usr/bin/env node
// build-bibliography.mjs 的負向測試：在暫存複本上逐項造一種錯，--check 都要報出對應訊息。
// 大檔（目錄、報刊索引）以符號連結共用，只複製會被改動的小檔。
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const BUILD = path.join(ROOT, 'engineering/scripts/build-bibliography.mjs');
const COPY = [
  'data/materials/bibliography',
  'data/derived/archive-usage/citations.jsonl',
  'data/derived/archive-usage/citing-works.json',
  'data/derived/archive-usage/old-ids-301.tsv',
  'data/derived/bibliography',
  'data/processed/bibliography',
];
const LINK = [
  'data/derived/archive-usage/catalog-301.jsonl',
  'data/derived/toc_index.json',
  'data/derived/related_index.json',
  'data/derived/sources.json',
  'data/materials/fu-sinian-yizha/letters.tsv',
  'data/derived/bksy-author-zhu-jiahua',
  'data/raw',
  'data/materials/speeches',
  'data/materials/holdings',
  'data/materials/register',
  'node_modules',
];

function sandbox() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'bib-test-'));
  for (const p of COPY) {
    if (fs.existsSync(path.join(ROOT, p))) fs.cpSync(path.join(ROOT, p), path.join(dir, p), { recursive: true });
  }
  for (const p of LINK) {
    fs.mkdirSync(path.dirname(path.join(dir, p)), { recursive: true });
    fs.symlinkSync(path.join(ROOT, p), path.join(dir, p));
  }
  return dir;
}

function check(dir, env = {}) {
  try {
    execFileSync('node', [BUILD, '--check'], { env: { ...process.env, BIB_ROOT: dir, ...env }, stdio: 'pipe', encoding: 'utf8' });
    return '';
  } catch (e) {
    return (e.stdout || '') + (e.stderr || '');
  }
}

const W = 'data/materials/bibliography/works';
const readWork = (dir, id) => JSON.parse(fs.readFileSync(path.join(dir, W, `${id}.json`), 'utf8'));
const writeWork = (dir, w, file = w.id) => fs.writeFileSync(path.join(dir, W, `${file}.json`), JSON.stringify(w, null, 1));
const manual = (dir, rows) => fs.writeFileSync(path.join(dir, 'data/materials/bibliography/citations-manual.tsv'),
  ['work\ttarget\tlocator\titem\tdate', ...rows].join('\n') + '\n');
const SAMPLE = 'zhu-jiahua-speeches-1977';

const cases = [
  ['母本 0 筆', '讀到 0 筆', (d) => { for (const f of fs.readdirSync(path.join(d, W))) fs.unlinkSync(path.join(d, W, f)); }],
  ['檔名與 id 不同', '檔名與 id', (d) => writeWork(d, { ...readWork(d, SAMPLE) }, 'renamed-file')],
  ['必填欄缺漏', '缺 x-readstatus', (d) => { const w = readWork(d, SAMPLE); delete w['x-readstatus']; writeWork(d, w); }],
  ['類別與層不合', '不合', (d) => writeWork(d, { ...readWork(d, SAMPLE), 'x-kind': '回憶' })],
  ['fulltext 而本機全文不存在', '本機全文不存在', (d) => writeWork(d, { ...readWork(d, SAMPLE), 'x-localText': 'data/raw/不存在.txt' })],
  ['指向不存在的條目', '指向不存在的', (d) => writeWork(d, { ...readWork(d, SAMPLE), 'x-mergedInto': 'ghost-2099' })],
  ['引用對象解不到', '解不到', (d) => manual(d, [`${SAMPLE}\tzjh:ZJH-999\t\t\t`])],
  ['引用者不在母本', '引用者不在母本', (d) => manual(d, ['ghost-2099\tzjh:ZJH-001\t\t\t'])],
  ['已撤條目仍被引', '已撤', (d) => {
    writeWork(d, { ...readWork(d, 'fu-sinian-archive-ihp'), 'x-status': 'withdrawn' });
    manual(d, [`${SAMPLE}\twork:fu-sinian-archive-ihp\t\t\t`]);
  }],
  ['重複的人工引用', '重複列', (d) => manual(d, [`${SAMPLE}\tzjh:ZJH-001\tp1\t\t`, `${SAMPLE}\tzjh:ZJH-001\tp1\t\t`])],
  ['citing-works.json 被手改', '產物過期：data/derived/archive-usage/citing-works.json', (d) => {
    const p = path.join(d, 'data/derived/archive-usage/citing-works.json');
    const j = JSON.parse(fs.readFileSync(p, 'utf8'));
    j.works[0].foundBy = '手改';
    fs.writeFileSync(p, JSON.stringify(j, null, 1) + '\n');
  }],
  ['筆畫表缺字', '筆畫表缺字', (d) => writeWork(d, { ...readWork(d, SAMPLE), editor: [{ literal: '𠀋測' }] })],
  ['已取件未登記', '已取件未登記', (d) => {
    const ex = path.join(d, 'data/materials/bibliography/unregistered-ok.tsv');
    if (fs.existsSync(ex)) fs.writeFileSync(ex, 'path\treason\n');
    for (const f of fs.readdirSync(path.join(d, W))) {
      const w = JSON.parse(fs.readFileSync(path.join(d, W, f), 'utf8'));
      if (w['x-localText']?.startsWith('data/raw/articles/reminiscences-biolit')) fs.unlinkSync(path.join(d, W, f));
    }
  }],
  ['報刊索引判定的 id 不在最新批', '不在最新批', (d) => fs.writeFileSync(path.join(d, 'data/materials/bibliography/bksy-decisions.tsv'),
    'id\ttake\tgenre\tnote\n00000000000000000000000000000000\tyes\t\t測試\n')],
  ['公開投影帶不公開欄', '帶了不公開欄', () => {}, { BIB_TEST_LEAK: '1' }],
  ['母本被 .gitignore 排除', '被 .gitignore 排除', () => {}, { BIB_TEST_GITIGNORE: path.join(ROOT, 'data/materials/speeches/gcv/probe.json') }],
];

// 第二期抽取的寬鬆比對：書名後有頁碼、規則卻抽不出，要報出來。假全文放在沙盒自己的目錄（data/raw 是連結，不能寫）。
function extractMiss() {
  const d = sandbox();
  fs.mkdirSync(path.join(d, 'probe'), { recursive: true });
  fs.writeFileSync(path.join(d, 'probe/fake.txt'), '見《朱家驊先生言論集》《另一書》頁12。');
  const p = path.join(d, 'data/derived/archive-usage/citing-works.json');
  const j = JSON.parse(fs.readFileSync(p, 'utf8'));
  j.works.push({ id: 'probe-2099', cite: '測試', text: 'probe/fake.txt', foundBy: '' });
  fs.writeFileSync(p, JSON.stringify(j));
  let out = '';
  try {
    execFileSync('node', [path.join(ROOT, 'engineering/scripts/extract-bibliography-citations.mjs'), '--check'], { env: { ...process.env, BIB_ROOT: d }, stdio: 'pipe', encoding: 'utf8' });
  } catch (e) { out = (e.stdout || '') + (e.stderr || ''); }
  fs.rmSync(d, { recursive: true, force: true });
  return out.includes('抽不出') ? '' : `引用抽取的寬鬆比對：預期報「抽不出」，實際：${out.trim().split('\n').slice(0, 2).join(' / ') || '通過'}`;
}

const base = sandbox();
const baseOut = check(base);
fs.rmSync(base, { recursive: true, force: true });
if (baseOut) {
  console.error(`書目負向測試：未改動的複本本身就不通過，先修好再測：\n${baseOut}`);
  process.exit(1);
}
const failed = [];
for (const [name, expect, mutate, env] of cases) {
  const d = sandbox();
  mutate(d);
  const out = check(d, env);
  if (!out.includes(expect)) failed.push(`${name}：預期報「${expect}」，實際：${out.trim().split('\n').slice(0, 3).join(' / ') || '通過'}`);
  fs.rmSync(d, { recursive: true, force: true });
}
const miss = extractMiss();
if (miss) failed.push(miss);
if (failed.length) {
  console.error(`書目負向測試 ${failed.length}/${cases.length} 項沒有被報出：\n- ${failed.join('\n- ')}`);
  process.exit(1);
}
console.log(`書目負向測試：${cases.length + 1} 項都被報出來`);
