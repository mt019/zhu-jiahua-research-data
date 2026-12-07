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
| `backmatter-names.tsv` | 第 3 卷書末〈書信關係人名稱對照表〉（書頁 1877–1894）與〈收（發）信方及書信編號索引〉（書頁 1895–1908），一款目一列 | `engineering/scripts/build-fu-yizha-backmatter.py` 產生，不手改 |
| `backmatter-decisions.tsv` | 書末兩表看頁圖裁定的款目讀法 | 人工（2026-12-06 由 agent 逐頁看 500 dpi 頁圖，主對話抽核） |
| `supplied-registry.tsv` | 正文【】內編者補字的登記：inner（括號內文字）、role、count（全書處數上限）、basis | 人工登記；`--check` 拒收未登記的新字 |
| `letter-topics.tsv` | 函與主題的對應：letter_id、topic_id（`data/derived/subjects.json` 的 slug）、basis、judged_by | 人工，現為空表 |

人物權威檔在 `data/materials/register/`（`persons.tsv`、`person-names.tsv` 等），說明見下文「人物權威檔」節。

## 書末兩表（backmatter-names.tsv）

| 欄 | 內容 |
|---|---|
| `table` | 對照表、索引 |
| `seq`、`pdf_page`、`book_page`、`group` | 表內序、第 3 卷 PDF 頁、書頁、筆畫分組（如「十二畫」「外文名稱」） |
| `entry` | 款目全文。對照表如「孑公、孑民、孑師見蔡元培*」；索引為收發信方名稱 |
| `forms`、`see`、`star` | 對照表才有：款目稱呼（「、」分隔）、參照對象、參照對象是否標＊（收發信人） |
| `letters` | 索引才有：書信編號，逗號分隔 |
| `support`、`basis` | VT：Vision 與文字層兩票正規化後相同；VR：文字層固定誤讀（「→厂、罨→菴、晝→畫等，見程式 `T_RULES`）換算後相同；R：兩票函號不同，取 relations.tsv 該函收發方有此名者；C：看頁圖裁定（`backmatter-decisions.tsv`） |

款目切分只用 Vision 行框的幾何：同欄附近行首的 x0 最小值為基準，多縮進 0.012 以上者為上一款目的接續行；索引以數字起首的行一律為接續，「（續）」併回前一款目。文字層依欄拆成字串流，與 Vision 款目逐字對齊，只當字形一票。第 3 卷書末為對開掃描，偶數 PDF 頁的 CropBox 在 MediaBox 右半，裁圖時 `pdftoppm -x` 要加 CropBox 左緣（`--crop` 已處理）。

對照表凡例：收錄「見於書信中之字號、暱稱、謔稱、外文姓名」；標＊者為收發信人，應見於索引。`--check` 核此互見：索引寫法與對照表不同的五位外國人（Karlgren、Needham, Dorothy M.、Gustaf VI Adolf、Elisséeff）與索引未收的曾廣珊，登在程式 `STAR_ALIAS`。

## 本站編註（site-notes/）

`site-notes/<函號>.tsv` 是本站替讀者補的註，與《遺札》編者文字（`editor-notes.tsv`，前端標「《遺札》編按」）分開。一條一列：no、category、anchor（照校訂稿 `texts/<函號>.txt` 原文抄的加註字串）、note、sources、confidence、basis。

category 分五類（2026-12-06 主對話暫定，站主可改）：人物（稱謂字號對應本名、生卒、寫信當時職務）、機構與職官、時事與事件、文獻與典故、語詞與地名。出處依序取：《遺札》編按（附書頁）、中央研究院近代史研究所近現代人物資訊整合系統（原始回應存 `data/raw/web/mhpeople/`）、國史館與工具書、學術論文；只有維基百科可據者 confidence 為 low，sources 註明未核原書。只能依信中語境推定者，note 末以括號標「據信中語境推定」。

試作 #681 共 41 條，high 21、low 20；low 多在機構與時事兩類。`build-fu-yizha-relations.py --check` 核五類、出處非空、anchor 見於校訂稿。

## holdings.tsv 的 support 與已知限度

