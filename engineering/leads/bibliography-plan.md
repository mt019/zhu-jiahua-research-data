# 朱家驊書目：大綱（待核可）

## 〇、已接手的部分

archive-usage 在 10-25 做完舊檔號對照與黃麗安 2010 登記，之後未提交。汪兆銘人物頁 session 確認未動這批檔，已單獨提交為資料倉 `404f8c2`（未推）。提交後的狀態：文獻 7 篇、引用 405 筆、見引 63 冊；`build-archive-usage.py --check` 通過，負向測試 12 項均報出。LOG 以 HEAD 為底，只加 10-25 一節。工作樹裡缺「12-08（續）」一節，這個缺口沒有隨提交進去。

## 一、範圍與目的

1. 書目母本收兩類條目，一類一手、一類二手，同一份檔。
   - 一手：朱家驊著作、檔案、函電、報刊、書外文獻。
   - 二手：研究論著、學位論文、回憶。
2. 引用表記哪一種二手論著用過哪一件一手材料，前端兩個方向都能查：
   - 從一手材料查哪些論著用過它；
   - 從二手論著查它用了哪些一手材料。
3. 引用表的覆蓋範圍以實際登記為準。現有的結構化引用只有一種：7 種論著引用全宗 301 的部分，見 `citations.jsonl` 405 筆。言論集、遺札、書外文獻被誰引用過，目前沒有任何資料。頁面要照這個範圍寫，「所登記 7 種論著中未見引用」不寫成「沒人用過」。

## 二、資料模型

### 1. 兩層：書目條目與可引用單位

| 層 | 例 | 正本 |
|---|---|---|
| 書目條目 | 言論集（1977）、全宗 301、《傅斯年遺札》、袁經緯 2022、李定榮 2021 碩論 | 新建 `data/materials/bibliography/works.tsv` |
| 可引用單位 | 301 的冊（2,354 冊）、ZJH 篇（198 篇）、遺札函（1,434 函）、ZJR 件（15 件）、SRC 刊物（12 種） | 各自原有主檔，不另抄：`catalog-301.jsonl`、`toc_index.json`、`letters.tsv`、`related_index.json`、`sources.json` |

引用表的每一列寫成「二手條目 id × 單位 id」，外加出處欄：注號、頁碼、印出來的館藏號。

### 2. id 加前綴

遺札函號是純數字字串（`"116"`），和其他單位放進同一張表會互撞。單位 id 一律加前綴：

- `arc:301-01-09-002`
- `zjh:ZJH-001`
- `fu:116`
- `zjr:ZJR-001`
- `src:SRC-xiandai-pinglun-2-50`
- `bksy:<32 位 hex>`
- `art:<slug>`

書目條目 id 沿用 `citing-works.json` 的 `作者拼音-年`（`yuan-jingwei-2022`），同作者同年者加 a、b。

### 3. 正本方向（擬：母本為正本）

1. `works.tsv` 為唯一正本。
2. `citing-works.json` 改由建置腳本從母本產生，格式不變，讓 `build-archive-usage.py` 照舊讀。
3. 手改 `citing-works.json` 時，`--check` 報「產物與母本不符」。

這個方向保留 archive-usage 既有的檢查，不必另寫一套。

### 4. 母本欄位

典範：tax-litigation-research-data 的 `sources.bib` 用 `readstatus` 區分讀過全文、只讀摘要、只有書目。本倉面向前端，母本用 TSV，必要時另匯出 `.bib`。

| 欄 | 說明 |
|---|---|
| `id` | 見上 |
| `layer` | 一手／二手 |
| `kind` | 一手：著作、檔案、函電、報刊、書外文獻。二手：期刊論文、專書、專書論文、學位論文、回憶、年譜 |
| `author`、`title`、`container`、`volume`、`issue`、`pages`、`publisher`、`place`、`year`、`date` | 書目欄位，書目字串由這些欄位組出，不手寫 `cite` |
| `lang` | 中文正體、中文簡體轉正體、英文、德文 |
| `readstatus` | fullread／abstract／biblio，不准猜 |
| `localText` | 本機全文路徑（不公開） |
| `units` | 一手條目所轄單位的來源檔（例：言論集指向 `toc_index.json`） |
| `foundBy`、`note` | 取得途徑；不進公開投影 |

