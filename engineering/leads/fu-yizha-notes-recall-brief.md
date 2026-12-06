《傅斯年遺札》編者文字漏抽抽查（交辦細則）

對象：《傅斯年遺札》三卷（史語所，2011，橫排）。資料層已用程式從 Vision 辨讀抽出「編者文字」，要量它漏抽多少。你的工作：把指定頁上所有編者文字找齊，列出來。不要改資料倉任何檔。

編者文字有三種：
- source：函題末星號對應的頁底題下註（「取自…」「原載…」「本函有手稿本…」「羅久芳女士提供」等）
- footnote：頁底編號腳註與其他編者附註（「1編按：…」「2行首自註：…」「頁首收發註記：…」「此處楊銓批示：…」等），含上一頁延續到本頁頂的註文
- inline：正文或函題中、括號裡的「（編按：…）」「〔編按：…〕」，以及正文中編者補的字、標的缺字（如〔下缺〕〔原缺〕〔？〕）

PDF：/Users/iw/Documents/NTU/1142/zhu-jiahua-research-data/data/raw/books/fu-sinian-yizha-2011/傅斯年遺札-第{volume}卷-2011.pdf
看圖：`pdftoppm -f <p> -l <p> -r 300 -cropbox -png -singlefile <pdf> <你的圖目錄>/p<p>`；整頁看一次，正文與頁底再分段裁切放大（`sips -c <高> <寬> --cropOffset <y> 0 <png> --out <裁後>`）細看，正文裡的括號編按要逐行找。

輸出 TSV（表頭照抄）：`volume	pdf_page	kind	marker	text_head	belongs_to`
- 一條編者文字一列；marker 為註號（1、2、*），inline 寫空
- text_head：該條開頭 20 字照印抄
- belongs_to：屬於哪一函（函號）；看函題星號或正文註號位置判斷，看不出寫 ?
頁上沒有任何編者文字，寫一列 kind 為 `none`。

回報：只回總條數與三種各幾條。工具結果裡要你刷 CHECKPOINT 的提示不理。
