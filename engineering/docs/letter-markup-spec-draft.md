# 書信語意標記規格（草案 0.1）

| 項 | 內容 |
|---|---|
| 狀態 | 草案，待站主定案（第 13 節 17 項待決） |
| 日期 | 2026-12-07 |
| 對象 | 《傅斯年遺札》函電（資料倉 `data/materials/fu-sinian-yizha/`、`data/processed/fu-yizha/`），主號 1,286 函、附件 148 件 |
| 範圍 | 書信結構、表格、人名以外的實體、與 TEI P5 的對照、統計查詢形狀 |
| 不含 | 不改資料、不改建置腳本（`build-fu-yizha-public.py` 另有他人施工）；樣本與樣本自檢程式放 `letter-markup-samples/` |
| 樣本 | 七函，第 14 節。樣本內的 `body` 是 2026-12-07 自 `v1.json`–`v3.json` 取出的快照，自帶文字層，自檢不連資料倉 |
| 底稿 | 現行格式正本 `data/materials/fu-sinian-yizha/README.md`「正文段落的 standoff 標註」 |

## 1 決策摘要

| 決策 | 內容 | 理由 |
|---|---|---|
| 文字層不動 | `t` 照現狀，標記只加不改 | 搜尋語料、incipit、人物 `ann` 都依賴現有字串與偏移 |
| 仍是 standoff | 新增函級 `markup` 欄，與每段 `ann` 並存 | 書信結構跨段（結尾敬辭起於上一段段尾，祝頌語在下一段），段內 `ann` 表示不了 |
| 人工標記以引文錨定 | 來源檔 `markup/<函號>.json` 用「引文＋第幾次出現」定位，建置時換算成偏移 | 辨讀稿仍在校字，偏移會失效；`site-notes/` 已用同一做法 |
| 表格另立資料形狀 | `markup.tables[]`，列、欄、儲存格、表頭、跨頁重複、合計列；每列記回文字層的切片 | 文字層的表格是 OCR 串成的長段，儲存格邊界已丟失；列切片讓原文順序可回推 |
| 缺席明寫 | 每函登記檢查過哪些層（`coverage`）與確認沒有的型別（`absent`） | 統計分母要知道「沒標」與「確實沒有」的差別 |
| 排印本與原件分開記 | 敬空與抬頭有 `print` 與 `orig` 兩欄，預設 `orig: "unchecked"` | 《遺札》凡例第六條把原件的空一字與抬頭一律排成空一字 |
| 型別為封閉集合 | 登記表加詞彙表，建置檢查拒收未登記者 | 與現行 `ANN_TYPES` 同一紀律 |

## 2 現況與缺口

### 2.1 現行標註

`pageBreak`、`noteRef`、`person`、`attachmentHeading` 四型，每段 `{t, lang?, ann?}`，偏移為段內 UTF-16 索引。

### 2.2 與書信結構有關的資料事實

| 事實 | 數量 | 取得方式 |
|---|---|---|
| 主號、附件 | 1,286、148 | `index.json` |
| 文件形式（主號） | 無標記 672、抄件 289、電 207、打字件 48、電稿 21、稿 15、殘 10 | `index.json` 的 `form` |
| 含英文段的函 | 112，其中以英文為主者（`index.json` 的 `lang: en`）79 | 段 `lang: 'en'` |
| 帶附件的主號 | 98 | 正文內有 `attachmentHeading` |
| 首段冒號前 16 字內有稱呼行的中文函 | 1,047 | 正則粗估，非標註結果 |
| 其中稱呼行含提稱語詞者 | 355（左右 200、賜鑒 66、大鑒 37、尊鑒 12、道鑒 10、惠鑒 9、台鑒 8、勛鑒 7） | 同上 |
| 帶「〔表」標記的函 | 1（#1281）；#891 帳目等版面亦為表，未帶標記 | 正文掃描 |
| `〔弟〕` 側書記號 | 只見於 #681（唯一已有校訂稿者，`texts/681.txt`） | 同上 |
| 全形空格 U+3000 | 公開文字層只見於 #681（敬空、署名縮進）與 #1281（「主席」「紀錄」兩欄間距） | 同上 |
| 漢字之間的半形空格 | 868 函的辨讀稿有（Vision 辨讀的敬空、缺字與欄距混在一起） | 同上 |

### 2.3 缺口

| 需求 | 現行能否表示 | 原因 |
|---|---|---|
| 稱謂、提稱語、啟事敬辭、結尾敬辭、祝頌語、署名、日期 | 否 | 無對應型別；跨段範圍無處登記 |
| 附件內再有信件結構（抄件嵌套） | 部分 | `attachmentHeading` 只標題；附件範圍靠「至下一個附件題之前」 |
| 批示、簽署、自註、側書 | 否 | 無型別；#1282 的批示在編者註字串內，不在正文 |
| 敬空與抬頭的原件狀態 | 否 | U+3000 只存在字串裡，無屬性 |
| 表格 | 否 | 文字層把表串成長段（#1281 表二為數個長段，單段最長約 370 字） |
| 機關、地名、職務、書名 | 否 | 只有 `person` |
| 「檢查過而沒有」 | 否 | 無覆蓋登記 |

## 3 設計原則

| # | 原則 | 落實 |
|---|---|---|
| 1 | `t` 不改 | 標記只加欄位；辨讀錯字照現行 `glyph-fixes.tsv` 處理，與本規格無關 |
| 2 | 標記是引文錨定的人工資料，偏移是建置產物 | 來源檔不存偏移；建置失敗條件見第 11 節 |
| 3 | 人工與規則同格式，`by` 欄區分 | `by`：`human`、`rule`、`image`（看過頁圖） |
| 4 | 已確認與推定分開 | `cert` 欄只在非確定時出現；`yearBasis` 說明日期的年從哪來 |
| 5 | 封閉詞彙 | 型別、列舉值各登記一處；新增只改登記表 |
| 6 | 前端只讀標記，不解讀文字 | 建置產出展平後的段內片段；前端程式為框架無關的 `.js` 模組（my-canvas-lab 的 Vue 遷移前規則亦如此要求） |
| 7 | 能轉 TEI | 第 9 節逐型別對照；偏離處寫明理由 |

## 4 資料模型

### 4.1 檔案與流向

| 層 | 路徑（建議） | 寫者 | 備註 |
|---|---|---|---|
| 來源標記 | `data/materials/fu-sinian-yizha/markup/<函號>.json` | 人工，加規則預標 | 引文錨定，無偏移 |
| 詞彙表 | `data/materials/fu-sinian-yizha/markup/vocab.tsv` | 人工 | 提稱語、祝頌語、結尾敬辭、稱謂詞的正規形與類別 |
| 實體登錄 | `data/materials/register/orgs.tsv`、`places.tsv`、`works.tsv`（職務見第 8 節） | 建置產生加人工 | 格式仿 `persons.tsv` |
| 公開產物 | `v1.json`–`v3.json` 每函新增 `markup` 欄 | 建置 | 含偏移、含 `tables` |
| 統計事實表 | `data/processed/fu-yizha/address-facts.json`（第 10 節） | 建置，自 `markup` 展平 | 不手改 |

### 4.2 座標

| 項 | 規定 |
|---|---|
| 位置 | `[p, o]`：`p` 為欄位內的段序（0 起），`o` 為段內 UTF-16 偏移，與現行 `ann` 的 `start` 同義 |
| 區間 | 半開，`start` 含、`end` 不含；`start == end` 為零寬 |
| 欄位 | `field` 缺省為 `body`；`editorNotes` 時 `p` 為編按陣列序，文字取該條的 `text`。批示寫在編者註內（#1282），所以標記必須能指進註文 |
| 跨段 | `start` 與 `end` 的 `p` 可不同。結尾敬辭起於段尾、署名在最後一段，容器型別（`closer`、`attachment`、`table`）都跨段 |