格式依 skill `citation-system`「一般學術寫作」一列：Chicago notes–bibliography，中文依筆畫排序。

## 三、各類的收錄來源

| 類 | 來源 | 筆數 | 收法 |
|---|---|---|---|
| 一手：著作 | 言論集（`source_manifest.json`）＋198 篇（`toc_index.json`） | 1 部 198 篇 | 整部一條，篇為單位 |
| 一手：檔案 | 全宗 301（`catalog-301.jsonl`） | 1 全宗 2,354 冊 | 全宗一條，冊為單位 |
| 一手：函電 | 《傅斯年遺札》（`letters.tsv`）；`zhu-relations.tsv` 220 列標出與朱家驊有關者 | 1 部 1,434 函 | 書一條，函為單位，前端預設只列 220 列中的函 |
| 一手：書外文獻 | `sources.json`、`related_index.json` | 12 種刊物、15 件 | 照原 id |
| 一手：報刊 | 全國報刊索引朱家驊作者檢索（5,292 筆，分類已核：公文 5,045、待判 141、講話 41、議事文件 41、題辭 13、文藝作品 6、文章 3、書信 2） | 見決定 A | 見決定 A |
| 一手：報刊（已取全文） | `data/raw/articles/` 下朱家驊署名者，如〈紀念孔子與教師救國〉、〈孔子的精神與教師的責任〉 | 數筆 | 逐筆 |
| 二手：已讀論著 | `citing-works.json` | 7 | 逐筆，拆欄 |
| 二手：回憶 | `reminiscences-biolit/*.meta.json`（《傳記文學》等）、`reminiscences-cnki/` | 29、知網已取件 | 逐筆，`readstatus` 依實際 |
| 二手：專書與年譜 | `data/raw/books/index.md` 14 節（黃麗安兩書、胡頌平 1964、楊仲揆、賴志偉等） | 14 | 逐筆，出版項未核者照 CHECKPOINT 所列標待核 |
| 二手：線索清單 | 知網 4,151 筆、回憶清單 181 筆、`udpweb` 1,152 筆 | — | 不進母本，留在 `candidates/`；取到全文才登記 |

## 四、引用表

1. 第一期：全宗 301 的部分沿用 `citations.jsonl`，不重抽。建置腳本把 `work` 對到母本 id、`id` 加 `arc:` 前綴，產生統一的 `citations.json`。
2. 第二期：7 種論著全文都在本機，再加兩條抽取規則，各自配負向測試：
   - 「《言論集》頁 N」用 `toc_index.json` 的 `bookStartPage` 對回 ZJH 篇號；
   - 「《遺札》卷 N 頁 N」對回函號。
3. 第二期之後，新登記一種論著，就照 `docs/archive-usage.md`「維護」一節的做法跑一次建置。

## 五、公開層的界線

| 欄 | 公開 |
|---|---|
| 書目欄位、`readstatus`、引用關係（哪一種論著、哪一冊或哪一篇、注號） | 公開 |
| `citations.jsonl` 的 `snippet`（他人著作原文） | 不公開 |
| `localText`、`foundBy`、研究專著全文 | 不公開 |
| 未見引用的冊 | 只在一手條目下寫「所登記 N 種論著中未見引用」；2,291 冊不逐冊列成「未用」清單 |

## 六、固定檢查

新增 `build-bibliography.mjs --check`，照 skill `writing-ops-gates` 寫，串進 `npm run validate`。報錯的情形：

- 母本讀到 0 筆；
- id 重複；
- 引用表的書目 id 不在母本；
- 單位 id 在主檔裡解不到；
- `readstatus=fullread` 而本機全文不存在；
- `citing-works.json` 與母本不符；
- 公開投影帶了 `snippet`、`localText`。

每一項在 `test-bibliography.mjs` 造一次，都要報出來。