support：VT 為 Vision 與文字層兩票一致；C 為看原頁圖裁定；V1 為僅 Vision 一票（文字層空白或亂碼）；`-` 為兩份讀法都無檔號。2026-12-06 全書 1,286 函：VT 1,043、C 243。V1 與 `-` 原有 59 函，審核輪全數看圖後併入 C，其中 7 函與機器值不同（#505、#1092 機器判無檔號而實有）。VT 隨機抽 40 函看圖，40 函皆同。兩份讀法各有固定的錯：Vision 掉羅馬數字開頭的 I（IV 讀作 V、III 讀作 II），文字層把 I 讀作 1 或 l、「考」讀作「片」「尊」；兩支抽取都依頁內順序配題下註，同頁兩函時可能配錯（#325、#552 實例）。

`editor-notes.tsv` 的文字是 Vision 辨讀，未逐字校：第 1 卷抽 12 條約 400 字，8 條逐字相同、漢字認錯 2 處，偶出簡體字。漏抽量過一次：隨機 20 頁由人看圖找齊 11 條，初版漏 3 條，三種成因已補。同一行並排的短註切開成各自一條。2026-12-07 腳註區判準補三處：編者用語加「原稿」「抄者註」「繕稿者註」「抄件」「本附件」「行末」「頁未」；頁底誤讀的頁碼與讀成「—」的註線先剔除；腳註行距偶寬時，改取頁下部大空白之後像註的行。條數 1,483 → 1,566。歸屬（2026-12-08 改）：`note-attribution.tsv` 加 `nth` 欄，同頁數條註的註文前 12 漢字相同時（如兩條「頁末收發註記：「廿一年十二月十七日」」）逐條登 nth（頁內抽取次序，1 起），`--check` 拒收同鍵而未逐條登 nth 者。舊制同鍵者全歸一函，#265 與 #266 同頁的兩條註全歸了 #265，#266 段尾的註號 2 因此配不上。歸屬：依頁內順序可定者 `assign` 為 page-order；同頁數函而分不出的 673 條逐條看頁圖判定，判定存 `note-attribution.tsv`（以卷、頁、註文前 12 漢字為鍵，重建時套用），`assign` 為 page-image；程式原本的猜測約半數錯。全書 1,483 條。附件典藏號只有看圖裁定一途（`holding-decisions.tsv`），多數看頁圖，部分僅以文字層查「檔號／取自／原載」。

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
| `people` | `[{id, name, roles, ambiguous?}]`。`id` 為人物權威檔的 P 號，`name` 為其本名。`roles` 為 `sender`、`recipient`、`mentioned` 的子集。收發方取 `relations.tsv`（附件取附件自己那一列），對到人物權威檔者才收，機構與文件名不收。`mentioned` 取正文中判定所指的稱呼；只有標 ambiguous 的稱呼而無收發角色者，`roles` 為 `['mentioned']` 並帶 `ambiguous: true` |

### 正文段落的 standoff 標註

每段 `{t, lang?, ann?, tr?}`（`tr` 見「譯文層」）。`t` 為段落文字；`lang: 'en'` 標英文段（中文函內的英文附件、英文信）；`ann` 為標註陣列，每項 `{type, start, end, ...}`，依 `start` 排序。`start`、`end` 以 JavaScript 字串索引計（UTF-16 碼元），`t.slice(start, end)` 即標註範圍；擴充區漢字（U+20000 以上）佔兩個碼元。零寬標註 `start == end`，表示插在該位置之前。

型別是封閉集合，正本為 `build-fu-yizha-public.py` 的 `ANN_TYPES`（型別對必備屬性），`--check` 拒收未登記的型別。新增型別只改 `ANN_TYPES` 一處，再補本表。

| type | 屬性 | 意義 |
|---|---|---|
| `pageBreak` | `page`（書頁，整數） | 零寬；自此位置起為該書頁。取代舊版的 `breaks` 欄 |
| `noteRef` | `note`（整數） | 零寬；腳註號，`note` 為本函 `editorNotes` 陣列的序（0 起）。顯示的號碼取該條編按的 `n`（本函腳註 1 起連號） |
| `person` | `form`；`id` 或 `candidates`；`ambiguous?` | 人物稱呼區間，`t.slice(start, end) === form`。`id` 為人物權威檔 P 號；同一稱呼對多人而判不了者不給 `id`，改給 `candidates`（兩個以上 P 號）並標 `ambiguous: true`；有 `id` 而標 `ambiguous: true` 者（與常用詞同形、職務稱謂期間判不了）不連結。2026-12-07 起 `id` 由人名改為 P 號，判定規則見「人物比對」 |
| `supplied` | `role?` | 編者補字，區間含【】括號（括號留在文字層）。`role: 'cable'` 為緊接電報號碼數字之後（「14496【究】」「二九八〇【歷】」），`role: 'label'` 為表圖標籤（【表一】【附圖一】），其餘不帶。見「編者補字【】」節 |
| `dateCode` | `day`（1–31） | 電報末單字日期（韻目代日），區間為該字；`day` 取自「電報日期（韻目代日）」節的表。只標不改原文 |
| `attachmentHeading` | `id`（附件函號，如 `624-1`） | 整段為附件題；至下一個附件題之前為該附件正文 |

