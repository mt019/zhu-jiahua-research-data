# 朱家驊書目

書目母本收朱家驊研究所用的一手與二手文獻，引用表記哪一種論著引用了哪一件材料。前端的「書目」頁讀公開投影，兩個方向都能查。設計與決定的經過在 `engineering/leads/bibliography-plan.md`。

## 檔案

| 檔 | 內容 | 誰寫 |
|---|---|---|
| `data/materials/bibliography/works/<id>.json` | 一筆一檔的書目條目（手寫的部分） | 人工 |
| `data/materials/bibliography/id-schemes.json` | 被引對象的 id 前綴、主檔路徑、id 欄 | 人工 |
| `data/materials/bibliography/bksy-decisions.tsv` | 全國報刊索引逐筆的收錄判定 | 人工 |
| `data/materials/bibliography/strokes.tsv` | 條目排序用的筆畫表（只收用到的字） | `bib-strokes.py` 產生 |
| `data/materials/bibliography/bksy-fetched.tsv` | 全國報刊索引已取全文的紀錄，自各處 `bksy-records.json`（原件目錄，不進版控）匯入 | `bib-import-bksy-fetched.py` 產生 |
| `data/materials/bibliography/unregistered-ok.tsv` | 原件目錄裡不收的檔與重複檔，每列寫理由 | 人工 |
| `data/derived/bibliography/works.json` | 手寫條目加上投影條目的彙整 | `build-bibliography.py` |
| `data/derived/bibliography/citations.json` | 統一引用表 | `build-bibliography.py` |
| `data/derived/archive-usage/citing-works.json` | archive-usage 讀的論著登記 | `build-bibliography.py` 由母本產生，勿手改 |
| `data/processed/bibliography/{index,citations,bksy-official}.json` | 公開投影 | `build-bibliography.py` |

## 條目欄位

變數名與 `type` 值照 CSL-JSON（citeproc 的 item schema），自訂欄一律加 `x-` 前綴。

| 欄 | 必填 | 說明 |
|---|---|---|
| `id` | 是 | 與檔名相同；只用小寫拉丁字母、數字、連字號。定下之後不改，作者拼音或年份更正時也不改 |
| `type` | 是 | CSL 類型：`book`、`chapter`、`article-journal`、`article-newspaper`、`thesis`、`manuscript`、`collection`、`report`、`webpage` |
| `title` | 是 | 正體；簡體原題寫進 `x-titleOrig` |
| `author`、`editor`、`translator` | 擇一 | 陣列；中文姓名寫 `{"literal": "袁經緯"}`，西文寫 `{"family": …, "given": …}` |
| `issued` | 是 | `{"date-parts": [[年, 月, 日]]}`，不知道的位數不寫；年也不知寫 `{"literal": "年份未詳"}` |
| `container-title`、`collection-title`、`volume`、`issue`、`page`、`publisher`、`publisher-place`、`genre`、`edition`、`URL`、`archive`、`archive_location` | 否 | 照 CSL |
| `language` | 是 | `zh-Hant`、`zh-Hans`（原文為簡體者）、`en`、`de`、`ja` |
| `x-layer` | 是 | `primary`（一手）或 `secondary`（二手） |
| `x-kind` | 是 | 一手：`著作`、`檔案`、`函電`、`報刊`、`書外文獻`；二手：`期刊論文`、`專書`、`專書論文`、`學位論文`、`回憶`、`年譜` |
| `x-readstatus` | 是 | `fulltext`（本機有全文）、`abstract`（只見摘要或目次）、`biblio`（只有書目）。依本機實際持有，不猜 |
| `x-localText` | 否 | 本機全文路徑，相對資料倉根目錄；`fulltext` 而沒有本機檔者報錯。不進公開投影 |
| `x-foundBy` | 否 | 取得途徑與日期。不進公開投影 |
| `x-units` | 否 | 一手條目所轄的被引對象前綴，如 `arc`、`zjh`、`fu` |
| `x-archiveUsage` | 否 | `true` 者寫進 `citing-works.json`，由 archive-usage 抽注；可另帶 `x-noIdReason` |
| `x-sameAs`、`x-relation` | 否 | 重出與轉載：`reprint-of`、`excerpt-of`、`translation-of` 指向另一條目 id |
| `x-status` | 否 | 預設 `active`；`withdrawn`、`merged`（另寫 `x-mergedInto`）。條目不刪檔 |
| `x-replacedBy` | 否 | 舊 id 改名時指向新 id |
| `x-note` | 否 | 公開的書目附註 |
| `x-privateNote` | 否 | 不公開 |

投影條目不手寫：`sources.json` 的 12 種刊物以 `SRC-…` 為 id；全國報刊索引中講話、題辭、書信、文章、文藝作品、`bksy-decisions.tsv` 判為收錄者，以及 `bksy-fetched.tsv` 所列已取全文者（含不在朱家驊作者檢索裡的同時期報導），以 `bksy-<32 位 hex>` 為 id。已取全文的檔與某件書外文獻原件的 SHA-256 相同時，該條標 `merged` 併入對應的 `SRC-…`。