## 七、前端（Vue worktree）

1. 側欄在「書外文獻」之後加「書目」，路徑 `/zhujiahua/bibliography`。要改的檔：
   - `siteNavItems`（`src/lib/zhujiahua.js:163`）；
   - `ZJH_TABS_SEO`（`src/lib/zhuSeo.js:173`）；
   - `scripts/routes.mjs`、`validate-zhu-seo.mjs`；
   - `ZhuJiahua.vue` 加一支分支，新視圖放 `_zhu-jiahua/BibliographyView.vue`。
   汪兆銘人物頁 session 已提交前端改動（`7f8b0d0`、`e52fe31`），並說不會再動側欄與 SEO 表。
2. 版面：
   - ui-vue 的 `Tabs` 分一手與二手，`FacetFilterBar` 篩類別、年代、`readstatus`，用 Reka 元件，不手刻。
   - 條目預設展開（`Accordion`）。
   - 一手條目下列「引用此件的論著」：全宗 301 依冊列出見引的 63 冊，各冊下列論著與注號。
   - 二手條目下列「所用一手材料」，連到冊、篇、函的站內頁。
3. 資料：`sync-to-frontend.mjs` 加 `--dataset=bibliography`，前端 `validate:synced` 加對帳；`validate-synced-content.mjs` 的行數上限隨之調整。
4. SEO：頁的 title、description 與 JSON-LD（`ItemList` 加 `CreativeWork`）照 skill `site-seo-aeo`。

## 八、分期與關卡

1. 站主核可本大綱，並答決定 A 至 C。
2. 依記憶「架構先審再做」，母本格式與 id 方案先派一個獨立審查 agent 比對現成做法（CSL-JSON、BibTeX、Zotero 匯出），站主核可再施工。
3. 第一期資料層：母本、`citing-works.json` 改為產物、統一引用表、檢查與負向測試。
4. 第三期前端（排在第二期抽取之前，先讓第一期的資料上預覽給站主看）。
5. 第二期抽取言論集、遺札兩條規則。
6. 每期提交後刷 CHECKPOINT；推送等站主說。

## 八之一、前後端分離

1. 現行做法：`sync-to-frontend.mjs` 把 JSON 複製進 Vue 倉的 `src/data/`，目前共 14 MB，每個資料集各帶一份 `*.sync.json`。`*.sync.json` 記逐檔 SHA-256，不記資料倉的 commit。站群的典範是 phenom-renwen 的 `data.lock.json`：記資料倉 commit 加逐檔雜湊，建置時由 `prepare-data.mjs` 核對；phenom-leeao 的計畫（phenom-ops `docs/leeao-studies-plan-20261213.md`）照用。
2. 書目照本站現行的 `--dataset` 同步，不在本站另起第四種交付方式。`bibliography.sync.json` 加 `dataCommit` 欄；本站整體改用 `data.lock` 列為站群遷移項，另案處理。
3. 計算全部放在資料倉：引用的雙向索引、各冊被引數、「所登記 N 種論著中未見」的 N，由建置腳本算好寫進公開投影。前端不做 join，只讀、只篩、只渲染。篩選與網址參數的邏輯寫成框架無關的 `.js` 模組（`src/lib/bibliography.js`）。
4. 公開投影分兩檔：`bibliography/index.json` 放條目與計數，進主 bundle；`bibliography/citations.json` 放引用明細，按需載入；bksy 公文清單（甲案）另成一檔，也按需載入。這樣主 bundle 不因 5,045 筆公文膨脹，`validate-synced-content.mjs` 的行數上限也不必再調高。
5. 公開投影帶 `schemaVersion`。前端讀到不認得的版本，在建置時失敗。

## 八之二、長期運維