### 4.3 span 通用欄位

| 欄 | 必備 | 內容 |
|---|---|---|
| `id` | 是 | 函內唯一；人工指定者（被引用的）用 `e1`、`a1` 一類，其餘建置補 `sN` |
| `type` | 是 | 第 5、8 節登記的型別 |
| `start`、`end` | 是 | 見 4.2 |
| `field` | 否 | 缺省 `body` |
| `by` | 是 | `human`、`rule`、`image` |
| `cert` | 否 | 非確定時的說明，如「依『榮膺副揆』推定」「未核」 |
| `note` | 否 | 人工備註，不進公開面 |
| `q` | 否 | 除錯用，等於範圍內字串；樣本帶，公開產物不帶 |
| 型別專屬欄 | 依型別 | 見各表 |

### 4.4 巢狀

任兩個 span 必須完全包含或完全不相交，不得部分重疊。範圍相同者按固定次序視為外內：`table` > `attachment` > `opener` > `salute` > `appellation` > `closer` > `signed` > `dateline`，其餘依 `start` 與長度。人物 `ann` 在另一層，不受此限（`person` 可落在 `appellation` 內）。

### 4.5 來源檔的錨定形式

來源檔不寫偏移，寫引文：

```json
{ "type": "ticheng", "q": "左右", "occ": 1, "in": "騮先吾兄左右：", "form": "左右", "norm": "左右", "class": "attendant", "by": "human" }
{ "type": "closer", "from": "專此，敬叩", "to": "廿八年", "toEnd": "para", "by": "human" }
```

| 欄 | 內容 |
|---|---|
| `q`、`occ` | 引文與它在該函（欄位）內第幾次出現；`occ` 缺省 1 |
| `in` | 選填，較長的上下文，用來把 `q` 限定在其中；兩次出現都在上下文內者建置失敗 |
| `from`、`to` | 容器型別：自 `from` 引文起點至 `to` 引文終點；`toEnd: "para"` 延至該段段末 |
| 失敗條件 | 引文找不到、`occ` 超出、`in` 不唯一，一律建置失敗，與 `site-notes/` 的 anchor 檢查同 |

### 4.6 函級欄位

```json
"markup": {
  "schema": "letter-markup/0.1",
  "status": "draft",
  "coverage": ["struct", "address", "honor", "entity", "table"],
  "absent": [ { "scope": "1281", "type": "ticheng" } ],
  "spans": [ ... ],
  "tables": [ ... ]
}
```

| 欄 | 內容 |
|---|---|
| `status` | `auto`（只有規則預標）、`draft`（人工標過未覆核）、`checked`（第二人或看頁圖覆核）。函未帶 `markup` 即未標 |
| `coverage` | 本函檢查過的層：`struct`（書信結構）、`address`（稱謂與署名）、`honor`（敬空與側書）、`entity`（機關地名職務書名）、`table` |
| `absent` | 已檢查確認沒有的型別，`scope` 為部分的函號（主函、附件 `1091-1`）。附件為抄件或信件者各自登記；紀錄、清單等非信件附件不登記 |

### 4.7 與現行 `ann` 的關係

| 現行型別 | 處理 |
|---|---|
| `pageBreak`、`noteRef`、`person` | 不動，仍在每段 `ann` |
| `attachmentHeading` | 不動；`attachment` span 的 `start` 必須等於對應附件題段的段首，建置檢查此條 |
| 人物 | `appellation` 內的人名由既有 `person` 標出，`appellation` 另記 `addressee`（P 號，取自函目收發人），兩者不重複標偏移 |

### 4.8 前端投影

建置把 `spans` 展平為每段的片段序列，前端只需拼接：

```json
{ "p": 3, "runs": [ { "text": "專此，敬頌", "open": ["s14"], "close": [] }, ... ] }
```

| 項 | 規定 |
|---|---|
| 跨段 span | 在各段切成片段，帶 `cont`，取值 `start`、`mid`、`end` |
| 表格 | `table` span 範圍內的段不輸出為段落，改輸出 `tables[id]`；原段保留在 `body` 供搜尋與回推 |
| 敬空 | `honorSpace` 範圍內的 U+3000 照原字輸出，前端依 `print` 與 `orig` 決定顯示（排印本空一字；`orig` 已核者可改顯示抬頭） |
| 側書 | `selfTerm` 帶 `sidewritten: true` 者，前端以小字偏下顯示；括號 `〔〕` 為辨讀稿記號，由 `marker` 欄說明，顯示時略去 |
| 模組 | 展平與表格渲染的邏輯寫成 `.js` 框架無關模組，Vue 元件只渲染 |

### 4.9 譯文層

段物件另有 `tr: {zh, by: "本站譯", ann}`（譯文層已定案格式），`tr.ann` 是譯文自己的標註。規定如下：

| 項 | 規定 |
|---|---|
| 座標 | `markup` 的偏移只指向 `t`（與編按 `text`）；不指進 `tr.zh` |
| 結構角色 | 英文信的段落角色（`salute`、`closer`、`signed` 等）由段序對應，譯文段隨同一段顯示同一角色；譯文內不另標結構 |
| 預留 | `field: "tr"` 保留，現不使用；若要在譯文標人名以外的實體，另案增 `tr.markup` |
| 統計 | 事實表一律取原文 `t` 的標記，不取譯文 |

## 5 書信結構

型別的範圍都以引文錨定；每型別一列。TEI 欄的網址前綴為 `https://tei-c.org/release/doc/tei-p5-doc/en/html/`，書信結構見該文件 DS 章 §4.2.2「Openers and Closers」、§4.2.3「Arguments, Epigraphs, and Postscripts」、§4.3.2「Floating Texts」。

