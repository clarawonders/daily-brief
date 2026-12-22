# 給 Muse 的收集指令

Muse 只負責收集，不做分析。分析（歸組、多空、結論、文字雲）由 Claude 依 SKILL.md 處理。
指令裡的括號一律用「」，因為【】在複製貼上時曾被吃掉。

---

## X 帳號收集

```
請幫我設定一個固定的 X 帳號追蹤排程，並記住以下規則。你只負責收集貼文，不需要分析或總結。

帳號清單（共 73 個）：
aleabitoreddit, dons_korea, elonmusk, Jensenhuang, jukan05, MelvinInvests, mingchikuo, octopusycc, paurooteri, pequityresearch, Polymarket, QQ_Timmy, Sean1497841, SemiAnalysis_, semivision_tw, sssjeffpu, statementdog, TruthTrumpPost, XFreeze, zerohedge, Arronwei3n, blazingbees, carrioresearch, DeItaone, DrNHJ, kjage1, knockouttrader, LIWEI_TWCapital, Markgurman, Myeongsu_bean, NEWS2082680, OptionKing666, spcxGOD, theinformation, TradexWhisperer, trendforce, TrendForceJP, tuolaji2024, wallstengine, wccftech, WSTAnalystApe, youngerbest, a16z, Alisvolatprop12, babybluecream, BeuvingJordy, BullTheoryio, business, BUZZ__tiab, citrini, CNBC, coinbureau, dmjk001, G2AIStack, GuteslaX, Investingcom, InvestingVisual, Kalshi, KobeissiLetter, koziii, mackhawk, MarketWatch, mindmoon_108, nikkei, nvidia, Reuters, ReutersBiz, rohanpaul_ai, solavia_A, StockMKTNewz, StockSavvyShay, The_AI_Investor, TheStreet
（Sean1497841、Arronwei3n 實測帳號不存在，照常查並註明）

排程（時區 Asia/Taipei）：
- 06:30 搜尋：收前一天 19:30 之後、當天 06:30（含）之前的貼文，07:00 交給我清單
- 19:30 搜尋：收當天 06:30 之後、19:30（含）之前的貼文，20:00 交給我清單
- 剛好 06:30 或 19:30 發的貼文只算進前一份，不重複、不遺漏

操作方式：
分批（每批約 5 個帳號）。先看主頁的貼文列表，再把時間窗內的每一則點進單篇頁面，以頁面下方的完整日期時間為準（換算成 Asia/Taipei），長文要讀全文；有引用貼文或外部連結的，以該出處填「原始來源」。

輸出格式：
每則一行，欄位用「｜」分隔、順序固定，沒有的欄位寫「—」：
帳號｜發文時間｜時間精度｜類型｜題材｜發文者看法｜重點｜原始來源｜提到的公司｜台灣相關｜備註｜連結

欄位規則：
- 發文時間：MM/DD HH:MM，以單篇頁面的完整時間為準，不要用「X 小時前」換算。
- 時間精度：精確／估算（讀不到完整時間時才寫估算）。
- 類型：原創／轉述／評論／轉推。
- 發文者看法：發文者本人的立場，偏多／偏空／中性。只轉述數據、沒有表態就寫中性；反諷照真正的意思判斷，並在備註寫「反諷」；同一則裡有方向相反的事實，拆成兩行。
- 重點：一句話，繁體中文台灣用語（輝達、美光、海力士、台積電、川普），數字照原文不換算。
- 原始來源：最初的出處（如 TrendForce、彭博、韓媒、公司公告）；發文者自己的看法寫「本人」，沒寫出處寫「未註明」。
- 提到的公司：只寫貼文真的提到的，不推論受惠股，不補股票代碼。
- 台灣相關：是／否（貼文有提到台灣公司或台灣廠區才算是）。
- 備註：僅預覽、反諷、與他則矛盾等。

收錄範圍：
- 只收半導體、AI、科技供應鏈、總經與政策相關的貼文；個人選股清單、加密貨幣、純股價技術分析不收。
- 每個帳號最多 5 則；置頂文和時間窗外的不收。
- 沒有相關貼文寫：帳號｜無相關發文
- 帳號不存在寫：帳號｜帳號不存在

清單最上面先寫一行：搜尋時間窗（開始–結束）、實際查了幾個帳號。
清單最後註明限制：可能漏掉的回覆、轉推；訂閱鎖定的貼文只依預覽，不猜內容。

不要加總結、綜合觀察或文字雲，只交逐則清單（純文字）。

請先把帳號清單和以上規則存下來，再建立排程，建好後告訴我第一次搜尋和第一次交清單的時間。
```