| 問題 | 答 |
|---|---|
| 一年後新增一種論著 | 在 `works.tsv` 加一列，在 `citing-works` 的全文登記本機路徑，跑 `npm run build:archive-usage`、`build:bibliography`、`sync -- --dataset=bibliography`；寫進 `docs/bibliography.md` 的「維護」表 |
| 壞了有沒有人知道 | `--check` 串進 `npm run validate`；sync 前先跑 validate。對象為 0、產物過期、id 解不到，都以 exit 1 擋下 |
| 覆蓋範圍要不要靠人記得補 | 單位清單由主檔自動取得（`catalog-301.jsonl`、`toc_index.json`、`letters.tsv`），不手抄；新收一部書外文獻，`sources.json` 一加，書目就跟著有 |
| 外部額度 | 第一期、第二期都不連網；知網取件仍照每次十篇以內，與本案脫鉤 |
| bksy 重抓 | `latest-complete.json` 換批次時，`--check` 比對書目引用的 hex id 是否仍在新批；消失的 id 報出，不自動刪 |

補充（2026-12-14 第二輪探測）：

| 問題 | 現況 | 本案的處理 |
|---|---|---|
| 資料倉有沒有 CI | 無 `.github/workflows`；`npm run validate` 只在本機 sync 前跑。前端倉有 `gates.yml`，跑 `verify:policy`（含 `validate:synced`） | 書目檢查分兩組：只讀進版控檔的一組（id、引用解析、產物過期、公開投影欄位），將來可上 CI；要讀 gitignore 原件的一組（`fullread` 本機全文存在）只在本機跑。資料倉加 CI 列為另案，不在本案施工 |
| 已取件而未登記 | `data/raw/articles/**`、`data/raw/books/` 下的檔要靠人記得登記 | `--check` 列出原件目錄裡有全文、`works.tsv` 沒有任何一列的 `localText` 指向它者，報為「已取件未登記」；例外表另列不收的檔 |
| 新論著的引用寫法變了 | 全宗 301 已有 `LOOSE_RE` 報出形似而不合格式的館藏號 | 第二期言論集、年譜、遺札三條抽取規則各配一條寬鬆比對：全文提到書名而抽不到頁碼或函號者，人工登記或寫入例外，否則報錯 |
| 全國報刊索引的 id 失效 | hex `id` 由外部站給，重抓時可能變 | 書目引用 bksy 的條目在母本留篇名、刊名、卷期，id 消失時檢查報出，條目本身不消失 |
| 推送 | 資料倉本機比 origin 多 32 個提交（含別線），只存在這台筆電 | 推送照站主「推送」的指令做；本案提交不推 |
| 公開倉裡的他人原文 | 資料倉是 GitHub 公開倉；`citations.jsonl` 的 `snippet` 自 10-10 起已在倉內，405 筆，每筆 67 至 73 字，為他人注文的片段 | 片段供人工核對館藏號用，留在資料倉；不進前端公開投影。站主若要收回，改為 gitignore 的旁檔 |
| 做法的留存 | `archive-usage-audit` skill 只講全宗 301 | 施工時把書目的建置、維護、檢查寫進同一份 skill，或另立 `zhu-bibliography` 並互相指向 |

## 八之三、施工前已知未定之處與探測結果

1. 7 種論著除全宗 301 以外，引其他材料的次數（本機全文計數，2026-12-14）：
   - 黃麗安 2010：「言論集」118、「年譜」94；
   - 李定榮 2021：「言論集」12、「遺札」8、「傅斯年檔案」25；
   - 袁經緯 2022：「遺札」8。
   第二期抽言論集與年譜，收得到的量足夠。
2. 胡頌平年譜被引的次數僅次於全宗 301，而年譜本身屬二手。引用表的目標因此不限一手單位，二手條目也可以是被引對象（年譜以頁為單位）。
3. 「傅斯年檔案」（史語所藏）的引用 29 處，`letters.tsv` 沒有傅檔號欄，對不回遺札函號。傅斯年檔案要另立一條一手條目，函號對照待查。
4. 全國報刊索引的篇名是簡體，有部分篇章與言論集重出。篇名簡轉繁比對尚未做，甲乙兩案的逐筆部分都要先去重。第一期施工時先跑一次比對，報出重出筆數。
5. bksy 的 `activeId` 隨工作階段變動，`docs/bksy-index.md` 有記；書目只用 32 位 hex `id`，不存連結參數。
6. 知網條目的作者與篇名是簡體。依 skill `citation-system`「中文（簡體轉正體）」一列，轉正體並改「」引號（memory「簡轉繁改引號」），原文欄另存。

