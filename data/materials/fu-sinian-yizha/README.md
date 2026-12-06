# 《傅斯年遺札》函目

底本：王汎森、潘光哲、吳政上主編《傅斯年遺札》三卷，中央研究院歷史語言研究所，2011。PDF 在 `data/raw/books/fu-sinian-yizha-2011/`，書目與雜湊見 `data/raw/books/index.md`，來源 id 預留 `SRC-fu-sinian-yizha-2011`。

## 檔案

| 檔 | 內容 | 產生方式 |
|---|---|---|
| `letters.tsv` | 全書函目，主號 1,286、附件 148，一函一列、一附件一列 | `engineering/scripts/build-fu-yizha-toc.py` 產生，不手改 |
| `corrections.tsv` | 讀法投不出或投錯的欄位，逐條寫取值與依據 | 人工 |
| `page-map.tsv` | 書頁對各卷 PDF 頁的位移，四段 | 人工，逐段核過頁腳 |
| `toc-gcv/` | 第 1、3 卷目次頁 400 dpi 圖與 Google Vision 結果 | `--gcv` 重產，不進版控 |
| `holdings.tsv` | 每函一列（主號 1,286、附件 148）的典藏號：kind（fu 傅斯年檔案、ihp 史語所檔案、zhu 朱家驊檔案、other 其他典藏機構、published 已刊、none 未印）、holding（朱檔寫 301 新號）、old_id（朱檔舊號，取自 `old-ids-301.tsv`）、support | `engineering/scripts/build-fu-yizha-holdings.py` 產生，不手改 |
| `holding-decisions.tsv` | 兩份讀法分歧或缺值的函，看原頁圖所定的 kind 與 holding，`printed` 照印抄錄，`basis` 寫看的頁與核對情形 | 人工（2026-12-06 由 agent 看圖、主對話抽核） |
| `editor-notes.tsv` | 《遺札》編者文字逐條：source 題下來源註、footnote 頁尾腳註與編者附註（含跨頁接續）、inline 正文或註內「（編按：…）」、supplied 正文【】內編者補字 | 同 `holdings.tsv` |
| `relations.tsv` | 每函（含附件）一列：函題拆出的發信人、動作（致、覆、呈、代擬）、收信人，朱家驊在函題中的角色，正文提到朱家驊的稱呼與次數，編者註中的轉交、覆函、批示片段 | `engineering/scripts/build-fu-yizha-relations.py` 產生，不手改 |
| `zhu-relations.tsv` | 涉及朱家驊的各函（220 列，含判定為「非朱家驊」與「無」者以留紀錄）：朱家驊的角色（收信人、正文提及、經手轉交、批示者等）、本函回覆的來函來電、轉交、附寄，附原文依據；`evidence_found`：1 引文見於本函辨讀稿、0 見不到、image 照原頁圖抄錄 | 人工（2026-12-06 agent 讀辨讀稿，主對話核引文；#1217、#1286 主對話標） |
| `note-attribution.tsv` | 頁尾編者註的歸屬：卷、頁、註文開頭為鍵，對到函號，附看圖依據 | 人工（2026-12-06 agent 看頁圖） |
| `holding-baseline/holding-candidates.tsv` | 文字層讀出的典藏號候選，當第二票 | `engineering/scripts/extract-fu-yizha-holdings.py` |
| `vision/`、`text-layer/` | 三卷逐頁 macOS Vision 辨讀（帶行框）與 Acrobat 文字層快取 | `ocr-fu-yizha-vision.py`、`extract-fu-yizha-holdings.py` 重產，不進版控 |

## 本站編註（site-notes/）

`site-notes/<函號>.tsv` 是本站替讀者補的註，與《遺札》編者文字（`editor-notes.tsv`，前端標「《遺札》編按」）分開。一條一列：no、category、anchor（照校訂稿 `texts/<函號>.txt` 原文抄的加註字串）、note、sources、confidence、basis。