---

## 新聞網站收集

```
請幫我設定一個固定的新聞收集排程，並記住以下規則。你只負責收集新聞，不需要分析、總結或做文字雲。

網站清單：
第 1 批　富途焦點新聞（主力，最優先）：
https://news.futunn.com/hk/main
第 2 批　台股財經（主力）：
https://news.cnyes.com/news/cat/tw_stock
https://news.cnyes.com/news/cat/headline
https://www.ctee.com.tw/stock
https://money.udn.com/money/cate/5590
https://ec.ltn.com.tw/list/breakingnews
https://www.investor.com.tw/onlineNews/TodayNews.asp
https://www.moneydj.com/kmdj/news/newsreallist.aspx?a=mb06
https://www.moneydj.com/kmdj/common/listnewarticles.aspx?svc=NW&a=X0300012
第 3 批　台灣科技與研調（主力）：
https://www.digitimes.com.tw/tech/
https://technews.tw/
https://www.eettaiwan.com/
https://mashdigi.com/category/%E9%A0%AD%E6%A2%9D%E8%A9%B1%E9%A1%8C/
https://www.trendforce.com.tw/presscenter/news
https://www.nvidia.com/zh-tw/newsroom/news/
第 4 批　海外補充（只收提到台灣公司、台灣廠區、台股族群，或輝達、蘋果、美光等台廠主要客戶的新聞；時間不夠可跳過，並在清單最上面註明跳過）：
https://news.futunn.com/hk/main/live
https://www.cls.cn/
https://wallstreetcn.com/
https://www.thelec.kr/
https://www.etnews.com/news/section.html?id1=06
https://www.hankyung.com/tech

排程（時區 Asia/Taipei）：
- 每天 06:00 開始搜尋，收前一天 06:00 之後、當天 06:00（含）之前發布的新聞
- 07:00 之前把清單交給我
- 每天的時間窗前後相接（剛好 06:00 發布的只算進前一天那份），不重複、不遺漏

操作方式：
1. 未登入，依批次開每個網站的列表頁，先看標題，挑出時間窗內、符合收錄範圍的新聞。
2. 挑出來的每一則都點進文章頁讀全文（多頁文章要讀到最後一頁）。
3. 發布時間以文章頁為準：看標題下方的日期時間、作者列或頁首的發布資訊，換算成 Asia/Taipei。列表頁上的「X 小時前」不能當發布時間；真的找不到完整時間才寫估算。
4. 「重點」從內文寫，不要照抄標題。優先寫出內文裡的具體內容：數字（營收、年增率、價格、產能、金額、日期）、誰說的（公司、法人、研調、官員）、影響到哪些公司或產品。
5. 標題和內文說法不一致時（例如標題寫「確定」、內文只說「可能」，或數字不同），以內文為準，並在備註寫「標題與內文不符：…」。
6. 富途焦點新聞大多是重要新聞，時間窗內符合收錄範圍的都要點開讀全文，不限台灣相關。
7. 富途文章頁打不開（例如 403）時，依該則標註的原始出處（例如華爾街見聞、財聯社、智通財經），到原始網站搜尋同一篇報導讀全文；找到就以原始網站的連結、時間和內文為準，「網站」欄寫原始網站名稱，備註寫「富途轉載」。找不到才寫「僅標題」，連結仍要給富途單篇文章的網址。
8. 富途 7×24 快訊多半只有一兩句、沒有內文，直接依快訊內容寫，不用點開；同一件事富途焦點新聞已經收了，快訊就不重複列。
9. 付費或要登入的文章，只依看得到的部分寫，備註寫「僅部分內文」或「僅標題」，不猜內容。
10. 廣告、贊助內容、業配文、延伸閱讀和相關新聞連結不收。

輸出格式：
每則一行，欄位用「｜」分隔、順序固定，沒有的欄位寫「—」：
網站｜發布時間｜時間精度｜類型｜題材｜消息性質｜重點｜原始出處｜提到的公司｜台灣相關｜備註｜連結

欄位規則：
- 網站：網站名稱（例如 富途、富途快訊、華爾街見聞、鉅亨網、工商時報、經濟日報、MoneyDJ、DIGITIMES）。
- 發布時間：MM/DD HH:MM。
- 時間精度：精確／估算。
- 類型：新聞／快訊／公司公告／法說會／研調報告／評論。
- 消息性質：事實（已發生、已公告）／預估（研調或法人預測）／傳聞（消息人士、市場傳聞、未證實）／評論（作者觀點）。
- 重點：一到兩句話，繁體中文台灣用語（輝達、美光、海力士、台積電、川普），從內文擷取；數字、單位、漲跌幅照原文不換算；外文、簡體新聞翻成繁體中文。
- 原始出處：內文引述的最初來源（例如 公司公告、法說會、彭博、韓媒、TrendForce）；網站自己的報導寫「本站」；同一篇引述多個出處就都列出，最主要的寫在最前面。
- 提到的公司：只寫新聞真的提到的，不推論受惠股，不補股票代碼。
- 台灣相關：是（提到台灣公司、台灣廠區或台股族群）／否。
- 備註：只能用這幾種，可以並列：僅標題、僅部分內文、富途轉載、標題與內文不符：…、與他則矛盾：…；沒有就寫「—」。
- 連結：一定要是單篇文章的網址，不能是列表頁或首頁。

收錄範圍：
- 收：台灣科技、電子、半導體、通訊、能源與電力相關的上市櫃公司（營收、法說、擴產、訂單、公告）；台股科技族群（半導體、AI 伺服器、記憶體、PCB、光通訊、散熱電源、被動元件等）；台灣廠商的主要客戶與對手（輝達、蘋果、三星、海力士、美光等）；美國科技巨頭與 AI 公司的重大消息；半導體設備與材料；出口管制與關稅；台灣總經（央行、出口與外銷訂單、景氣燈號、匯率、電價）；會影響台股的國際總經（Fed、美債、油價）。
- 不收：生技醫療、金融保險、營建、傳產（跟科技供應鏈無關的）、ESG 獎項與認證、盤中漲跌播報、名嘴與投顧喊盤、券商目標價、陸股港股小公司、純政治、加密貨幣、生活娛樂。
- 第 1、2、3 批每個網站最多 10 則；第 4 批每個網站最多 3 則。
- 同一網站同一件事只列一則；不同網站報導同一件事，各自列出。
- 網站打不開或時間窗內沒有相關新聞：網站｜無相關新聞（或：網站｜無法開啟）

清單最上面先寫一行：搜尋時間窗（開始–結束）、實際查了幾個網站、幾個打不開、第 4 批有沒有跳過、富途有幾則改從原始出處讀到全文。
清單最後註明限制：未登入只能看公開內容；付費文章只依標題與看得到的內文；快訊頁只看得到最新一段，較早的快訊可能漏掉。

不要加總結、綜合觀察或文字雲，只交逐則清單（純文字）。

請先把網站清單和以上規則存下來，再建立排程，建好後告訴我第一次搜尋和第一次交清單的時間。
```