### 正文正規化（只處理標點、註號、分段，不改字）

未校辨讀稿在建置時逐行處理；校訂稿（`texts/*.txt`）只把 `[編按N]` 轉為 `noteRef`。

- 頁眉漏進正文的「•傅斯年遺札•」「•一九四八年•」刪去；無書頁的夾頁（第 3 卷 PDF 714 勘誤頁）整頁略去。
- 註號：原書腳註號為上標數字，逐頁自 1 起編，同頁數函共用一組序號。Vision 把上標讀成漢字旁的「'」「"」、不成對的彎引號、行末的「「」、單一「*」或數字本身。同一頁上，數字候選依值對本函在該頁的腳註頁序；其餘候選與尚未配到的腳註數目相等者依序配。配上者刪字並記 `noteRef`；配不上的「'」「"」、彎引號、行末「「」刪去，「*」與數字保留。
- 漢字右鄰的半形「.」：後接拉丁字母者（英文句末）與行首「一.」保留；後接空白者刪「.」留空白（空抬、署名與日期之間）；後接日期者改空白；其餘刪去。不改為「。」。
- 彎引號：成對者轉「」『』，英文字間的「’」是撇號，照留；依字形轉後全函不成對者，改依開收次序重派，重派後成對才採用。
- 英文行、英文段（拉丁字母多於漢字兩倍者）以上各條都不套。英文行的註號殘形另有一類：字母後緊接「'」「’」「"」而其後不是字母（「Pettiot',」），字尾為 s 者不算；本頁本函未配的腳註數目相等時才配，配不上照留。
- 英文段（`lang: 'en'`）另依 `fu_yizha_text.normalize_en()` 處理標點與空白，不改字母：
  - 全形標點改半形。中文片段照留：標點右鄰（略過空白）為漢字者；左側子句（至上一個句末標點或開括號）漢字多於拉丁字母之半者；左鄰漢字而該漢字詞前面不是英文者（「Hainan 海南島，already」的逗號改，「附：傅斯年致…」的冒號留）。括號內漢字多於字母與數字者、左鄰漢字而非夾在英文句中者，括號照留。「」『』只在無漢字的段改為 `"` `'`。
  - 空白：標點前不留空、後留一空；括號內側不留空，空括號寫「( )」（原稿留空）；數字間的 `,` `.` `:` 不加空；`“` 前、`”` 後接字母者補空；成對的直引號依開收補空；小寫詞後句點緊接大寫起首的詞（「Prof.Pioro」）補空；連續空白併為一個。
  - 序數上標誤讀：數字後緊接引號、下一詞為 century 者改為序數（「16" century」→「16th century」）；其餘不改。
  - 「Iam」「Ihad」等 I 後接 am、had、have、was、shall、will、hope、think、know 者補空（第 1 卷 PDF 237 頁圖作「I am,」）。
  - 併段時兩行之間：兩側都不是漢字或中文標點者補一個半形空格（「Tse-tung」接「& Co」），字母後的連字號（斷詞）、開引號開括號之後、斜線兩側不補。
