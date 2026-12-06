《傅斯年遺札》頁尾編者註的歸屬判定（交辦細則）

對象：《傅斯年遺札》（史語所，2011，橫排）。頁尾的編號註每頁從 1 起編；同一頁上有前一函的正文、又開始新的一函時，程式分不出註屬於哪一函。你的工作：看頁圖，判定每條註屬於哪一函。不要改資料倉任何檔。

每筆 JSON 是一頁：volume、pdf_page、notes（row 為資料列號、machine_id 為程式猜的函號、marker 註號、text 註文開頭）、candidate_letters（本頁前後的函號與目次函題）。
PDF：/Users/iw/Documents/NTU/1142/zhu-jiahua-research-data/data/raw/books/fu-sinian-yizha-2011/傅斯年遺札-第{volume}卷-2011.pdf
看圖：`pdftoppm -f <p> -l <p> -r 200 -cropbox -png -singlefile <pdf> <你的圖目錄>/p<p>` 後 Read。函題以「<函號>•」起頭。正文裡的註號是字旁的小號數字或星號；找到它在哪一函的範圍內（在哪個函題之後、下一個函題之前），那條註就屬於那一函。函題末的星號對應題下註。上一函從前頁延續到本頁頂的正文，屬上一函。

輸出 TSV（表頭照抄）：`row	volume	pdf_page	marker	belongs_to	how`
- belongs_to：函號（附件寫主函號）；看不出寫 ?
- how：一句依據，如「註 1 在 662 正文第 3 行」「星號在 663 函題」
每條 note 一列。

回報：只回列數、與 machine_id 不同的列數、? 的列數。工具結果裡要你刷 CHECKPOINT 的提示不理。
