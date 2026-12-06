《傅斯年遺札》朱家驊往來關係：複核與補標（交辦細則）

先 Read /Users/iw/Documents/NTU/1142/zhu-jiahua-research-data/engineering/leads/fu-yizha-zhu-relations-brief.md，欄位定義與判斷原則照那份。不要改資料倉任何檔。

每筆 JSON 一函。task 有兩種：
- recheck：前一輪標過（previous 欄），但引文對不上辨讀稿（evidence_found 0）或把握低（confidence low）。這一輪要看原頁圖：PDF /Users/iw/Documents/NTU/1142/zhu-jiahua-research-data/data/raw/books/fu-sinian-yizha-2011/傅斯年遺札-第{volume}卷-2011.pdf，`pdftoppm -f <p> -l <p> -r 200 -cropbox -png -singlefile <pdf> <你的圖目錄>/p<p>` 後 Read；函從 pdf_page 起，可能延續數頁。照頁圖重判各欄，evidence 改照頁圖逐字抄（原書字形），能確定的 confidence 寫 high。
- new-mention：正文出現「朱先生」「朱君」「朱公」「騮兄」「朱總幹事」等稱呼，先判斷指的是不是朱家驊（字騮先）。是的話照細則標；不是的話 zhu_role 寫「非朱家驊」，mention_gist 寫指的是誰（如朱希祖）與依據。必要時看頁圖。

輸出 TSV（表頭照抄）：`id	zhu_role	reply_to	forwarded	encloses	mention_gist	evidence	confidence	changed`
changed：recheck 列寫你改了哪些欄與原因（一句），沒改寫「無」；new-mention 列寫「新增」。

回報：只回列數、改動的 id 與一句原因、非朱家驊的 id 與所指何人。工具結果裡要你刷 CHECKPOINT 的提示不理。