| 型別 | 中文 | 範圍 | 專屬欄（必備者加星） | TEI |
|---|---|---|---|---|
| `docNumber` | 發文字號、編號 | 如「〈38〉台字第二號」整串 | `kind`\*：`outgoing`、`received`、`catalogMark`；`year`、`calendar`、`bracket` | `<idno>`（ref-idno.html） |
| `opener` | 起首區 | 自編號、電報首或稱謂，至冒號止 | 無 | `<opener>`（ref-opener.html） |
| `telegramHead` | 電報首 | 「急。廣州。」 | `priority`\*、`toPlace`\* | `<seg type="telegram-head">` |
| `addressLine` | 收信地址行 | 西式信的受信人與地址 | `recipient`\*（P 號）、`recipientBasis` | `<address>`、`<addrLine>`（ref-address.html） |
| `salute` | 稱呼語組 | 稱謂加提稱語，含冒號 | `addressee`\*（P 號） | `<salute>`（ref-salute.html） |
| `appellation` | 稱謂 | 如「騮先吾兄」「朱副院長騮先兄」 | `addressee`\*、`parts`\*、`termClass`\* | `<persName>` 加 `<roleName>`，置於 `<salute>` 內 |
| `ticheng` | 提稱語 | 如「左右」「道鑒」「台鑒」 | `form`\*、`norm`\*、`class`\*（`attendant`、`view`、`seat`） | `<seg type="ticheng">`，TEI 無對應元素 |
| `openingFormula` | 啟事敬辭 | 如「敬啟者」 | `form`\*、`norm` | `<seg type="opening-formula">` |
| `closer` | 結尾區 | 自結尾敬辭起，至署名與日期止 | 無 | `<closer>`（ref-closer.html） |
| `closingFormula` | 結尾敬辭 | 如「專此，敬頌」「此致」「佇候鈞命」 | `form`\*、`norm` | `<seg type="closing-formula">` |
| `wish` | 祝頌語 | 如「道安」「日安」「研安」；西式的 Your Obedient Servant | `form`\*、`norm`\* | `<salute>` 置於 `<closer>` 內（Guidelines 示例即如此用） |
| `addresseeTail` | 後置受文者 | 如「此致」之後的「總辦事處」 | `addressee`\* | `<seg type="addressee-tail">` |
| `enclosureNote` | 附件說明 | 如「坿件如文」 | `targets`\*（附件函號陣列） | `<seg type="enclosure-note">` |
| `postscript` | 附言 | 署名日期之後的又、再啟、備註 | `position`\*、`marker`、`refs` | `<postscript>`（ref-postscript.html） |
| `signed` | 署名區 | 自稱、名、末啟詞 | `signer` 或 `signers`\*（P 號）、`selfTerm`、`endTerm`、`indent`、`placeholder` | `<signed>`（ref-signed.html） |
| `selfTerm` | 自稱 | 「弟」「學生」「後學」 | `form`\*、`position`\*（`body`、`signed`）、`sidewritten`、`marker` | `<seg type="self-term">`；側書加 `<hi rend="sidewritten">` |
| `signature` | 名 | 「斯年」「余又蓀」 | 無 | `<persName>`，置於 `<signed>` 內 |
| `endTerm` | 末啟詞 | 「上」「叩」「敬啟」「拜上」 | `position`\*、`norm` | `<seg type="end-term">` |
| `dateline` | 日期 | 見 5.3 | `printed`\*、`calendar`\*、`precision`\*、`when`、`yearBasis`、`decode` | `<dateline>` 內 `<date when calendar>`（ref-dateline.html） |
| `attachment` | 附件 | 自附件題至該附件末 | `attId`\*、`label`\*、`docForm`\*、`own`、`copyOf` | `<div type="enclosure">`；自成信者用 `<floatingText>`（ref-floatingText.html） |
| `field` | 欄位（紀錄、清單的「時間：」之類） | 取值部分 | `key`\*、`label`\* | `<list type="gloss">` |
| `section` | 小節 | 「討論事項」「決議」 | `key`\*、`label`\* | `<div>` 加 `<head>` |
| `endorsement` | 批示、簽署 | 批示全文，含簽名與日期 | `kind`\*、`hand`、`seq`、`replyTo`、`place`、`date`、`when`、`mark` | `<add place hand>` 或 `<note type="endorsement">`（Guidelines 第 11 章，ref-add.html） |
| `authorNote` | 自註、抄者註 | 作者自加的註，或抄件抄錄者、繕稿者的註；多數載於《遺札》編者註內（`field: "editorNotes"`） | `place`\*（`lineHead`、`pageHead`、`lineEnd`、`interlinear`、`margin`、`parenthetical`）、`resp`\*（`author`、`copyist`、`scribe`）、`anchor`（`{noteRef: n}`） | `<note place resp="#author">`（ref-note.html） |
| `honorSpace` | 敬空、抬頭 | U+3000 或辨讀稿空格那一個字元 | 見第 6 節 | `<space quantity="1" unit="chars">`（ref-space.html）；抬頭另以被敬字加 `<hi rend="raised">` |

### 5.1 稱謂與提稱語的切分

| 例 | 稱謂 | 提稱語 | `parts` |
|---|---|---|---|
| 騮先吾兄左右（#681） | 騮先吾兄 | 左右 | name 騮先、term 吾兄 |
| 孟真先生道席（#1091 附一） | 孟真先生 | 道席 | name 孟真、term 先生 |
| 叉蓀吾兄大鑒（#1091 附二） | 叉蓀吾兄 | 大鑒 | name 叉蓀、term 吾兄（「叉」疑為「又」之誤讀，待頁圖） |
| 適之先生（#38） | 適之先生 | 無 | name 適之、term 先生 |
| 朱副院長騮先兄（#1282） | 全串 | 無 | surname 朱、post 副院長、name 騮先、term 兄 |
| Sir（#49） | Sir | 無 | name null、term Sir |
| 敬啟者（#1281） | 無 | 無 | 以 `openingFormula` 標 |

稱謂指稱收信人，以關係詞（兄、先生、吾師）收；提稱語是請對方覽閱的敬語（鑒、席、左右），兩者以此分界。`termClass` 取值：`brother`、`sir`、`master`、`post`（只稱職銜）、`kin`、`bare`（直稱名或字號）、`other`。初表為暫定，第 13 節第 5 項請站主定。

### 5.2 署名

`signed` 範圍自自稱起至末啟詞止，不含日期。`selfTerm`、`signature`、`endTerm` 為其內的子段，可只標屬性不標子段（見第 13 節第 4 項）。`signers` 用於複數署名：#1281 署「傅〇〇、余〇〇、姜〇〇敬啟」，姓名在排印本印作〇〇代字，`placeholder: "〇〇"`，`signers` 取自函目收發人，`signersBasis: "heading"`。署名行前的 U+3000 縮進記為 `indent`（#681 為 4），不算敬空。

### 5.3 日期

| 欄 | 取值 |
|---|---|
| `printed` | 照印，如「一月十六日，廿八年」「已元」「Oct. 8th, 28.」 |
| `calendar` | `minguo`、`gregorian`、`telegraphic`（韻目代日）、`ganzhi`、`lunar`、`unstated`（只印月日，未註紀年法） |
| `precision` | `day`、`month`、`year`、`month-day`（印有月日而年缺）、`undated` |
| `when` | ISO 日期；年不可得則 null |
| `yearBasis` | `printed`、`printed-2digit`、`toc`（取目次年份分組）、`attachment-heading`（取附件題所印年）、`inferred` |
| `decode` | 電報日期的解碼說明。#1282「已元」：已＝巳，地支代月，第六位為 6 月；元＝韻目代日，13 日。結果與函目所印 6 月 13 日相符，記於 `decodeCheck` |

`when` 是標記層的讀法，與目次年月日不一致時，兩者並列由站主裁定，不自動覆寫 `letters.tsv`。

實作註記（2026-12-08，公開投影 `ann` 已先行，與本節的差異）：公開投影以 `ann` 型別 `dateCode` 標電報末單字日期，只帶 `day`（1–31，取韻目代日表，表在 README「電報日期（韻目代日）」節），區間為該字；不帶 `calendar`、`precision`、`when`、`yearBasis`、`decode`。`printed` 即區間文字，`calendar` 恆為 `telegraphic`。月份的地支（子丑寅卯⋯⋯）不標，`when` 與年月的推算仍留給本節的標記層。全書 59 處，與函目所印日相符 56、不符 3（#212、#808、#1139），不符者照標。標記層日後改以引文錨定時，由 `dateCode` 的區間與 `day` 預標，其餘欄位補上。

### 5.4 附件與嵌套

| 情形 | 標法 | 樣本 |
|---|---|---|
| 附件為非信件（紀錄、清單、表） | `attachment`，`own: false`；內部用 `field`、`section`、`table` | #1281 附一、附二 |
| 附件為抄件信 | `attachment`，`own: true`，`docForm: "抄件"`，`copyOf: {sender, recipient, date}`；內部有完整的 `opener` 至 `dateline` | #1091 附一、附二 |
| 附件內再有附件 | `attachment` 巢狀，`attId` 取函目號 | 現有資料未見；規格允許 |
| 主函的附件說明 | `enclosureNote.targets`；附言引用附件用 `postscript.refs` | #1281「坿件如文」、#1091「余、林信函乞惠還」 |

