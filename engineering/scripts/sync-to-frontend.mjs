import { copyFile, mkdir, readdir, readFile, rm, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { dirname, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const source = resolve(here, '../../data/processed/zhu-jiahua-app.json');
// 前端是 phenom-zhujiahua（studies.phenomcanvas.com/zhujiahua/），不是 my-canvas-lab。
// 這支腳本原本寫進 canvas，而 canvas 那份在 2026-08-16 拆站之後只是留著轉址的舊路由；
// 2026-08-19 到 08-20 的三週讀稿工作因此全部落在拆掉的那一份上，線上的站一個字都沒動。
const pieceArg = process.argv.slice(2).find((arg) => arg.startsWith('--piece='));
const targetArg = process.argv.slice(2).find((arg) => !arg.startsWith('--'));
const target = targetArg
  ? resolve(process.cwd(), targetArg)
  : resolve(here, '../../../phenom-zhujiahua/src/data/zhuJiahua.json');

// 搬過去的每一個檔記 sha256，寫成 zhuJiahua.sync.json；前端的 validate:synced 拿它對帳，
// 前端那邊手改過、或者資料倉改了而沒有重跑 sync，都會被報出來。2026-08-27 一條校訂在資料倉裡
// 兩週而站上仍是舊稿，就是先前沒有這一份。圖版與頁圖走 public/，不進版控，不列。
const frontendRoot = resolve(dirname(target), '../..');
const manifest = { source: 'zhu-jiahua-research-data，npm run sync', generatedAt: new Date().toISOString().slice(0, 10), files: {} };
async function copyTracked(from, to) {
  await copyFile(from, to);
  manifest.files[relative(frontendRoot, to)] = createHash('sha256').update(await readFile(to)).digest('hex');
}

// 《傅斯年遺札》函電：只搬 data/processed/fu-yizha/ 的公開投影到 src/data/fuYizha/，另寫一份對帳清單
// fuYizha.sync.json，不碰朱家驊主線的清單（兩倉常有別線未提交的改動，2026-12-06 加）。
// 2026-12-07 加 search.json（分層檢索語料，含人物對照 persons）與 network.json（函電關係網）；
// 前端施工在 worktree 時，第一個參數指到該 worktree 的 src/data/zhuJiahua.json，輸出跟著它走。
if (process.argv.includes('--dataset=fu-yizha')) {
  const outDir = resolve(dirname(target), 'fuYizha');
  await mkdir(outDir, { recursive: true });
  const m = { source: 'zhu-jiahua-research-data，sync-to-frontend.mjs --dataset=fu-yizha', generatedAt: new Date().toISOString().slice(0, 10), files: {} };
  for (const f of ['index.json', 'v1.json', 'v2.json', 'v3.json', 'search.json', 'network.json']) {
    const to = resolve(outDir, f);
    await copyFile(resolve(here, '../../data/processed/fu-yizha', f), to);
    m.files[relative(frontendRoot, to)] = createHash('sha256').update(await readFile(to)).digest('hex');
  }
  await writeFile(resolve(dirname(target), 'fuYizha.sync.json'), `${JSON.stringify(m, null, 2)}\n`);
  console.log(`已同步《傅斯年遺札》函電 ${Object.keys(m.files).length} 檔：${outDir}`);
  process.exit(0);
}

// 報刊文章全文頁：data/processed/articles/ 整個目錄搬到 src/data/articles/，另寫對帳清單
// articles.sync.json（2026-12-14 加，作法同 --dataset=persons）。
if (process.argv.includes('--dataset=articles')) {
  const inDir = resolve(here, '../../data/processed/articles')
  const outDir = resolve(dirname(target), 'articles')
  await mkdir(outDir, { recursive: true })
  const m = { source: 'zhu-jiahua-research-data，sync-to-frontend.mjs --dataset=articles', generatedAt: new Date().toISOString().slice(0, 10), files: {} }
  for (const f of (await readdir(inDir)).filter((n) => n.endsWith('.json')).sort()) {
    const to = resolve(outDir, f)
    await copyFile(resolve(inDir, f), to)
    m.files[relative(frontendRoot, to)] = createHash('sha256').update(await readFile(to)).digest('hex')
  }
  await writeFile(resolve(dirname(target), 'articles.sync.json'), `${JSON.stringify(m, null, 2)}\n`)
  console.log(`已同步報刊文章 ${Object.keys(m.files).length} 檔：${outDir}`)
  process.exit(0)
}

// 書目頁：data/processed/bibliography/ 的四個公開投影搬到 src/data/bibliography/，另寫對帳清單
// bibliography.sync.json（2026-12-14 加，作法同 --dataset=articles）。清單另記 dataCommit，
// 即搬運當下資料倉的 HEAD，前端對帳時可回查資料出自哪一版。
if (process.argv.includes('--dataset=bibliography')) {
  const inDir = resolve(here, '../../data/processed/bibliography')
  const outDir = resolve(dirname(target), 'bibliography')
  await mkdir(outDir, { recursive: true })
  const dataCommit = execFileSync('git', ['rev-parse', 'HEAD'], { cwd: resolve(here, '../..'), encoding: 'utf8' }).trim()
  const m = { source: 'zhu-jiahua-research-data，sync-to-frontend.mjs --dataset=bibliography', generatedAt: new Date().toISOString().slice(0, 10), dataCommit, files: {} }
  for (const f of ['index.json', 'citations.json', 'archive-301.json', 'bksy-official.json']) {
    const to = resolve(outDir, f)
    await copyFile(resolve(inDir, f), to)
    m.files[relative(frontendRoot, to)] = createHash('sha256').update(await readFile(to)).digest('hex')
  }
  // 頁首與側欄只要條數；另寫一份小檔，免得全站共用模組為了幾個數字載入整份 index.json。
  const counts = resolve(outDir, 'counts.json')
  await writeFile(counts, JSON.stringify(JSON.parse(await readFile(resolve(inDir, 'index.json'), 'utf8')).counts) + '\n')
  m.files[relative(frontendRoot, counts)] = createHash('sha256').update(await readFile(counts)).digest('hex')
  await writeFile(resolve(dirname(target), 'bibliography.sync.json'), `${JSON.stringify(m, null, 2)}\n`)
  console.log(`已同步書目 ${Object.keys(m.files).length} 檔（資料倉 ${dataCommit.slice(0, 7)}）：${outDir}`)
  process.exit(0)
}

// 人物專題頁：data/processed/persons/*.json 一人一檔搬到 src/data/persons/，另寫對帳清單
// persons.sync.json，不碰朱家驊主線與函電的清單（2026-12-13 加）。輸出隨第一個參數指到的
// worktree 走，作法同 --dataset=fu-yizha。
if (process.argv.includes('--dataset=persons')) {
  const inDir = resolve(here, '../../data/processed/persons');
  const outDir = resolve(dirname(target), 'persons');
  const names = (await readdir(inDir)).filter((f) => /^P\d+\.json$/.test(f)).sort();
  if (!names.length) throw new Error(`人物檔一個都沒找到：${inDir}`);
  await rm(outDir, { recursive: true, force: true });
  await mkdir(outDir, { recursive: true });
  const m = { source: 'zhu-jiahua-research-data，sync-to-frontend.mjs --dataset=persons', generatedAt: new Date().toISOString().slice(0, 10), files: {} };
  for (const f of names) {
    const to = resolve(outDir, f);
    await copyFile(resolve(inDir, f), to);
    m.files[relative(frontendRoot, to)] = createHash('sha256').update(await readFile(to)).digest('hex');
  }
  await writeFile(resolve(dirname(target), 'persons.sync.json'), `${JSON.stringify(m, null, 2)}\n`);
  console.log(`已同步人物專題 ${names.length} 檔：${outDir}`);
  process.exit(0);
}

// 修復單篇時保留前端目前的研究收錄範圍；完整 sync 仍沿用原流程。
if (pieceArg) {
  const id = pieceArg.slice('--piece='.length);
  if (!/^ZJH-\d{3}$/.test(id)) throw new Error('單篇同步需要有效的篇目編號');
  const manifestTarget = resolve(dirname(target), 'zhuJiahua.sync.json');
  Object.assign(manifest, JSON.parse(await readFile(manifestTarget, 'utf8')));
  manifest.generatedAt = new Date().toISOString().slice(0, 10);
  const readJson = async (path) => JSON.parse(await readFile(path, 'utf8'));
  const writeTracked = async (path, value) => {
    await writeFile(path, `${JSON.stringify(value, null, 2)}\n`);
    manifest.files[relative(frontendRoot, path)] = createHash('sha256').update(await readFile(path)).digest('hex');
  };
  const replace = (oldItems, freshItems) => {
    const next = freshItems.find((item) => item.id === id);
    if (!next || !oldItems.some((item) => item.id === id)) throw new Error(`單篇同步找不到 ${id}`);
    return oldItems.map((item) => item.id === id ? next : item);
  };
  const oldApp = await readJson(target), freshApp = await readJson(source);
  oldApp.tableOfContents.items = replace(oldApp.tableOfContents.items, freshApp.tableOfContents.items);
  await writeTracked(target, oldApp);
  const draftPath = resolve(dirname(target), `zhuJiahua/drafts/${id}.json`);
  await copyTracked(resolve(here, `../../data/processed/reading-drafts/${id}.json`), draftPath);
  const indexPath = resolve(dirname(draftPath), 'index.json');
  const oldIndex = await readJson(indexPath), freshIndex = await readJson(resolve(here, '../../data/processed/reading-drafts/index.json'));
  const previousChars = oldIndex.items.find((item) => item.id === id).charCount;
  oldIndex.items = replace(oldIndex.items, freshIndex.items);
  oldIndex.totalChars += oldIndex.items.find((item) => item.id === id).charCount - previousChars;
  oldIndex.generatedAt = freshIndex.generatedAt;
  await writeTracked(indexPath, oldIndex);
  const corpusPath = resolve(dirname(target), 'zhuJiahuaSearchCorpus.json');
  const oldCorpus = await readJson(corpusPath), freshCorpus = await readJson(resolve(here, '../../data/processed/search-corpus.json'));
  const previousText = oldCorpus.records.find((item) => item.id === id).text;
  oldCorpus.records = replace(oldCorpus.records, freshCorpus.records);
  oldCorpus.stats.chars += [...oldCorpus.records.find((item) => item.id === id).text].length - [...previousText].length;
  oldCorpus.generatedAt = freshCorpus.generatedAt;
  await writeTracked(corpusPath, oldCorpus);
  // 現存的其他生成檔若不在舊清單，先與資料主本逐位元核對才補登；不新增收錄。
  const relatedDir = resolve(dirname(target), 'zhuJiahua/related');
  for (const file of (await readdir(relatedDir)).filter((name) => name.endsWith('.json'))) {
    const path = resolve(relatedDir, file), key = relative(frontendRoot, path);
    if (manifest.files[key]) continue;
    const current = await readFile(path), upstream = await readFile(resolve(here, '../../data/processed/external-drafts', file));
    if (!current.equals(upstream)) throw new Error(`現存讀稿與資料主本不符：${file}`);
    manifest.files[key] = createHash('sha256').update(current).digest('hex');
  }
  await writeFile(manifestTarget, `${JSON.stringify(manifest, null, 2)}\n`);
  console.log(`已單篇同步 ${id}：正文、篇目、字數索引及搜尋；其餘收錄維持原樣。`);
  process.exit(0);
}

await mkdir(dirname(target), { recursive: true });
await copyTracked(source, target);
console.log(`已同步公開快照：${target}`);

// 年表另存一份：71 個年目與其中十二年的校訂全文，只有 /zhujiahua/chronology 讀它。
const chronologySource = resolve(here, '../../data/processed/chronology.json');
const chronologyTarget = resolve(dirname(target), 'zhuJiahuaChronology.json');
await copyTracked(chronologySource, chronologyTarget);
console.log(`已同步年表：${chronologyTarget}`);

// 編輯體例：凡例頁讀它。前端用靜態 import，這一份漏帶了建置就紅，不會安靜地少一頁。
const notesTarget = resolve(dirname(target), 'zhuJiahuaEditorialNotes.json');
await copyTracked(resolve(here, '../../data/processed/editorial-notes.json'), notesTarget);
console.log(`已同步編輯體例：${notesTarget}`);

// 讀稿一篇一檔，前端按需載入。整份塞進快照會讓 /zhujiahua 一開就拉五十幾萬字。
const draftSource = resolve(here, '../../data/processed/reading-drafts');
const draftTarget = resolve(dirname(target), 'zhuJiahua/drafts');
let files = [];
try {
  files = (await readdir(draftSource)).filter((f) => f.endsWith('.json'));
} catch {
  files = [];
}
if (files.length) {
  await rm(draftTarget, { recursive: true, force: true });
  await mkdir(draftTarget, { recursive: true });
  for (const f of files) await copyTracked(resolve(draftSource, f), resolve(draftTarget, f));
  console.log(`已同步未校讀稿 ${files.length} 檔：${draftTarget}`);
}

// 圖版的圖檔：攝影著作的權利狀態未查（見 data/materials/plates/plates.json 的 rights），
// 所以圖檔不進版控也不進線上建置，只在 ZJH_PLATES=1 時搬過去看本機的版面。
if (process.env.ZJH_PLATES === '1') {
  const plateSource = resolve(here, '../../data/derived/plates');
  const plateTarget = resolve(dirname(target), '../../public/zhujiahua-plates');
  let plateFiles = [];
  try {
    plateFiles = (await readdir(plateSource)).filter((f) => f.endsWith('.jpg'));
  } catch {
    plateFiles = [];
  }
  if (plateFiles.length) {
    await mkdir(plateTarget, { recursive: true });
    for (const f of plateFiles) await copyFile(resolve(plateSource, f), resolve(plateTarget, f));
    console.log(`已同步圖版 ${plateFiles.length} 件（本機預覽用，不進版控）：${plateTarget}`);
  }
}

// 語料過期就不要搬。`npm run sync` 前面串著 validate，直接跑這支腳本沒有——而讀稿是一件一檔
// 逐檔搬的，語料是整份搬的，兩者不同步的長相是讀者在讀稿頁看得到某一段、在檢索頁搜不到。
{
  const { buildSearchCorpus, OUT } = await import('./build-search-corpus.mjs');
  const { supersededTocIds, ...fresh } = buildSearchCorpus();
  const { generatedAt, ...stored } = JSON.parse(await readFile(OUT, 'utf8'));
  if (JSON.stringify(stored) !== JSON.stringify(fresh)) {
    throw new Error('search-corpus.json 與母本對不上，先跑 build-search-corpus.mjs 再同步');
  }
}

// 全文檢索的語料：四類材料與異體字對照一份 1.8 MB 的檔，只有 /zhujiahua/search 讀它，
// 進到那一頁才載（形式同年表）。落在 src/data 第一層，與其他快照同一層——前端的
// validate:synced 的筆數基線只收那一層，放進子目錄就沒有東西在看它縮不縮水。
const searchTarget = resolve(dirname(target), 'zhuJiahuaSearchCorpus.json');
await copyTracked(resolve(here, '../../data/processed/search-corpus.json'), searchTarget);
console.log(`已同步檢索語料：${searchTarget}`);

// 書外文獻：快照一份、讀稿一件一檔，補編、主題頁與總覽頁讀前者、正文按需載入後者。
const relatedSource = resolve(here, '../../data/processed/related-documents.json');
const relatedTarget = resolve(dirname(target), 'zhuJiahuaRelated.json');
await copyTracked(relatedSource, relatedTarget);
console.log(`已同步書外文獻快照：${relatedTarget}`);
const extSource = resolve(here, '../../data/processed/external-drafts');
const extTarget = resolve(dirname(target), 'zhuJiahua/related');
let extFiles = [];
try {
  extFiles = (await readdir(extSource)).filter((f) => f.endsWith('.json'));
} catch {
  extFiles = [];
}
if (extFiles.length) {
  await rm(extTarget, { recursive: true, force: true });
  await mkdir(extTarget, { recursive: true });
  for (const f of extFiles) await copyTracked(resolve(extSource, f), resolve(extTarget, f));
  console.log(`已同步書外文獻讀稿 ${extFiles.length} 檔：${extTarget}`);
}

// 書外文獻的原頁圖：兩件來源的權利狀態都是 pending（rights 見 data/derived/sources.json），
// 圖檔不進版控也不進線上建置，只在 ZJH_SCANS=1 時搬過去看本機的版面，作法照 ZJH_PLATES。
if (process.env.ZJH_SCANS === '1') {
  const sources = JSON.parse(
    await (await import('node:fs/promises')).readFile(resolve(here, '../../data/derived/sources.json'), 'utf8'),
  ).sources.filter((s) => !s.primaryPending);
  const scanTarget = resolve(dirname(target), '../../public/zhujiahua-scans');
  let copied = 0;
  for (const s of sources) {
    const pagesDir = resolve(here, '../../data/materials/external', s.id, 'pages');
    let pageFiles = [];
    try {
      pageFiles = (await readdir(pagesDir)).filter((f) => f.endsWith('.png'));
    } catch {
      pageFiles = [];
    }
    if (!pageFiles.length) continue;
    await mkdir(resolve(scanTarget, s.id), { recursive: true });
    for (const f of pageFiles) await copyFile(resolve(pagesDir, f), resolve(scanTarget, s.id, f));
    copied += pageFiles.length;
  }
  if (copied) console.log(`已同步書外文獻頁圖 ${copied} 張（本機預覽用，不進版控）：${scanTarget}`);
}

const manifestTarget = resolve(dirname(target), 'zhuJiahua.sync.json');
await writeFile(manifestTarget, `${JSON.stringify(manifest, null, 2)}\n`);
console.log(`已寫對帳清單 ${Object.keys(manifest.files).length} 檔：${manifestTarget}`);
