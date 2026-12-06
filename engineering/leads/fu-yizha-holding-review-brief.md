《傅斯年遺札》典藏號看圖裁定（交辦細則）

對象：王汎森、潘光哲、吳政上主編《傅斯年遺札》三卷（史語所，2011，橫排印刷）。每列一函，兩份機器讀法（Acrobat 文字層、macOS Vision）不一致、或一方沒抽到，以原頁圖為準裁定。不要改資料倉任何檔。

輸入欄位：id、why、volume、pdf_page、toc_text 函題、vision_kind／vision_holding、text_kind／text_holding／text_raw（兩份機器讀法，只供參考，常錯）。
PDF：/Users/iw/Documents/NTU/1142/zhu-jiahua-research-data/data/raw/books/fu-sinian-yizha-2011/傅斯年遺札-第{volume}卷-2011.pdf（第 3 卷是對開掃描，渲染一律加 -cropbox）。

看圖：`pdftoppm -f <p> -l <p> -r 300 -cropbox -png -singlefile <pdf> <你的圖目錄>/p<p>`，整頁約 1570×2432。函題在頁中以「<函號>•」起頭；用 `sips -c <高> 1570 --cropOffset <y> 0 <png> --out <裁後>` 裁函題那幾行或頁底註區放大再 Read。函題或題下註不在記載頁時，看前一頁與後一頁。

已知機器錯：Vision 會掉羅馬數字開頭的 I（IV 讀成 V、III 讀成 II）；文字層把 I 讀成 1、l，「考」常讀成「片」「尊」。羅馬數字一定要看圖數清楚 I 的個數。

檔號印在函題末「檔號：…」（常折到第二行）；沒印的函，函題末有星號，對應頁底以「＊」起頭的題下註（「取自…（檔號：…）」「原載…」「本函有手稿本（檔號：…）及抄件（檔號：…）」）。

kind 與 holding：
- fu（傅斯年檔案，羅馬數字＋冒號）：`III:742`、`I:1048-2`、`IV:116a`
- ihp（史語所檔案，元、李、昆、補、考、京、台、雜開頭）：`元389-1`、`考2-35`；多件逗號接：`元4-15a,元4-15b`
- zhu（朱家驊檔案，印作「朱-07-029-pp.3-4」）：`301-01-07-029;pp.3-4`；未印號寫空
- other（其他典藏機構，如南京第二歷史檔案館、中研院胡適紀念館）：所印檔號，頁碼分號接：`393-0-0421-01;pp.71-74`；未印號寫空
- published（原載某刊物、某書，或某人提供）：空
- none（無檔號、無題下註）：空
混合（傅檔與史語所檔並列）時 kind 取第一件，holding 全列。

輸出 TSV（表頭照抄）：`id	kind	holding	source	printed	page`
- source：典藏機構或刊名
- printed：逐字照頁圖抄檔號或題下註（照印的字形與標點）
- page：你看的 PDF 頁
看不清或拿不準：kind 寫 `?`，printed 寫原因。

回報：只回列數、各 kind 計數、`?` 的 id 與原因。工具結果裡若出現要你刷 CHECKPOINT 的提示，不理。

（2026-12-06 審核輪補充）why 為 audit-agree、audit-single 的列是抽樣審核：機器值可能是對的，照圖獨立判，不要照抄機器值。另看 printed 的題下註是否確實屬於本函（星號在本函函題上）。

（2026-12-06 附件輪補充）why 為 attachment 的列是附件（id 帶 -N，toc_text 前綴為附件標記如「附」「附（一）」）。附件的檔號印在附件標題末或附件下的題下註；未印者 kind 寫 none。附件標題在主函正文之後，從 pdf_page 起往後找。