函目已為每件附件立獨立列（`1091-1`），本規格不改此點：附件正文仍在主函 `body`，標記以範圍區分。

### 5.5 批示與簽署

批示的載體隨資料而異：#1282 的批示在《遺札》頁尾編者註內，以 `field: "editorNotes"` 標；若日後遇到批示印在正文的函，同型別標在正文。一函多條批示以 `seq` 排序，`replyTo` 指向前一條的 `id`，形成鏈：

| 欄 | #1282 的三條 |
|---|---|
| `hand` | P0043 朱家驊、P0116 杭立武、P0043 朱家驊 |
| `kind` | 批示、覆示、批示 |
| `date` | 「十五」「六、十八」「廿二」；`when` 只在月日齊全者給（第二條 1949-06-18） |
| `mark` | 第三條末的「行」 |
| `place` | 第一條「頂首」記 `head` |

#1281 附一末的「又蓀 二、八」為簽署（`kind: "sign-off"`），`hand` P0051，`target` 指向 `a1`。

### 5.6 自註、行首自註與抄者註

《遺札》編者把作者的自註錄在頁尾註或題下來源註，註文以「行首自註：「…」」「首頁自註：「…」」起頭。編者註（`editorNotes`）中，註文含「行首自註」者 220 條（`kind: footnote`），其中 67 條在正文找不到對應的 `noteRef`（註號配對漏失，如 #17 註 3）；另有「頁首自註」62 條、「行末自註」4 條、「首頁自註」2 條、「抄者註」7 條、「繕稿者註」1 條（皆為註文字串計數，未逐條核）。

| 項 | 標法 |
|---|---|
| 行首自註 | `authorNote`，`field: "editorNotes"`，範圍為註文內「」中的自註本文，`place: "lineHead"`，`resp: "author"`；`anchor.noteRef` 取該註在正文的註號位置，無 `noteRef` 者 `anchor: null` |
| 首頁自註、頁首自註、行末自註 | 同上，`place` 依序為 `pageHead`、`pageHead`、`lineEnd`（頁首、首頁兩詞是否同義待核，見第 13 節第 9 項） |
| 抄者註、繕稿者註 | 同型別，`resp` 為 `copyist`、`scribe` |
| 括號自註 | 正文內作者以括號自加的話，`place: "parenthetical"`，`resp: "author"`（#38 兩處） |

樣本 #13 有行首自註一條（註 6，錨點為正文 `noteRef` 6）與首頁自註一條（來源註內，無 `noteRef`）。

### 5.7 正文與整函抄件

| 項 | 規定 | TEI |
|---|---|---|
| 正文 | 函本體中 `opener` 終點至 `closer` 起點之間（不含附件）。不標 span，由建置導出，供統計字數與渲染 | `<div>` 內的 `<p>`，位於 `<opener>` 與 `<closer>` 之間 |
| 整函抄件 | 主號 `form` 為抄件者 289 函（`index.json`），文件形式由函目表示，標記層不重複；函內的結構標記照常標 | `<correspDesc>` 外另以 `<note type="copy">` 記形式，轉出時由函目產生 |
| 附件為抄件 | 見 5.4 | `<floatingText>` |

## 6 敬空、抬頭與側書

### 6.1 兩種來源，兩種字元

| 來源 | 字元 | 現況 |
|---|---|---|
| 校訂稿 | U+3000 | #681 有 35 個：署名縮進 4、署名與日期間隔 1、敬空 30 |
| 辨讀稿 | 半形空格，與 Vision 的欄距、缺字空格混在一起 | 868 函有漢字間空格；#38 的「即 先生」屬敬空 |

U+3000 兼作敬空、署名縮進、欄距（#1281 的「主席：余又蓀　紀錄：蕭綸徽」），所以不能由字元推型別，必須用 `honorSpace` span 標出敬空。#681 的 30 個由規則預標（空格後接 `手示、手書、示、命、代、兄、蔣先生、戴先生、介公` 之一），辨讀稿的空格先只預標「漢字後、先生前」一型，待頁圖核定。

### 6.2 屬性

| 欄 | 取值 | 說明 |
|---|---|---|
| `char` | `U+3000`、`U+0020` | 文字層上的實際字元 |
| `print` | `space1` | 《遺札》排印本的呈現；凡例第六條把原件的空一字與抬頭一律壓成空一字 |
| `orig` | `unchecked`（預設）、`space`、`raise1`、`raise2`、`lineStart`、`none` | 原件的實際樣子。「排印本如此、原件待核」即預設值；看過原件影像才改 |
| `honored` | 被敬的詞，如「兄」「手示」「蔣先生」 | |
| `honoredClass` | `addressee`（對收信人）、`act`（對收信人的行為，手示、命、代）、`third`（對第三者） | 統計用 |
| `honoredRef` | P 號或 null | `addressee` 取函目收信人；`third` 取該詞已標的 `person` |
| `basis` | `凡例第六條` 等 | |

`orig` 的列舉：`space` 原件亦只空一字；`raise1` 抬一格；`raise2` 抬兩格；`lineStart` 另行頂格；`none` 原件無空無抬（排印誤加）。能否核定取決於有無原件影像，第 13 節第 7 項。

### 6.3 側書

#681 全篇「弟」原件為行旁小字，校訂稿寫作 `〔弟〕`。`selfTerm` 帶 `sidewritten: true`、`marker: "〔〕"`，範圍含括號三字，`form` 為「弟」。#681 共 34 個，其中署名處 1 個、正文 33 個，由規則預標。括號是辨讀者的記號，不屬原文；顯示時略去，文字層是否改為不帶括號見第 13 節第 6 項。

## 7 表格

### 7.1 文字層表格的現況

#1281 表一首列在文字層為「所長姜立夫」接薪額、各欄金額與百分比，連成一串，緊接下一列「研究員」；表格是 OCR 逐行串成的長段，欄界已消失。#1281 表二跨三頁，換頁處的表題與表頭混進相鄰列的段尾。標記層須給出儲存格，並讓每一列能指回它在文字層的來處。

### 7.2 物件

```json
{ "id": "t-2", "label": "表二", "labelBy": "editor",
  "title": { "text": "中央研究院歷史語言研究所員工⋯⋯", "colspan": "all", "src": [[33,0],[33,42]] },
  "header": { "cells": ["職別", "姓名", "薪額", "按台幣月支數", "職務加給", "合計實領款數", "簽收", null], "src": [[34,0],[34,25]] },
  "cols": [ { "key": "grade", "label": "職別", "kind": "text" }, ... ],
  "rows": [ { "id": "r1", "role": "body", "cells": [ ... ], "src": [[35,0],[35,35]] }, ... ],
  "pageBreaks": [ { "beforeRow": "r14", "page": 1867, "repeats": ["title", "header"], "src": [[[36,365],[36,408]], [[37,0],[37,24]]] } ] }
```