- 頁碼漏進正文：整行是本頁頁碼（兩側可帶橫線、圓點，可截掉末位，如「-1868-」「- 186.」）者刪去；頁眉拆成兩框後剩下的單獨圓點行刪去。
- 辨讀錯字原則上不改。對 600 dpi 頁圖核過的個別錯字登在 `glyph-fixes.tsv`（卷、PDF 頁、範圍 body 或 note、含上下文的誤字串、正字串、依據），建置時只在該頁該範圍替換；`--check` 核每條的誤字串已不見、正字串在產物中。正字串可帶 `[編按N]`（N 為該頁腳註的頁序），表示 Vision 漏讀的註號，建置時在該處記 `noteRef`（2026-12-07 #1285「interval ( )¹」、#49「Pettiot¹」）。誤字串要寫到全書唯一（「李光字400」：第 2 卷另有「李光字君」）。2026-12-06 登 5 條：「朱邊先」「湯先」「遏先」三處為朱希祖字「逷先」（原書字形作「逷」），「餾先」為「騮先」，「導艇」為「雪艇」（王世杰字）。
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
| `parties` | 收發人的人物 P 號（函目 `people` 中有 sender 或 recipient 角色者） |
| `persons` | 正文提及而已判定的人物 P 號（函目 `people` 中 mentioned 且未標 ambiguous 者） |
| `notes` | 本函《遺札》編按全文（題下來源註與腳註），以換行接 |
| `holding` | 典藏：機構名（傅斯年檔案、朱家驊檔案等）、典藏號、朱檔舊號，以空白接 |
| `translation` | 本站譯文（見「譯文層」），段落以換行接，範圍與 `text` 相同（有附件者本函一筆只收第一個附件題之前，各附件入附件那一筆）；無譯文者為空字串 |

### 檢索分層（schemaVersion 2）

頂層另有 `layers`（`['title', 'parties', 'persons', 'body', 'translation', 'notes', 'holding']`，即報告命中層次的先後）與 `persons`（`{P 號: {name, forms}}`，`forms` 為該人在人物權威檔的全部稱呼，含本名、字號、外文名、職務稱謂；只收語料中出現過的人）。前端照下列順序比對，同一筆命中多層時報第一層：

| 層 | 比對對象 | 例 |
|---|---|---|
| title | `title` 含查詢詞 | 「傅斯年致朱家驊」 |
| parties | 查詢詞等於頂層 `persons[id].forms` 之一（異體字先用 `variants` 折合），且該 id 在本筆 `parties` | 查「騮先」：朱家驊的 forms 含騮先，命中朱家驊為收發人的各函 |
| persons | 同上，id 在本筆 `persons` | 查「騮先」：命中正文提到朱家驊（不論寫作騮先、朱部長或朱家驊）的各函 |
| body | `text` 含查詢詞 | 正文字面出現「騮先」者 |
| translation | `translation` 含查詢詞 | 查「伯希和」：命中英文函電中譯文寫到伯希和之處（原文為 Pelliot） |
| notes | `notes` 含查詢詞 | 編按 |
| holding | `holding` 含查詢詞 | 「301-01-09」 |

body 層就是 `text` 欄，沒有另立欄位，現行 `buildIndex()` 照舊可用。人物層用的是判定過的 id：同一稱呼對多人而判不了、或與常用詞同形而未連結的處所不進 `persons`，這些處所仍可由 body 層查到。

全站檢索的來源分層（`sourceType`）：`speech`（《朱家驊先生言論集》正文，即 search-corpus 的 `verified`、`draft`）、`front-matter`（卷首）、`chronology`（年表）、`external`（書外文獻）、`letter`（函電）。search-corpus.json 現行只有 `type`，對照如上；該檔日後補 `sourceType` 欄時照此填。

### 譯文層

第 1 至 3 卷的英文函電（段落標 `lang: 'en'`）另有中文譯文，與原文分層：原文 `t` 照錄不動，譯文由本站翻譯，前端標「本站譯」。

正本在 `translations/`：

| 檔 | 內容 |
|---|---|
| `v1.tsv`、`v2.tsv`、`v3.tsv` | 各卷譯文，一段一列。欄 `letter`（函號，即 `v<卷>.json` 的鍵）、`idx`（段在該函 `body` 中的序，0 起）、`src_sha1`（該段 `t` 以 UTF-8 計 sha1 的前 10 碼）、`zh`（譯文，單行，段內換行寫 `\n`）、`note`（譯者備註，不進公開投影）。缺卷的檔照常跳過 |
| `glossary-v<卷>.tsv` | 該卷譯名表，欄 `src`、`zh`、`source`（人名依人物權威檔，其餘依通行譯名，來歷寫在此欄）、`first_letter`（首見函號）。不進公開投影 |

譯文中段內有註號之處寫 `[註N]`，N 為原文該處 `noteRef` 的 `note` 值（`editorNotes` 陣列的序，0 起，不是畫面顯示的註號）；原文該段有幾個 `noteRef`，譯文就有幾個 `[註N]`。建置時把 `[註N]` 自譯文刪去，改記為 `tr.ann` 的 `noteRef`：位置為刪去後的譯文字串索引，`note` 同為 N，與原文 `ann` 的 `noteRef` 同形，前端掛同一條註。