category 分五類（2026-12-06 主對話暫定，站主可改）：人物（稱謂字號對應本名、生卒、寫信當時職務）、機構與職官、時事與事件、文獻與典故、語詞與地名。出處依序取：《遺札》編按（附書頁）、中央研究院近代史研究所近現代人物資訊整合系統（原始回應存 `data/raw/web/mhpeople/`）、國史館與工具書、學術論文；只有維基百科可據者 confidence 為 low，sources 註明未核原書。只能依信中語境推定者，note 末以括號標「據信中語境推定」。

試作 #681 共 41 條，high 21、low 20；low 多在機構與時事兩類。`build-fu-yizha-relations.py --check` 核五類、出處非空、anchor 見於校訂稿。

## holdings.tsv 的 support 與已知限度

support：VT 為 Vision 與文字層兩票一致；C 為看原頁圖裁定；V1 為僅 Vision 一票（文字層空白或亂碼）；`-` 為兩份讀法都無檔號。2026-12-06 全書 1,286 函：VT 1,043、C 243。V1 與 `-` 原有 59 函，審核輪全數看圖後併入 C，其中 7 函與機器值不同（#505、#1092 機器判無檔號而實有）。VT 隨機抽 40 函看圖，40 函皆同。兩份讀法各有固定的錯：Vision 掉羅馬數字開頭的 I（IV 讀作 V、III 讀作 II），文字層把 I 讀作 1 或 l、「考」讀作「片」「尊」；兩支抽取都依頁內順序配題下註，同頁兩函時可能配錯（#325、#552 實例）。

`editor-notes.tsv` 的文字是 Vision 辨讀，未逐字校：第 1 卷抽 12 條約 400 字，8 條逐字相同、漢字認錯 2 處，偶出簡體字。漏抽量過一次：隨機 20 頁由人看圖找齊 11 條，初版漏 3 條，三種成因已補。同一行並排的短註切開成各自一條。歸屬：依頁內順序可定者 `assign` 為 page-order；同頁數函而分不出的 673 條逐條看頁圖判定，判定存 `note-attribution.tsv`（以卷、頁、註文前 12 漢字為鍵，重建時套用），`assign` 為 page-image；程式原本的猜測約半數錯。全書 1,483 條。附件典藏號只有看圖裁定一途（`holding-decisions.tsv`），多數看頁圖，部分僅以文字層查「檔號／取自／原載」。

目次印錯頁碼的兩函（#174、#1286）`book_page` 照目次所印，實際頁碼寫在 `note`。

## letters.tsv 欄位

| 欄 | 內容 |
|---|---|
| `id` | 主號寫 `624`，附件寫 `624-1`；前端與其他資料檔以此引用 |
| `no`、`seq` | 函號；附件序（主號為 0） |
| `year` | 目次所屬年份分組 |
| `marker` | 附件標記，如「附」「附（一）」 |
| `toc_text` | 目次所印函題全文 |
| `heading`、`form`、`date_printed` | 由 `toc_text` 拆出：收發信方、文件形式（電、抄件、打字件⋯⋯）、目次所印月日 |
| `book_page` | 書頁 |
| `volume`、`pdf_page` | 由 `page-map.tsv` 算出的卷次與 PDF 頁 |
| `support` | 取值依據：GA＝GCV 與文字層兩組一致；A＝第 1、3 卷文字層一致；G＝僅 GCV 兩卷一致；C＝`corrections.tsv` 裁定 |
| `note` | 編者勘誤等附記 |

## 讀法與投票

五份讀法：三卷 PDF 的文字層（`t1`、`t2`、`t3`）與第 1、3 卷目次的 GCV（`g1`、`g3`）。GCV 兩卷同一引擎，掉罕用字與輸出簡化字也掉在同一處，算一票；第 2 卷 PDF 缺 290–325 號所在的目次頁，文字層錯字也最多。投不出的欄位須寫進 `corrections.tsv`，否則建置失敗。

`--check` 只讀進版控的三個 TSV，核主號 1–1,286 齊全、書頁遞增、卷與 PDF 頁與 `page-map.tsv` 相符、七個錨點（朱家驊函 27、95、277、511、624 及 624 的兩件附件）的書頁與函題、每條校訂都已反映在母本。已接進 `npm run validate`。

## 字形

