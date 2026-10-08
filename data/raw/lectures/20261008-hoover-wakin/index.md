# 2026-10-08 魏肯演講：胡佛研究所檔案館邁向第二個百年

| 項目 | 內容 |
|---|---|
| 題目 | The Hoover Institution Library & Archives: The Second Hundred Years（胡佛研究所檔案館：邁向第二個百年） |
| 講者 | Eric Wakin（魏肯），史丹佛大學胡佛研究所副所長兼 Robert H. Malott Director of the Hoover Institution Library & Archives |
| 主持 | 雷祥麟（近史所研究員兼所長） |
| 時地 | 2026-10-08（四）10:00，中央研究院近代史研究所檔案館第二會議室；英語演講，同場簽署兩館學術合作備忘錄 |
| 活動頁 | 近史所檔案館入口網「最新動態」，發布日期 2026-09-17 |

## 檔案

| 路徑 | 內容 |
|---|---|
| `audio/20261008-100016.m4a` | 站主手機語音備忘錄的原檔，10:00:16 開錄，3,779.5 秒；雜湊在 `audio/source.sha256`；不進版控 |
| `asr/full.*` | 全長辨識層，`-l en`，提示詞 `asr/prompt.txt`；輸入超過一小時，腳本自動取 `-mc 0`，提示詞與 carry 一併失效 |
| `asr/lecture.srt` | 自 `full.srt` 截至 53:59 掌聲為止的 525 段 |
| `asr/terms.json` | 校正詞典，48 條錯法，本場命中 31 條、55 次替換，逐次紀錄在 `asr/lecture.corrections.tsv` |
| `asr/lecture.corrected.*` | 校正層 |
| `逐字稿.md` | 由校正層產出的閱讀版，每 120 秒一個時間標 |
| `asr/full-zh.*`、`asr/tail-zh.*` | 以 `-l zh` 重轉的對照稿，只用來判斷各段有無中文，不作正文 |
| `asr/spot/*.txt` | 存疑十二處以 `-bs 5 -mc 0`、不開 VAD 重解的第二趟稿 |
| `asr/trial/` | 開跑前的三段試轉（2:00、30:00、58:20 各 90 秒） |

## 取件與辨識

站主在會場以手機語音備忘錄錄音；本機 agent 以 `asr_find.sh --date 2026-10-08` 找到原檔，複製進本目錄後跑 whisper-realtime 產線的 `asr_transcribe.sh`（large-v3-turbo q5_0，VAD 開）與 `asr_correct.py`。

## 各段內容

| 時段 | 內容 |
|---|---|
| 00:00–07:47 | 雷祥麟致詞，魏肯答詞，簽署備忘錄 |
| 08:02–12:16 | 合照；唱名受邀者 |
| 12:16–14:20 | 介紹講者 |
| 14:20–32:50 | 演講 |
| 33:16–53:59 | 問答，林孝庭談合作，雷祥麟結語 |
| 53:59–62:59 | 散場；辨識層在此吐出重複的英語填充句，`-l zh` 重轉只得零碎片段，未收進校正層 |

問答中的提問有五處空白（34:53–35:16、41:16–41:39、46:32–47:30、49:14–49:54），以 `-l zh` 重轉同樣沒有中文；提問者離收音位置遠，錄音裡聽不清。

## 專名的依據

| 正字 | 辨識稿的錯法 | 依據 |
|---|---|---|
| Eric Wakin | Weiking、Weichen、Wykens、Watkins、Viking 等 | 活動頁 |
| Robert H. Malott Director | Alfred and Jane Hock director（第二趟作 African-American director） | 胡佛研究所職員頁 |
| Rare Book and Manuscript Library、History Department | Red Book、Kibana history（第二趟作 Hispanic History） | 胡佛研究所職員頁所載魏肯在哥倫比亞大學的經歷 |
| Anthropology Goes to War: Professional Ethics and Counterinsurgency in Thailand | computer insurgency | 同上 |
| Lin Hsiao-ting（林孝庭） | Xiao Ting Ding、Lin Xiaoqing、Lynn、Berlin | 胡佛研究所中國與臺灣典藏主任；1997 年政大碩士，與 52:34 自述「三十年前幾乎每天來此」相合 |
| Su Sheng-hsiung（蘇聖雄） | Su Shen-Shun、Shen Shou | 近史所副研究員兼檔案館主任 |
| Chen Yi-shen（陳儀深）、Academia Historica | Chen Yixen、academia, Mr. Rifford | 第二趟與 `-l zh` 兩稿均作 Academia Historica |
| Huang Ko-wu、Lu Miaw-fen、Lien Ling-ling | Huang Ke Wu、Lu Miao Feng、Lian Ling Ling | 唱名時的職銜為前所長與副所長；中文名（黃克武、呂妙芬、連玲玲）與羅馬拼音依唱名推定，本人慣用拼法與副所長職銜未另核 |
| Li Rui（李銳）、Li Nanyang（李南央） | Li Rei、Lee Rui、Nanyang Li | 演講所述日記捐贈與訴訟 |
| USAID | U.S.A.P. | 試轉與第二趟兩稿 |
| Dr. Lin Hsiao-ting（52:21） | Wait for the show | 第二趟作 Dr. Li Xiaoping；下一位發言者即林孝庭，依上下文推定 |

## 待核聽

| 時間 | 稿上的字 | 狀況 |
|---|---|---|
| 05:55 | scholarly failures | 兩趟相同，語意不通 |
| 10:49 | Professor Jiang Ning（前檔案館主任） | 三稿作 Jiang Ning 或 Jiang Lin，人名未核 |
| 13:20 | stands gun and gun control | 魏肯的研究題目，原字未定 |
| 39:12 | Jennifer Chang | 兩趟相同，未核 |
| 39:38 | Church Engine University | 第二趟作 National Ginger University，校名未定 |
| 49:30 | the Tech Diary | 第二趟未涵蓋此句 |

## 狀態

校正層只改專名、職銜與上表所列的明顯誤聽，講者的口誤不改；全稿尚未逐字核聽。