公開投影在有譯文的段落加 `tr` 欄：

```json
{"t": "FU SSUNIEN", "lang": "en", "ann": [{"type": "noteRef", "start": 10, "end": 10, "note": 0}],
 "tr": {"zh": "傅斯年", "by": "本站譯", "ann": [{"type": "noteRef", "start": 3, "end": 3, "note": 0}]}}
```

`tr` 的鍵只有 `zh`、`by`（固定為「本站譯」）、`ann`（無註號者不出此鍵，且只准零寬 `noteRef`）。沒有譯文的段落不帶 `tr`。`search.json` 的 `translation` 層收各段 `tr.zh`，查中文可命中英文函電。

`--check` 對譯文層有四項：

1. `src_sha1` 與現行原文不符即報錯，列出函號與段序。原文改過（校字、重新切段）就要重譯，並更新該列。
2. `lang: 'en'` 的段沒有譯文，只報計數，不擋。第 1、3 卷譯畢之前，此數不為 0。
3. 譯文的 `[註N]` 與原文註號集合不一致即報錯。
4. 產物的 `tr` 與 `translations/` 不一致、譯文表有對不到原文段的列、檢索層與 `tr` 不符，一律報錯。

測試在 `test-fu-yizha-public.py`：單元（`[註N]` 轉換、sha1、譯文表讀取）與十一項反向測試，其中一項為缺譯只計數、不擋。

### 編者補字【】

《遺札》編輯凡例第十條：「至於明顯為錯字、衍文等（尤其是抄件），在正文出以腳註；佚文逕補於正文內，並加【】括符」（第 1 卷 PDF 12 頁圖，書頁 viii）。第十二條另規定污損或無法辨認的字以方框符號表示，與【】是兩種記號。正文中的【】因此是編者補入的字，文字層照錄括號，以 `supplied` 標註區間。

全書 97 處（`supplied-registry.tsv` 逐字登記）：

| 種類 | 處數 | 例 |
|---|---|---|
| 緊接電報號碼數字之後（`role: cable`） | 46 | 14496【究】 36、二九八〇【歷】 6、0670【史】 4 |
| 表圖標籤（`role: label`） | 4 | 【表一】【表二】（#20）、【附圖一】【附圖二】（#386） |
| 其餘 | 47 | 「一、必與學生約，不胡亂管事，【二】、必與教員約」、「研【究】的範圍」、「國【外】的地勢」 |

電報首的「14496【究】」「二九八〇【歷】」：凡例沒有說明這串數字，頁圖（第 1 卷 PDF 413、468、522）可見數字與【究】並排印在電文發往地之後，位置與「上海。究。杏佛兄」（#157，無數字、無括號）相同。數字是否為電報掛號、【究】是否為編者所補的略稱，凡例與頁圖都沒有明文，本站只標位置關係（`role: cable`），不替它下定義。

`--check`：正文每處【…】都有 `supplied` 標註，反之亦然；括號內文字必須登記於 `supplied-registry.tsv`，處數不得多於登記數；全書少於 50 處即報錯。

### 電報日期（韻目代日）

電報日期以韻目代日：前十五日用《平水韻》上平聲韻目，其後用上聲、去聲韻目，三十一日用「世」或「引」；三十日按規律用「陷」，軍中忌用而改「卅」。表依中華民國交通部《國內電報規則》與《電報新編》所載，經維基百科「代日韻目」條轉引核對；同一日的平、上、去聲字並收：

| 日 | 字 | 日 | 字 | 日 | 字 |
|---|---|---|---|---|---|
| 1 | 東董送 | 12 | 文吻問 | 23 | 庚漾梗 |
| 2 | 冬腫宋 | 13 | 元阮願 | 24 | 青敬迥 |
| 3 | 江講絳 | 14 | 寒旱翰 | 25 | 蒸徑有 |
| 4 | 支紙寘 | 15 | 刪删潸諫 | 26 | 尤宥寢 |
| 5 | 微尾未 | 16 | 先銑霰 | 27 | 侵沁感 |
| 6 | 魚語御 | 17 | 蕭篠嘯 | 28 | 覃勘儉 |
| 7 | 虞麌遇 | 18 | 肴巧效 | 29 | 鹽豔艷豏 |
| 8 | 齊薺霽 | 19 | 豪皓號 | 30 | 咸陷卅 |
| 9 | 佳蟹 | 20 | 歌哿箇 | 31 | 世引 |
| 10 | 灰賄隊 | 21 | 麻馬禡 | | |
| 11 | 真軫震 | 22 | 陽養 | | |