`toc_text` 取目次所印的字，函件正文的字形另依正文頁。研、祕照目次所印，「研」不分「硏」。GCV 輸出的簡化字（静、汤、秘）一律不取。

## 已知限度

A 級 180 列只有 Acrobat 文字層兩卷一致，兩卷同錯時投票擋不下。2026-12-06 把 GCV 兩卷一致而與母本不同的 46 列逐列比過，改正四列（178、1074、1106、1118-2），其餘是 GCV 掉字。GCV 兩卷也分歧的 A 級列未逐列看圖。

## 公開投影（data/processed/fu-yizha/）

`engineering/scripts/build-fu-yizha-public.py` 產生，標點與註號的規則在同目錄 `fu_yizha_text.py`，測試 `test-fu-yizha-public.py`；兩支都接 `npm run validate`。全書重建約 40 秒。

| 檔 | 內容 |
|---|---|
| `index.json` | 函目，一列一函（含附件），共 1,434 列；`annTypes` 列出正文標註的型別 |
| `v1.json`–`v3.json` | 逐函正文 `body`、《遺札》編按 `editorNotes`、本站編註 `siteNotes`，以函號為鍵 |
| `search.json` | 檢索語料，一函（含附件）一筆，與函目同序 |

### 函目新增欄位

| 欄 | 內容 |
|---|---|
| `incipit` | 正文開頭：首段去掉首個冒號以前的稱謂（冒號前有逗號者不去），取至 40 字內最後一個標點，後加「⋯⋯」；英文函去 Dear 一類稱呼，斷在詞界。附件取正文內附件題去掉「附一：」後的題名，正文內找不到附件題者取函目題名 |
| `lang` | 首段為英文的函記 `en`；中文函不出此欄 |
| `people` | `[{id, roles, ambiguous?}]`。`roles` 為 `sender`、`recipient`、`mentioned` 的子集。收發方取 `relations.tsv`（附件取附件自己那一列），只收人名，機構、文件名與 `NOT_PERSON` 所列不收；拉丁字母人名照 `relations.tsv` 原樣（多無空格）。`mentioned` 為正文字串精確比對所得 |

### 正文段落的 standoff 標註

每段 `{t, lang?, ann?}`。`t` 為段落文字；`lang: 'en'` 標英文段（中文函內的英文附件、英文信）；`ann` 為標註陣列，每項 `{type, start, end, ...}`，依 `start` 排序。`start`、`end` 以 JavaScript 字串索引計（UTF-16 碼元），`t.slice(start, end)` 即標註範圍；擴充區漢字（U+20000 以上）佔兩個碼元。零寬標註 `start == end`，表示插在該位置之前。

型別是封閉集合，正本為 `build-fu-yizha-public.py` 的 `ANN_TYPES`（型別對必備屬性），`--check` 拒收未登記的型別。新增型別只改 `ANN_TYPES` 一處，再補本表。

| type | 屬性 | 意義 |
|---|---|---|
| `pageBreak` | `page`（書頁，整數） | 零寬；自此位置起為該書頁。取代舊版的 `breaks` 欄 |
| `noteRef` | `note`（整數） | 零寬；腳註號，`note` 為本函 `editorNotes` 陣列的序（0 起）。顯示的號碼取該條編按的 `n`（本函腳註 1 起連號） |
| `person` | `id`（人名）、`ambiguous?` | 人名區間，`t.slice(start, end) === id`。`ambiguous: true` 者是與常用詞同形的人名（陳述、方策、向達），不連結 |
| `attachmentHeading` | `id`（附件函號，如 `624-1`） | 整段為附件題；至下一個附件題之前為該附件正文 |

### 正文正規化（只處理標點、註號、分段，不改字）

未校辨讀稿在建置時逐行處理；校訂稿（`texts/*.txt`）只把 `[編按N]` 轉為 `noteRef`。