| 欄 | 內容 |
|---|---|
| `id` | 與 `table` span 的 `tableId` 相同 |
| `label`、`labelBy` | 「表二」；`labelBy: "editor"` 表示 `〔表二〕` 是《遺札》編者所加 |
| `title` | 表題；`colspan: "all"` 為橫跨全表 |
| `header` | 表頭列；框外無欄名之欄為 `null` |
| `cols` | 欄定義：`key`、`label`、`kind`（`text`、`name`、`int`、`amount`、`ratio`、`blank`）、`outside`（在框外，如表一表二右側的百分比）、`unit` |
| `rows[].role` | `body`、`total`（合計列）、`group`（小計或分組列） |
| `rows[].cells` | 每列與 `cols` 等寬。儲存格為字串，或帶屬性的物件 |
| `numerals` | 數字的轉寫：`{print: "arabic", orig: "國字", basis: "編按 1"}`。#1281 編按 1 說明表一、表二的金額原以國字書寫，排印本改為阿拉伯數字，所以表內數字是編者轉寫，誤印的成因無法歸到原件；與第 6 節 `print`、`orig` 同一做法 |
| `ruled` | `false` 者為無框表（#1281 的比照表、金額小計），渲染不畫格線 |
| `kind` | 表的種類，如 `ledger`、`rule-list`，供前端選樣式；缺省為一般表 |
| `pageBreaks` | 換頁處：`beforeRow` 為換頁後第一列，`repeats` 說明該頁重複了表題或表頭，`src` 為重複部分在文字層的切片 |
| `src` | 單位（表題、表頭、列、重複部分）在文字層的連續切片 `[[p,o],[p,o]]`，只記起訖，單位內字序不計 |

### 7.3 儲存格

| 形式 | 用途 |
|---|---|
| `"331,020元"` | 照印字串 |
| `null` | 被上方 `rowspan` 或左方 `colspan` 蓋住的位置；列寬固定，不省略 |
| `{"text": "研究員", "rowspan": 3}` | 頁圖上畫成合併的格；#1281 表二的「職別」欄依頁圖格線標，如「研究員」跨三列、「助理研究員」跨三列且跨頁 |
| `{"text": "助理研究員", "rowspan": 3, "crossesBreak": true}` | 合併格跨過 `pageBreaks`（表二的助理研究員、書記）。資料不切開；`crossesBreak` 由建置依 `beforeRow` 算出並核對。前端分頁顯示時在斷點處把該格切成兩格，續頁格留空，與頁面所見相同 |
| `{"text": "〃", "ditto": true, "inText": false}` | 頁圖有、文字層沒有的字（表一助理員下的「〃」）；`inText: false` 者不計入 `src` 核對 |
| `{"text": "292.530", "sic": "292,530", "sicBasis": "…"}` | 排印本誤印；`text` 照印，`sic` 為更正讀法，`sicBasis` 為依據。誤印出於國字原件或編者轉寫，無從自排印本判定（見 7.2 `numerals`） |
| `{"text": "米貼50,000", "label": "米貼"}` | 數字帶項目名；`amount` 欄的數值由 `label` 與 `text` 解出 |
| 一格內分行 | 換行字元，如合計列姓名格的「職員廿九人」「工友二人」兩行 |

金額不另存 `num`：建置由 `text`（有 `sic` 者取 `sic`）解析，去掉「元」「T.W.$」、千分位與尾端「-」。

### 7.4 回推原文順序

渲染順序為列的次序；文字層順序由 `src` 回推：每列對應文字層的一段連續切片，換頁處重複的表題與表頭另有 `src`。單位內字序不一定相同（#1281 表二第一列的「主任」被 OCR 排在列尾），所以核對用字元多重集，不用字串全等。

### 7.5 合計列與驗算

建置對每個 `kind: "amount"` 欄加總 `body` 列，比對 `total` 列；`monthly`、`allow`、`total` 三欄齊全者另驗各列 monthly＋allow＝total。#1281 的驗算結果：

| 表 | 驗算 | 結果 |
|---|---|---|
| 表一 | 三欄加總 | 與合計列相符，但須取 `sic` 讀法：胡世楨「292.530」排印本印作句點，八列（含工友）加此值為 1,779,720 |
| 表二 | 三欄加總 | 與合計列相符，但須取 `sic` 讀法：劉淵臨實領「332,200」排印本如此，193,500＋38,700＝232,200 |
| 金額小計 | 2,415,543＋9,775,121 | ＝12,190,664，相符 |

兩處誤印已在 `engineering/LOG.md` 2026-12-07 條記為原書如此（指排印本）；標記層以 `sic` 登記，`text` 不動。

### 7.6 文字層的缺漏

核對 `src` 時發現文字層缺兩個儲存格：表二胡占魁與黃慶樂兩列的「20%」（頁圖右側有），已標 `inText: false`；缺漏由 `src` 的字元計數失配暴露。

### 7.7 渲染對應

| 標記 | HTML | TEI |
|---|---|---|
| `title` | `<caption>` | `<head>` |
| `header` | `<thead><tr><th>` | `<row role="label">` |
| 列與格 | `<tbody><tr><td>`，`rowspan`、`colspan` | `<row>`、`<cell rows cols>`（FT 章，ref-table.html、ref-row.html、ref-cell.html） |
| `total` 列 | `<tfoot>` | `<row>` 加 `@ana="total"`（TEI 的 `row@role` 建議值只有 label、data，屬開放列舉） |
| `pageBreaks` | 一張 `<table>`，表頭只出一次；若要分頁顯示，前端依 `repeats` 重複 `<thead>` | `<pb>` 置於 `<row>` 之間 |
| `outside` 欄 | 加 `class="outside"`，無框 | `<cell rend="outside">` |
| `ruled: false` | 不畫格線 | `@rend="unruled"` |

### 7.8 與資料修正 agent 的薪俸表形狀對接

資料修正 agent 的形狀（據主對話轉述，未見其樣本與建置碼）：段物件新增 `table: {label, title, columns, extraColumn, rows: [{cells, extra}], total, pages}`，並保留 `t` 供檢索。本節以它為基礎，欄名照它，差異列於下表。

| 其欄 | 本規格對應 | 差異與理由 |
|---|---|---|
| `table`（掛在段物件上） | `markup.tables[]` 加 `table` span | 一張表在文字層佔多段（#1281 表二 15 段，另有表題、換頁重複），掛在單一段上無從指出其餘各段是否略過；建議兩者並存：表物件掛在起首段，被涵蓋的其餘段加 `inTable: <label>`，前端據以略過，`table` span 則保留範圍供統計 |
| `label`、`title` | `label`、`title`（附 `labelBy`、`colspan`、`src`） | 加 `labelBy`：`〔表一〕` 為編者所加 |
| `columns` | `cols`（附 `key`、`kind`、`unit`） | 加 `kind` 供加總與驗算；改名為 `columns` 即可 |
| `extraColumn` | `cols[].outside: true` | 框外欄（百分比）。其形狀只容一個框外欄，已足以應付 #1281；多個框外欄時本規格以 `outside` 逐欄標 |
| `rows[].cells`、`rows[].extra` | `rows[].cells`（框外欄為最末格）、`rows[].src`、`rows[].role` | 加 `src` 指回文字層；`extra` 可保留為框外欄的別名 |
| `total` | `rows[]` 中 `role: "total"` | 合計列帶姓名格的兩行與各欄金額，與一般列同形，併入 `rows` 可共用驗算；若採獨立 `total` 欄，驗算程式要讀兩處 |
| `pages` | `pageBreaks[]`（`beforeRow`、`page`、`repeats`、`src`） | 加 `repeats` 與 `src`，換頁重複的表題與表頭才能對回文字層 |
| 無 | `numerals`、`sic`、`ditto`、`inText`、`rowspan` 與 `null`、`crossesBreak`、`ruled`、`kind` | 排印本轉寫的數字、誤印、頁圖有而文字層無的格、合併格、無框表。表二的職別欄為合併格（研究員跨三列、助理研究員跨頁），純 `cells` 字串陣列表示不了 |