程式表在 `fu_yizha_text.py` 的 `_DAY_GROUPS`。標註規則：函目文件形式含「電」的主函，最後一段末「。」之後的單字（可帶「代日」、括號與括號內日數，如「斯年。代日（皓）。」），字在上表者標 `dateCode`，`day` 取表。附件、非電報的函、段中的日期字（#218「叁百元儉已送去」之類）不標。月份的地支（子丑寅卯⋯⋯）不標。標註只加不改，原文字符不動。

全書標 59 處。與函目所印日相符 56 處，不符 3 處（#212 效＝18 而目次印 3 月 19 日，#808 宥＝26 而目次印 10 月 20 日，#1139 佳＝9 而目次印 12 月 10 日），不符的照標，不改目次。表外的末字（口、囗、图、團、完、酉、卯等）不標，列入待核。

### 公開投影的已知限度

- 註號配對依 `editor-notes.tsv` 的頁內次序；腳註漏抽、兩條抽成一條或歸屬錯的頁，註號配不上，候選照上列規則刪或留。
- 腳註混入正文：2026-12-07 改 `split_page()` 後，以「註號＋編者用語」開段的正文段全書量為 0（成因與前後計數見 `engineering/LOG.md` 同日條）。`--check` 擋正文段以「註號＋編者用語」或無號的「原稿此處」「抄者註」開段，編者用語取 `build-fu-yizha-holdings.py` 的 `NOTE_TERMS`，與腳註區判準共用。
- 英文段 `--check`：無漢字的英文段不得有全形標點；兩側皆拉丁字母的全形標點上限 0；`“` `」` 緊貼字母即報錯；「數字＋引號＋century」殘留即報錯；英文段少於 900 段報錯（lang 標記壞掉時檢查不至於空轉）。辨讀錯字（rn 讀作 m 之類）不在檢查之內：以詞表掃候選，看過頁圖的登 `glyph-fixes.tsv`。
- 表格頁（#891 帳目、#1281 薪俸表）仍是逐列併成的字串，表格結構待定。
- 人物比對的已知錯誤類型：二字字號與常用詞同形（「不敬之」的敬之、「經傳子書」的子書）而言論集語料出現不足 3 次者，不會被標 homograph，照連結；抽核查出的兩形已登 `homograph-review.tsv`。近史所異名取自以本名查得的條目，同名異人未逐一核。
- 「！」「•」等辨讀雜訊、表格頁（如 #891 帳目）的版面不處理。

## 人物權威檔（data/materials/register/）

| 檔 | 內容 | 產生方式 |
|---|---|---|
| `persons.tsv` | 一人一列：`id`（P 號）、`name`（本名，取書末索引或對照表的寫法；外國人取對照表的全名）、`kind`（中文、外文）、`mhpeople`（近史所人物系統 peopleId）、`cbdb`、`wikidata`、`viaf`、`sources`、`status`（ok、待核）、`note` | `engineering/scripts/build-persons.py` 產生；id 一經指派不改，重建時依本名比對沿用，新人接續編號 |
| `person-names.tsv` | 一個稱呼一列：`person_id`、`form`、`type`、`from`、`to`、`scope`、`source`、`ambiguous`、`note` | 同上，不手改 |
| `person-names-manual.tsv` | 人工增補：職務稱謂與任期、限某函的稱呼（如 #681「汪先生」）、類別更正 | 人工 |
| `homograph-review.tsv` | 二字稱呼與常用詞同形與否的逐形判定 | 人工（主對話看言論集上下文） |
| `mhpeople.tsv`、`mhpeople-offices.tsv` | 近史所人物系統以本名查得的 peopleId 與異名；《國民政府職官年表》細目 | `engineering/scripts/fetch-mhpeople.py`，原始回應在 `data/raw/web/mhpeople/`（不進版控） |
| `wikidata.tsv` | Wikidata Q 號與其上的 VIAF（P214）、CBDB（P497） | `engineering/scripts/fetch-wikidata-persons.py` |