- 頁眉漏進正文的「•傅斯年遺札•」「•一九四八年•」刪去；無書頁的夾頁（第 3 卷 PDF 714 勘誤頁）整頁略去。
- 註號：原書腳註號為上標數字，逐頁自 1 起編，同頁數函共用一組序號。Vision 把上標讀成漢字旁的「'」「"」、不成對的彎引號、行末的「「」、單一「*」或數字本身。同一頁上，數字候選依值對本函在該頁的腳註頁序；其餘候選與尚未配到的腳註數目相等者依序配。配上者刪字並記 `noteRef`；配不上的「'」「"」、彎引號、行末「「」刪去，「*」與數字保留。
- 漢字右鄰的半形「.」：後接拉丁字母者（英文句末）與行首「一.」保留；後接空白者刪「.」留空白（空抬、署名與日期之間）；後接日期者改空白；其餘刪去。不改為「。」。
- 彎引號：成對者轉「」『』，英文字間的「’」是撇號，照留；依字形轉後全函不成對者，改依開收次序重派，重派後成對才採用。
- 英文行、英文段（拉丁字母多於漢字兩倍者）以上各條都不套。
- 辨讀錯字原則上不改。對 600 dpi 頁圖核過的個別錯字登在 `glyph-fixes.tsv`（卷、PDF 頁、範圍 body 或 note、含上下文的誤字串、正字串、依據），建置時只在該頁該範圍替換；`--check` 核每條的誤字串已不見、正字串在產物中。2026-12-06 登 5 條：「朱邊先」「湯先」「遏先」三處為朱希祖字「逷先」（原書字形作「逷」），「餾先」為「騮先」，「導艇」為「雪艇」（王世杰字）。
- 分段：前一行右端距版心右緣超過約一字半者，段落到此為止（原規則）。另加三條：行首為附件題者另起一段；行首為列點（一、（一））且前文以句末標點收者另起一段；單獨一行縮進超過版寬兩成、且前文已以標點收或本行帶署名日期者，自成一段。連續數行縮進者是版面另一欄或地址塊，不拆。

### search.json

頂層 `{schemaVersion, collection, sourceType, note, variants, stats, records}`，與 `data/processed/search-corpus.json` 同形，`variants` 取同一份異體字表，`buildIndex()` 可直接載入或與既有語料合併。每筆的欄位：

| 欄 | 內容 |
|---|---|
| `id` | `fu-<函號>`（如 `fu-624`、`fu-624-1`），與言論集篇號分開；`letterId` 為函號 |
| `type`、`sourceType` | 都是 `letter`。`type` 供現行 `buildIndex()` 排序（未列入其排序表者排最後），`sourceType` 供全站分層 |
| `collection` | `fu-sinian-yizha` |
| `review`、`status` | `draft`、`verified`；`status` 為顯示用語（未校辨讀稿、校訂稿、僅列函目） |
| `title`、`dateIso`、`dateLabel`、`volume`、`bookPages` | 函題（附形式）、日期（年取目次的年份分組，月日取目次所印）、卷、書頁 |
| `senders`、`recipients`、`zhu` | 收發方原字串；朱家驊在本函的角色（取 `zhu-relations.tsv`），無者 null |
| `text`、`textIn` | 全文，段落以換行接。有附件者，本函一筆只收第一個附件題之前的正文，各附件正文入附件那一筆，不重複；正文內找不到附件題者，附件筆 `text` 為空，`textIn` 指向本函筆 |

全站檢索的來源分層（`sourceType`）：`speech`（《朱家驊先生言論集》正文，即 search-corpus 的 `verified`、`draft`）、`front-matter`（卷首）、`chronology`（年表）、`external`（書外文獻）、`letter`（函電）。search-corpus.json 現行只有 `type`，對照如上；該檔日後補 `sourceType` 欄時照此填。

### 公開投影的已知限度

- 註號配對依 `editor-notes.tsv` 的頁內次序；腳註漏抽、兩條抽成一條或歸屬錯的頁，註號配不上，候選照上列規則刪或留。腳註文字漏進正文行者（如「頁末附註：…」）仍在正文內。
- 人名只比對全名。信中多稱字號（濟之、孟真、騮先），字號不比對，`mentioned` 因此偏少。兩字名會命中較長稱呼的前兩字（「李濟」命中「李濟之」）；長名先比對、不重疊。同名異人未建對照，`ambiguous` 只標與常用詞同形者。
- 「！」「•」等辨讀雜訊、表格頁（如 #891 帳目）的版面不處理。