## 被引對象與引用表

被引對象寫成 `前綴:id`，前綴登記在 `id-schemes.json`。二手條目也可以是被引對象，寫 `work:<條目 id>`。

全宗 301 以外的引用由 `extract-bibliography-citations.mjs` 從各論著的本機全文抽出，落在進版控的 `data/derived/bibliography/citations-extracted.jsonl`：

| 被引 | 規則 | 對到哪裡 |
|---|---|---|
| 《朱家驊先生言論集》 | 書名後 40 字內的「頁 N」「第 N 頁」 | 書名前 60 字內有〈篇名〉者，以篇名相似度（字二元組重合 0.6 以上）對 ZJH 篇號；沒有篇名才依 `toc_index.json` 的起頁推 |
| 《傅斯年遺札》 | 「第 N 卷／冊」再接「頁 N」 | 依 `letters.tsv` 的卷與起頁，取起頁不大於所引頁的那一函，所引為頁區間時連區間內起頁的各函 |
| 胡頌平《朱家驊年譜》 | 書名後的頁碼 | `work:hu-songping-1969`，頁碼記在 locator |

書名之後 30 字內有頁碼、規則卻抽不出者報錯，改規則或登進 `extract-exceptions.tsv`（欄：work、contains、reason）。黃麗安 2010 引言論集的頁碼與篇名，以起頁推得的篇有 23 處與注文篇名不合，所以篇名優先。

引用表一列：`work`（引用者的條目 id）、`target`、`targetKind`（`unit` 或 `work`）、`locator`（注號、頁碼，如 `n37`、`p123`）、`item`、`date`、`printedId`、`printedOld`、`how`（`auto` 或 `manual`）。全宗 301 的部分由 `citations.jsonl` 轉入；注裡只寫件名與日期而歸不到冊的，`target` 寫 `arc:301`。

## 排序

中文條目依第一作者（無作者取編者，再無取題名）之筆畫，同筆畫依字碼、再依年份，規則同 skill `citation-system`「書目之排序」。筆畫取教育部《重編國語辭典修訂本》計法，由 `bib-strokes.py` 從 Unihan 母本算出並寫進 `strokes.tsv`；建置只讀 `strokes.tsv`，不依賴倉外檔案。新條目的姓名有表裡沒有的字，`--check` 報出，重跑 `bib-strokes.py` 補表。

## 檢查

`build-bibliography.py --check` 串在 `npm run validate`，報錯的情形：

| 情形 | 訊息 |
|---|---|
| 讀到 0 筆條目、0 筆引用 | 這支什麼都沒看 |
| 檔名與 `id` 不同、id 重複、必填欄缺漏、`x-kind` 與 `x-layer` 不合 | 條目 X：… |
| 引用表的 `work` 不在母本，或 `target` 在主檔解不到 | 引用 X → Y 解不到 |
| `x-mergedInto`、`x-sameAs`、`x-replacedBy` 指向不存在的條目 | 條目 X 指向不存在的 Y |
| `withdrawn`、`merged` 的條目仍有引用指向它 | 條目 X 已撤，仍被引 |
| `fulltext` 而 `x-localText` 不存在 | 條目 X 本機全文不存在 |
| `citing-works.json` 與母本產出不同 | 產物過期 |
| 公開投影出現 `x-localText`、`x-foundBy`、`x-privateNote`、`snippet` | 公開投影帶了不公開欄 |
| 中文姓名的字不在 `strokes.tsv` | 筆畫表缺字 |
| 原件目錄有全文而沒有條目指向它，也不在例外表 | 已取件未登記 |
| 全國報刊索引換批次後，書目用到的 hex id 不在新批 | bksy 條目已不在最新批 |
| 本機某份 `bksy-records.json` 的紀錄沒有匯進 `bksy-fetched.tsv` | 報刊索引取件未匯入 |
| 母本落在 `.gitignore` 的排除範圍 | 書目母本被 .gitignore 排除 |

`test-bibliography.py` 逐項造一次這些情形，每項都要報出來。

## 維護

| 事 | 做法 |
|---|---|
| 新登記一種論著 | 在 `works/` 加一檔；要抽全宗 301 館藏號者加 `"x-archiveUsage": true`；跑 `npm run build:bibliography`、`npm run build:archive-usage`、`npm run validate` |
| 取到全文 | 改 `x-readstatus` 與 `x-localText` |
| 條目合併或撤回 | 改 `x-status`，不刪檔 |
| 全國報刊索引重抓 | `latest-complete.json` 換批後跑 `--check`，處理報出的 id |
| 前端同步 | `npm run sync -- <worktree 路徑> --dataset=bibliography` |