人物的來源依序為書末索引、書末對照表的參照對象、函目收發方、言論集索引線 `names.tsv`。外國人在索引作「姓, 名」，在對照表作全名，以去空白、去變音後的比對鍵併為一人；函題寫的是對照表收錄的譯名（伯希和、史祿國）者併入其人。函目與書末索引字形不同的兩人（徐金涑／徐金湶、朱僕／朱偰）登在程式 `REL_ALIAS`，函目寫法記為「異寫」。

`names.tsv`（言論集索引線，17 人）保留原有欄位與比對式，末欄 `person_id` 指向本檔；本檔是索引線與太湖子線共用的人物表。names.tsv 的欄位沿用翻譯倉 Register 的格式，帶比對式、篇號與 gloss，屬於該線的出現處判定，所以不併入本檔。

`type` 為封閉集合：本名、異寫、稱號（書末對照表所收；凡例作「字號、暱稱、謔稱、外文姓名」，原表未分字、號、暱稱）、字、號、別名、筆名、異名（近史所人物系統所列，未分類）、簡稱、敬稱（稚老、沅老這類字的首字加老、翁）、譯名、外文名、職務稱謂、親屬稱謂。職務稱謂的 `from`、`to` 必填，寫 YYYY、YYYY-MM、YYYY-MM-DD 或「不明」；其他類別不填。`scope` 有值者只在該函（或言論集篇號）比對。

`ambiguous` 以「;」分隔：`multi:<P 號,…>` 同一形式另對他人；`short` 單字；`homograph:<次數>` 與常用詞同形（二字形式在言論集語料出現 3 次以上者逐形看上下文判定，判定在 `homograph-review.tsv`；抽核查出的誤連形式也登在那裡）。

外部識別碼：Wikidata 以本名查，候選須為人、標籤等於本名，且其別名含本人另一個稱呼，恰一筆相合才收；VIAF、CBDB 只取該條目上的屬性。CBDB 不以姓名直接查：試查時「朱家驊」得到 1854–1926 年的同名異人。

## 人物比對

規則在 `engineering/scripts/fu_yizha_persons.py`，單元測試在 `test-fu-yizha-public.py`。

1. 全部稱呼形式精確比對，中文最長優先、不重疊，拉丁字母形式前後不接字母。字號類（稱號、字、號、異名、敬稱）另生冠姓形（騮先 → 朱騮先），「李濟之」因此整串歸李濟，不再只命中前兩字。
2. 不進正文比對的形式：單字、不足三個字母的拉丁字母形式、只出自近史所而與常用詞同形者、只出自近史所的單詞拉丁字母異名（George、Kung-chao）。這些形式仍留在權威檔，供檢索層用。
3. 職務稱謂依函的日期（目次年份分組加所印月日）與任期判定：落在任期內才連結；任期外不標；任期或函的日期不足以判定者標 ambiguous。
4. 同一形式對多人：收發人之一者勝；否則本函正文另見其本名者勝；仍判不了者標 ambiguous，給 `candidates` 不給 `id`。
5. 與常用詞同形者、只出自近史所的二字異名：後接敬稱（先生、兄、公、君、老、師等），或前一字不是漢字（段首、標點、空白之後），才連結；否則標 ambiguous。

## 函電關係網（data/processed/fu-yizha/network.json）

`build-fu-yizha-public.py` 與函目一起產生。頂層 `edgeTypes`（型別 → [起點種類, 終點種類]）、`nodes`（`letter` 函號陣列、`person` `[{id, name}]`、`holding` `[{id, kind, institution, holding, oldId}]`、`topic` slug 陣列）、`edges` `[{type, source, target, ground}]`，`ground` 寫成邊的原文依據。

| 型別 | 兩端 | 來源 |
|---|---|---|
| sender、recipient | 函 → 人 | 函目收發方；ground「函題」 |
| mentioned | 函 → 人 | 正文中已判定、未標 ambiguous 的稱呼；ground「正文」 |
| encloses | 函 → 函 | 函目附件（主號 → 附件號）；ground 為附件標記 |
| replyTo、forwards | 函 → 函 | `zhu-relations.tsv` 的 reply_to、forwarded 寫明發信人與月日，函目中該人致本函發信人、月日相同者恰一函，才成邊 |
| heldAt | 函 → 典藏 | `holdings.tsv`；典藏節點 id 為「kind:典藏號」 |
| topic | 函 → 主題 | `letter-topics.tsv`；topic_id 取 `data/derived/subjects.json` 的 slug |

`--check` 核型別屬封閉集合、兩端節點存在且種類相符、每邊有依據。
