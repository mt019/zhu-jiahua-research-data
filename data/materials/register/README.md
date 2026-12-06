# register

人物與職務的對照資料。人物權威檔（persons.tsv、person-names.tsv）的欄位說明在 `data/materials/fu-sinian-yizha/README.md`「人物權威檔」節；本檔只說明朱家驊歷任職務表。

## zhu-offices.tsv

朱家驊歷任職務表，一列一個職務任期，兼任並存者分列。供函電頁與年表右欄顯示「此時任職」。查詢函式在 `engineering/scripts/lib/zhu-offices.mjs`，測試為 `engineering/scripts/test-zhu-offices.mjs`（`node engineering/scripts/test-zhu-offices.mjs`；`package.json` 的 `validate` 串尚未接入）。

### 來源

| 來源 | 檔案 | 引用寫法 |
|---|---|---|
| 近史所人物系統職務（國民政府職官年表） | `mhpeople-offices.tsv`，篩 `name=朱家驊`；以字號或別名登錄的列經 `persons.tsv`、`person-names.tsv` 核對，無 | `近史所 L798`，L 後為該 tsv 的檔案列號，標頭列為第 1 列；其中 `page` 欄是職官年表的頁碼，不是本表引用的頁 |
| 胡頌平〈朱家驊先生年譜簡編〉（1964，史語所集刊第 35 本，頁 353–419） | `data/processed/chronology.json` 的年目文字，頁碼依該檔 `pageBreaks` 逐句換算 | `年譜 頁 384`，原書頁 |

年譜原書頁 353–376 與 394–417 為 Google Cloud Vision 未校辨讀稿，頁 377–393 經逐頁校訂。本表引用的日期與職稱，凡取自未校年目者，已與 Vision 底稿（`data/materials/chronology/vision/`）對讀兩份辨讀文字，未逐字核過原頁圖。

### 欄位

| 欄 | 內容 |
|---|---|
| id | Z001 起，依起點排序，重建時會變動，不當穩定鍵 |
| office | 職務全稱，機關與職稱之間留一個半形空格；名稱取近史所，年譜獨有的職務取年譜用語 |
| tier | `主要`（機關首長、副首長、省主席、校長、部長、院長、秘書長）或 `兼任`（委員、董事、評議員、理事等） |
| start、end | 主說的起訖，`YYYY`、`YYYY-MM` 或 `YYYY-MM-DD`；兩端含當日 |
| start_precision、end_precision | `year`、`month`、`day`，與日期位數一致 |
| end_kind | `exact` 為任命、辭任或調任的明文日期；`last_seen` 為近史所逐年名錄最後一次出現的年份，實際卸任可能更晚；`inferred` 為由後任、繼任事件或逝世日推得，note 寫依據 |
| start_source、end_source | 出處，多項以全形分號隔開 |
| alt_start、alt_end、alt_source | 另一說的起或訖及其出處，無另說則空 |
| conflict | `兩源` 為近史所與年譜說法不同；空為無衝突。同一來源前後文不一致者，也在 note 寫明，並以 alt 欄記另說 |
| note | 差異內容、同職的其他任命日、機關改稱 |

主說的取法：兩源都有日期時取近史所，近史所無此職時取年譜。這只決定函式的預設區間，不表示裁決；alt 欄與 note 保留另一說。

### 查詢函式

`queryOffices(rows, 日期, { tiers })` 的日期可寫年、年月或年月日，回傳每列加一個 `status`：

| status | 意義 |
|---|---|
| certain | 查詢期間整段落在確定在任的區間內（起點之後、終點之前，月或年精度的端點以其整個月或整年計為不確定） |
| possible | 落在主說區間內，但端點精度不足，無法確定當日是否在任 |
| disputed | 該列有 alt 另說，查詢期間落在兩說之間 |

### 範圍與缺口

- 起點自 1926 年任中山大學委員起；1926 年以前（北京大學教授、德文系等）未收。
- 近史所只收國民政府、行政院與所屬機關、國立大學、中央研究院等官署任職；中國國民黨黨職（中央執行委員、中央政治會議委員、各會議主席團）、社團會長（國聯同志會、聯合國中國同志會、中德文化協會、中韓文化協會）、大陸雜誌社董事長、中央調查統計局局長、中央訓練團教育處長、浙江警官學校與地方自治學校校長，年譜有提及但起訖日期不足，未收入。
- 年譜獨有的列（廣東省政府民政廳長、浙江省政府各職、參事室主任、中央黨部秘書長、組織部長、考試院副院長、總統府資政等）日期多只到月或年，end_kind 多為 `inferred`。