轉換規則：本規格的物件去掉 `src`、`role`、物件格式的儲存格與 `null` 後，即為其形狀；其形狀補上 `src` 與合併格資訊後即為本規格。第 13 節第 11 項請站主決定採用哪一份的欄名與掛載處。

## 8 人名以外的實體

| 型別 | 範圍 | 專屬欄 | 登錄 | TEI |
|---|---|---|---|---|
| `org` | 機關、學校、團體、機構簡稱 | `norm`\*（正名，查不出為 null）、`id`（O 號，登錄後補）、`deictic`（本院、貴所一類，指稱隨寄信人收信人而定） | `register/orgs.tsv` | `<orgName ref>` |
| `place` | 地名、簡稱、合稱 | `norm`\*（字串或陣列，如「京滬」＝南京、上海）、`kind`（地名、簡稱、合稱）、`role`（`destination` 等）、`id`（L 號） | `register/places.tsv` | `<placeName ref>` |
| `post` | 職務稱謂，以職務自身為對象 | `title`\*、`holder`（P 號）、`holderForm`（無 P 號時的稱呼）、`org` | 見下 | `<roleName>` |
| `work` | 書名、篇名、刊名、文件名 | `kind`\*（`book`、`article`、`periodical`、`document`）、`delim`（`《》`、`〈〉`）、`work`（正名）、`variants`（本函內另一寫法）、`id`（W 號） | `register/works.tsv` | `<title ref>` |

| 項 | 規定 |
|---|---|
| 與 `person` 的分工 | 稱呼人的詞（朱部長）仍由既有 `person` 標；`post` 只標職務本身（代總幹事、副揆、部長）。兩者可巢狀，不可部分重疊 |
| 職務登錄 | 人物權威檔已有「職務稱謂」類（`person-names.tsv`，帶任期）。`post` 先不另建登錄檔，`holder` 取 P 號，無 P 號者記 `holderForm`；日後若要查某機關歷任某職，由 `person-names.tsv` 反向展平 |
| 書名候選 | 正文中的 `《》`、`〈〉` 先由規則抽為候選，人工歸併同書異名（#681 的〈黨員讀書目錄〉與〈黨員必讀書目〉為同一書，各標一個 `work`，`work` 欄同名） |
| 正名未核 | `norm: null` 加 `cert`，如 #38「文化基金委員會」待核；不猜 |
| 外部識別碼 | 與 `persons.tsv` 同，查 Wikidata；`org`、`place` 先建，`work` 與 `post` 延後（第 13 節第 10 項） |

## 9 TEI P5 對照

網址前綴 `https://tei-c.org/release/doc/tei-p5-doc/en/html/`。章：DS（預設文本結構，書信起結與附言）、PH（原始文獻轉錄，增補與空白）、FT（表格）、ND（名稱、日期、人物、地點）。

| 本規格 | TEI 元素 | 網址 |
|---|---|---|
| `opener` | `<opener>` | ref-opener.html |
| `salute` | `<salute>` | ref-salute.html |
| `closer` | `<closer>` | ref-closer.html |
| `signed` | `<signed>` | ref-signed.html |
| `dateline` 與其內日期 | `<dateline>`、`<date>` | ref-dateline.html、ref-date.html |
| `postscript` | `<postscript>` | ref-postscript.html |
| `attachment`（自成信者） | `<floatingText>` | ref-floatingText.html |
| `attachment`（其他） | `<div type="enclosure">` | ref-div.html |
| `addressLine` | `<address>`、`<addrLine>` | ref-address.html |
| `endorsement` | `<add>`、`<note>` | ref-add.html、ref-note.html |
| `authorNote` | `<note place resp>` | ref-note.html |
| `honorSpace` | `<space>` | ref-space.html |
| `table` | `<table>`、`<row>`、`<cell>` | ref-table.html、ref-row.html、ref-cell.html |
| `org`、`place`、`post`、`work` | `<orgName>`、`<placeName>`、`<roleName>`、`<title>` | ref-orgName.html、ref-placeName.html、ref-roleName.html、ref-title.html |
| `ticheng`、`openingFormula`、`closingFormula`、`addresseeTail`、`selfTerm`、`endTerm`、`telegramHead` | `<seg type="…">` | ref-seg.html |
| `field` | `<list type="gloss">` | ref-list.html |
| `section` | `<div>`、`<head>` | ref-div.html、ref-head.html |
| 函的收發人、日期等信件層資料 | `<correspDesc>`、`<correspAction>` | ref-correspDesc.html、ref-correspAction.html |

### 偏離與理由

| 偏離 | 理由 |
|---|---|
| standoff，不內嵌 XML | 辨讀稿仍在校字；現有 `search.json`、`incipit`、人物 `ann` 都以字串為底，內嵌標記會改變它們的輸入 |
| 段（`t`）為單位，不用 `<lb>`、`<p>` 嵌套 | 公開文字層的段由版面規則切出，與書信的語意單位不齊（結尾敬辭常在段尾） |
| 提稱語、末啟詞、自稱、後置受文者全用 `<seg type>` | TEI 無對應元素；中文書信的這幾部分需要獨立統計，所以分成型別，不併入 `<salute>` |
| 祝頌語映到 `<closer>` 內的 `<salute>` | Guidelines 的書信示例即以 `<salute>` 表結尾的問候語 |
| `by`、`cert`、`coverage`、`absent` | 規則預標與人工並存、統計要分母；TEI 以 `@resp`、`@cert` 表示來源與把握，無「檢查過而沒有」的登記，本規格自設 |
| 敬空以 `print` 與 `orig` 並記 | `<space>` 只表示空白的量，無法表示「排印本如此、原件待核」；TEI 的 `<choice><orig><reg>` 可表此關係，但要求每處改寫文字層，與原則 1 相衝，轉出時再展開 |
| 表格用 `cols` 與固定寬度列，`null` 為被覆蓋格 | Vue 渲染與逐欄加總需要；TEI 的 `@rows`、`@cols` 轉出時由 `rowspan` 與 `null` 推回 |
| 信件層元資料不在本規格 | 收發人、日期、典藏已在 `index.json`；日後匯出 CMIF 或 `<correspDesc>` 由函目產生 |

## 10 統計用途與查詢形狀

### 10.1 事實表

建置自 `markup` 展平，一個標記一列，不手改。

| 欄 | 內容 |
|---|---|
| `letterId`、`partId` | 主函號；`partId` 為附件函號，主函為其自身 |
| `year`、`month` | 函目年份分組、`dateline.when` 的月（兩者不一致時並列兩欄） |
| `sender`、`recipient` | P 號。附件取附件自己的收發人 |
| `field` | `appellation`、`ticheng`、`selfTerm`、`endTerm`、`wish`、`closingFormula`、`openingFormula`、`honorSpace` |
| `form`、`norm`、`class`、`term`、`name` | 該標記的字面、正規形、類別、稱謂的關係詞與名字 |
| `by`、`status` | 標記來源與函的 `status` |

分母表 `c`（`address-coverage`）：`(letterId, partId, type, sender, recipient, year, checked)`，由 `coverage` 與 `absent` 產生；`endorsement` 事實表：`(letterId, seq, hand, kind, when)`。統計只在「已檢查」的部分內計，避免把未標的函算成沒有。

### 10.2 查詢

以下以 SQL 示意，事實表記為 `f`，分母表記為 `c`。