## 八之四、獨立審查後的修正（2026-12-14，取代第二節第 4 小節與第四節的對應寫法）

1. 母本改為一筆一檔：`data/materials/bibliography/works/<id>.json`。用 JSON，不用 YAML：資料倉腳本以 Python 標準函式庫與無依賴的 Node 為準，YAML 要另裝解析器。建置時彙整成 `data/derived/bibliography/works.json`。
2. 欄名採 CSL-JSON 的變數名與 `type` 值，例如 `type`、`author`、`issued`、`container-title`、`page`、`publisher-place`。
   - 中文作者寫 `{"literal": "袁經緯"}`。
   - 日期用 `date-parts` 陣列，年月不全就只寫到已知的那一位。
   - 自訂欄一律加 `x-` 前綴：`x-layer`、`x-kind`、`x-readstatus`、`x-localText`、`x-foundBy`、`x-titleOrig`、`x-script`、`x-sortKey`（筆畫序）。
   - `.bib` 只作匯出目標。
3. id 與書目欄位分開。現有 7 筆沿用 `yuan-jingwei-2022` 這類 id。日後作者拼音或年份更正時 id 不改，改名只能經 `x-replacedBy`。條目不刪，改標 `x-status: withdrawn | merged`，並記 `x-mergedInto`。引用表仍指向的條目，`--check` 擋下刪除。
4. 重出與轉載在母本層登記，寫 `x-sameAs`、`x-relation: reprint-of | excerpt-of`。去重時讀這些欄，不在腳本裡另寫一套判斷。
5. 引用表的欄：
   - `work`、`target`、`targetKind`（unit 或 work）、`locator`（`p123`、`n37`）。
   - 原有的 `printedId`、`printedOld`、`date`、`item`、`how`。
   - 主鍵為 `(work, target, locator)`。
   - 二手條目作為被引對象時寫 `work:hu-songping-1964`。
   - 未歸冊的 31 筆寫 `arc:301`，件名與日期另存在 `item`、`date`。
6. 前綴登記在 `data/materials/bibliography/id-schemes.json`，一個前綴一列，寫明主檔路徑與 id 欄。檢查腳本讀這份檔，不在程式裡寫死。
7. 換正本前先做一步驗證：從母本產生的 `citing-works.json` 要與現檔逐位元組相同，連 `text` 與 `noIdReason` 都對上，驗過才切換。`--check` 比對產物，產物筆數為 0 時報錯。
8. 全國報刊索引逐筆收進書目的條目（講話、題辭等）由建置腳本從分類產物投影，不手寫成一筆一檔。人工判定記在 `bksy-decisions.tsv`，欄位為 hex id、收或不收、改歸的類別。

## 九、決定（2026-12-14 站主交由主對話定：「你說呢」）

A 採甲案；B 母本為正本；C 照擬。原擬文字留在下方備查。

## 九之一、原擬

A. 全國報刊索引 5,292 筆怎麼進書目：
   - 甲案：公文 5,045 筆整批作一條書目（「全國報刊索引所收朱家驊署名公文」），條目下附可篩選的清單；講話、題辭、書信、文章、文藝作品逐筆收；待判 141 筆與議事文件 41 筆逐筆判定後歸類。
   - 乙案：只逐筆收講話、題辭、書信、文章、文藝作品共 65 筆，加上判定後的待判與議事文件；公文不進書目。
   擬採甲案：公文在研究上有用（教育部令的日期與文號），整批一條不淹沒其他條目。
B. 正本方向：擬母本為正本，`citing-works.json` 改為產物。
C. 回憶類的門檻：擬只收已取得全文者；清單裡判為「親歷者回憶」而未取件的（陸詒、車守同兩篇等）以 `readstatus=biblio` 收入，其餘待看摘要者不收。