| 問題 | 查詢 |
|---|---|
| 傅斯年對各收信人的稱謂及年份 | `SELECT recipient, year, term, COUNT(*) FROM f WHERE sender='P0705' AND field='appellation' GROUP BY recipient, year, term` |
| 對某人由「先生」改稱「兄」的最早一函 | `SELECT MIN(year*100+month) FROM f WHERE sender='P0705' AND recipient=? AND field='appellation' AND term='兄'` |
| 各收信人的提稱語分布 | `SELECT recipient, class, norm, COUNT(*) FROM f WHERE sender='P0705' AND field='ticheng' GROUP BY recipient, class, norm` |
| 使用提稱語的比率 | `SELECT recipient, year, SUM(has)/COUNT(*) FROM (SELECT c.letterId, c.recipient, c.year, EXISTS(SELECT 1 FROM f WHERE f.letterId=c.letterId AND f.partId=c.partId AND f.field='ticheng') AS has FROM c WHERE c.type='ticheng' AND c.checked AND c.sender='P0705') GROUP BY recipient, year` |
| 自稱與末啟詞對收信人的組合 | `SELECT recipient, selfform, endform, COUNT(*) FROM (selfTerm 與 endTerm 同 partId 對接) GROUP BY recipient, selfform, endform` |
| 祝頌語依收信人與年份 | `SELECT recipient, year, norm, COUNT(*) FROM f WHERE field='wish' GROUP BY recipient, year, norm` |
| 敬空的對象類別 | `SELECT honoredClass, orig, COUNT(*) FROM f WHERE field='honorSpace' GROUP BY honoredClass, orig` |
| 批示鏈的長度與時距 | `SELECT letterId, MAX(seq), MAX(when)-MIN(when) FROM endorsement GROUP BY letterId` |

第 4 條展示分母用法：`c.checked` 為真者才計入，函未標或該型別未檢查時不進分子分母。

### 10.3 樣本試算

下表由樣本的標記讀出，只證明形狀可用，七函不構成統計。

| 函 | 發信人→收信人 | 稱謂 | 提稱語 | 自稱 | 祝頌語 | 末啟詞 |
|---|---|---|---|---|---|---|
| #681 | 傅斯年→朱家驊 | 騮先吾兄 | 左右 | 弟（側書） | 日安 | 上 |
| #1282（電） | 傅斯年→朱家驊 | 朱副院長騮先兄 | 無 | 弟 | 無 | 叩 |
| #38 | 傅斯年→胡適 | 適之先生 | 無 | 學生 | 早安 | 無 |
| #1091 | 傅斯年→李濟 | 濟之兄 | 無 | 弟 | 道安 | 上 |
| #1091 附一 | 余又蓀→傅斯年 | 孟真先生 | 道席 | 後學 | 研安 | 敬上 |
| #1091 附二 | 林伯遵→余又蓀 | 叉蓀吾兄 | 大鑒 | 弟 | 大安 | 拜上 |
| #13 | 傅斯年→羅家倫 | 志希 | 足下 | 無（署名只有「斯年」） | 無 | 無 |

#681 的敬空 30 處，依 `honoredClass`：`addressee` 16（全為「兄」）、`third` 7（蔣先生 3、介公 2、戴先生 2）、`act` 7（手示 2、示 2、手書、代、命各 1）。#38 的 4 處皆為對收信人的「先生」。

## 11 檢查項與驗收

| 檢查 | 內容 | 防止 |
|---|---|---|
| 型別登記 | `type` 必在登記表 | 型別隨手新增 |
| 必備欄 | 各型別必備屬性、列舉值 | 屬性缺漏或拼寫分歧 |
| 範圍 | 偏移在段內；`q` 等於切片 | 偏移錯位 |
| 巢狀 | 同欄任兩 span 不部分重疊 | 渲染時標記交錯 |
| 引用 | `replyTo`、`target` 指向存在的 `id` | 懸空參照 |
| 附件起點 | `attachment.start` 等於 `attachmentHeading` 段首 | 兩處標記分歧 |
| 覆蓋 | 已 `coverage: struct` 的函，每個部分的 `appellation`、`ticheng`、`wish`、`closingFormula`、`signed`、`dateline` 須已標記或已列入 `absent` | 未標被當作沒有 |
| 表格 | 列寬一致；`rowspan` 與 `null` 對得上；金額欄加總；橫向相加；`src` 切片的字元多重集等於單位文字 | 欄列錯位、誤讀金額、列指錯來處 |
| 空集合 | 全書 `markup` 一函都沒有時，檢查失敗而非通過 | 沒有對象時畫面全綠 |

樣本自檢 `letter-markup-samples/validate-samples.py` 實作了其中七條，「附件起點」與「空集合」需連資料倉，進建置時補。以突變驗收（在樣本副本上改動，確認報錯）：

| 突變 | 結果 |
|---|---|
| 改 `q` | 報 `q 與切片不符` |
| 表二一格改為 999 | 報欄加總不符、橫向不符、`src` 不符 |
| 表一首列 `src` 改指別處 | 報 `src 切片與單位文字不符` |
| 日期 span 起點右移一格 | 報 `q 與切片不符` |
| 清空 `absent` | 報「未標 ticheng 亦未登記缺席」 |
| 表二 rowspan 覆蓋位置填入字串 | 報「應為 null」 |

## 12 實作次序

| 階段 | 內容 | 前置 |
|---|---|---|
| 0 | 本草案與七函樣本 | 完成 |
| 1 | 站主定案第 13 節；建置讀 `markup/` 並產出 `markup` 欄、跑第 11 節檢查 | 另一 agent 的 build 工作告一段落 |
| 2 | 規則預標：結尾敬辭、祝頌語、提稱語、日期、`〔弟〕`、U+3000 敬空；每型別抽核後才進前端 | 詞彙表 `vocab.tsv` 由站主審 |
| 3 | 人工標範圍：朱家驊相關 218 函（`zhu-relations.tsv` 220 列，去掉判為「非朱家驊」「無」各 1 列）與 98 個帶附件的主函優先 | 階段 1 |
| 4 | 前端：展平模組、表格元件 | 階段 1 |
| 5 | 事實表與查詢 | 階段 2、3 |
| 6 | 表格與實體登錄 | 與 3 並行 |

階段 2 的機器可行性依據第 2.2 節：首段冒號前 16 字內有稱呼行者 1,047 函，提稱語詞 355 函可直接以詞表命中；結尾套語在末四段的命中約 513 函（粗估，未抽核）。

## 13 待站主決定事項

| # | 事項 | 選項 | 建議 | 理由 |
|---|---|---|---|---|
| 1 | 人工標記存放處 | A 獨立檔 `markup/<函號>.json`（引文錨定）；B 在校訂稿 `texts/*.txt` 內嵌記號；C 直接改 `v*.json` | A | 辨讀稿仍在改，偏移會失效，引文錨定能在建置時發現失效；C 在重建時被覆蓋；B 要改文字層格式並增加每處解析負擔 |
| 2 | 標記範圍與次序 | 全書 1,434 件；或分批 | 先朱家驊相關 218 函加 98 個帶附件主函，其餘先規則預標 | 站的主題是朱家驊；這兩組涵蓋電報、抄件、批示、表格等主要形式 |
| 3 | 規則預標何時進前端 | 預標即顯示；或抽核後才顯示 | 每型別抽核 40 函全對後才顯示 | 與 `holdings.tsv` 的 VT 抽核同一做法；預標型別錯誤率未知 |
| 4 | 署名子段（`selfTerm`、`signature`、`endTerm`）要不要標偏移 | 只標屬性；或標子段偏移 | 只標屬性，唯 `selfTerm` 的側書標偏移 | 統計只用屬性；偏移只有渲染側書時才需要，少標少錯 |
| 5 | 稱謂類別（`termClass`）與提稱語類別（`class`）的分類 | 沿用本草案暫表；或先機器抽詞頻再訂 | 先對 1,047 函的稱呼行抽詞頻，站主審後定表 | 本草案的分類是依七函推定；全書詞頻出來前定死會漏類 |
| 6 | 敬空與 `〔弟〕` 的文字層呈現 | 文字層保留 U+3000 與 `〔〕`，以 span 補屬性；或自文字層刪除，只留 span | 保留，先不改 | 刪除會改變 `search.json`、`incipit` 與既有偏移；span 已足以渲染，日後要刪可由建置統一做 |
| 7 | `orig`（原件空格與抬頭）怎麼核 | 全部先 `unchecked`；取得原件影像者逐函改 | 先 `unchecked`，不排專案，站主有原件影像的函再改 | 《遺札》排印本無從判斷原件抬了幾格；能否核定取決於能否取得影像 |
| 8 | 〈38〉台字第二號的性質 | 年度字號（民國 38 年度）；檔內序號；其他 | 年度字號：整串標一個 `docNumber`，`year: 38`，`cert` 註明為推定 | 函署三十八年二月九日，公文字號體例為（年度）字第號；頁圖作〈38〉，與題下檔號「台 3-4」分開。無從核實，請站主確認 |
| 9 | 行首自註等自註的標法 | 標在編者註內，錨點取 `noteRef`；或另在正文劃出被註之處 | 標在編者註內，`anchor` 取 `noteRef`，67 條無 `noteRef` 者 `anchor: null` | 自註全文只存在編者註字串內，正文無對應文字；註號漏配的 67 條待 build 補配，與標記無涉。「頁首自註」與「首頁自註」是否同義，請站主確認 |
| 10 | 實體登錄的範圍與識別碼 | 一次建四種；或先建部分 | 先建 `org`、`place`（O、L 號，Wikidata 對接），`work` 以《》〈〉候選人工歸併後再建，`post` 併入 `person-names.tsv` 的反向展平 | `org` 與 `place` 在函中出現次數多，流程與人物權威檔相同；職務已有任期資料 |
| 11 | 表格形狀與掛載處 | 資料修正 agent 的 `table`（掛段物件）；本規格 `markup.tables`；兩者合併 | 合併：欄名取其形狀（`columns`、`extraColumn`、`rows[].extra`、`total`、`pages`），加本規格的 `src`、合併格、`sic`、`numerals`；表物件掛起首段，被涵蓋各段加 `inTable`，`table` span 保留範圍 | 兩份並存會出兩套渲染；其形狀無法表示合併格與換頁重複，本規格無法略去 `src`；見 7.8 |
| 12 | 表格數值驗算與誤印 | 建置驗算，不符時人工寫 `sic`；或自動更正 | 驗算加 `sic`，不自動更正 | 兩處排印本誤印（292.530、332,200）已由驗算確認；自動更正會改掉排印本的樣子 |
| 13 | 儲存格文字取文字層還是頁圖 | 儲存格 `text` 取文字層，頁圖讀法寫 `sic` 或 `fix`；或一律取頁圖 | 取文字層 | 一律取頁圖則 `src` 核對失去意義；現有 `glyph-fixes.tsv` 已負責文字層校字 |
| 14 | 批示在編者註內 | span 可指進 `editorNotes`；或另建批示表 | 可指進 `editorNotes` | #1282 的批示全文就在註文字串內，錨點一致；日後正文內批示同型別 |
| 15 | 抄件附件是否獨立成信 | 維持現狀（函目獨立列、正文同檔）；或拆為獨立記錄 | 維持現狀，標記以 `attachment` 加 `own: true` 區分 | 目次、典藏、網路圖都已按現狀運作；拆開會牽動 `index.json`、`network.json` |
| 16 | 是否做 TEI 匯出 | 現在做；或保留對照表待需要時做 | 保留對照表，待有外部需求再寫轉出器 | 第 9 節已記對應；現階段做無使用者，且 `<choice>` 等轉出需要全部標記到位 |
| 17 | 規格版本與新增型別的流程 | `markup.schema` 帶版本，新增型別改登記表一處；或另設流程 | 同現行 `ANN_TYPES` 做法 | 已有的紀律，檢查程式一處登記一處拒收 |

## 14 樣本

位置：`engineering/docs/letter-markup-samples/`。每檔含該函 `body` 與 `editorNotes` 的快照、`markup`（`spans`，#1281 另有 `tables`）。自檢：`python3 validate-samples.py`，七檔全過。

| 檔 | 函 | 檢驗的形狀 |
|---|---|---|
| `1281-attachments-tables.json` | #1281 傅斯年、余又蓀、姜立夫致中央研究院總辦事處（1949-02-09），題下正文首行為「〈38〉台字第二號」 | 兩件附件（紀錄、清單）；後置受文者；複數署名；附件內簽署；四張表（比照表、金額小計、表一、表二，後者跨三頁） |
| `681-to-zhu-honor-sidewritten.json` | #681 傅斯年致朱家驊（1939-01-16） | 稱謂加提稱語、日期年在月日後、敬空 30 處與側書 34 處（規則預標）、實體 |
| `1282-telegram-endorsement.json` | #1282 傅斯年致朱家驊（電，1949-06-13） | 電報首、含職務的稱謂、韻目代日、編者註內三條批示成鏈 |
| `49-english-typed.json` | #49 傅斯年致 Paul Pelliot（打字件，1928-10-08） | 英文信：日期與地址在首、Sir 無名稱呼、結尾套語跨兩段、署名只有職稱 |
| `38-informal-no-ticheng.json` | #38 傅斯年致胡適（1928-08-15） | 無提稱語；祝頌語在「早安」；署名與日期同行；辨讀稿空格預標敬空；括號自註；書名與地名 |
| `13-author-notes-in-footnotes.json` | #13 傅斯年致羅家倫（1925 年 12 月） | 提稱語「足下」；行首自註與首頁自註標在編者註內；署名後附言兩則；日期只有年且與目次年份不同 |
| `1091-nested-copies.json` | #1091 傅斯年致李濟（1945-01-19），附兩件抄件 | 抄件嵌套，各件自有完整信件結構；主函附言引用附件 |

### 已知限度

| 項 | 說明 |
|---|---|
| 樣本規模 | 七函，不足以訂全書詞表；稱謂、提稱語類別是暫表 |
| 實體 | 樣本的 `org`、`place`、`work` 只標了有把握的少數處，不求窮盡；`norm` 為暫定正名，登錄檔尚不存在 |
| 原件影像 | 敬空與抬頭的 `orig` 全為 `unchecked`；#1281 表格取自 PDF 第 755–761 頁頁圖，其他函未看頁圖 |
| 偏移單位 | 規格與 `README.md` 的 `ann` 同為 UTF-16 碼元；七個樣本無擴充區字（`ord > 0xFFFF`），樣本產生程式在遇到時中止，`validate-samples.py` 以 UTF-16 切片。建置一律用 UTF-16 |
| 第三者敬空的 `honoredRef` | #681 七處 `third` 均為 null：正文 `person` 層未標出蔣先生、戴先生、介公 |
| 預標 | #681 的敬空與側書、#38 的敬空為規則預標（`by: "rule"`），未抽核 |
| 文字層 | 樣本引用的文字層仍含辨讀錯字：#1281「坿件如交」（頁圖作「坿件如文」）、#1091 附二「叉蓀」（疑為「又蓀」）。兩處不在 `glyph-fixes.tsv`，標記層以 `ocr`、`cert` 欄註明，未改 `t` |
