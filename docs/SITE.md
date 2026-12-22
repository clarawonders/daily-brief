# 觀訊閣 網站說明（給接手的 Claude 看）

使用者 py 用兩個 Claude 帳號交替處理這個網站，記憶與對話不共享。**開始動手前先讀這份**，改完網站要把變更記在最下面的「變更紀錄」。

- 網站：GitHub Pages `clarawonders/daily-brief`（https://clarawonders.github.io/daily-brief/），檔案多半在 repo 根目錄。
- 使用者習慣：繁體中文、回覆簡短；在意手機版長度（打開第一個畫面要看到重點）；紅＝漲／偏多、綠＝跌／偏空（台股習慣）；不喜歡重複資訊與「整理方式」之類的說明文字。
- 交檔方式：使用者用 GitHub 網頁上傳。交檔時說清楚放哪個資料夾、是新檔還是覆蓋；目錄檔（json）直接給整份，不要叫使用者手動加逗號。

## 首頁 index.html

- 主導覽 8 張圖示卡片（戰情室、盤前新聞、X 熱詞雲、事件日曆、大盤籌碼、族群指數、綜合選股、型態篩選），電腦 4×2、手機 2 欄；「X 熱詞雲」連到 `x-cloud.html`。
- 盤前速覽／週末整理卡片（`#hero`）：樣式對齊下方的盤後整理（左側色條清單、空心圓編號），主色藍；左上標籤「盤前」／「週末」。
- 卡片底部三顆同款按鈕（同高、白底細框、淡色小圖示）：進入當日速覽（速）、新聞風向雲（新）、X 風向雲（X）。兩顆雲按鈕由程式讀 `news-cloud-index.json`、`x-index.json` 自動加上，不用改 DAYS。
- `history.html` 的每日卡片、`news.html` 頂端也會依同樣兩個目錄檔自動出現風向雲入口。

## 盤前新聞頁的「補充新聞」（Muse）

- 使用者有空時讓 Muse 抓新聞清單（不限盤前，可一天多次），Claude 用 `python scripts/muse_news.py muse.txt 日期 --at 時:分` 轉成 `muse-news/日期.json`（同一天多次會用連結去重合併；合併前先拿線上那份放進 muse-news/）。
- `news.html` 讀當天的 `muse-news/日期.json`，在「重點」分頁最上方顯示「補充新聞」：預設 5 則、可展開；跟自動清單同一連結的會略過；搜尋也會找這區。沒有檔案就不顯示。
- 使用者每次只要上傳那一個 json。

## 風向雲（X 風向雲／新聞風向雲）

完整做法在 `docs/skills/taiwan-sentiment-clouds/SKILL.md`（也可上傳成 Claude skill）。重點：

| 項目 | X 風向雲 | 新聞風向雲 |
|---|---|---|
| 資料 | Muse AI 收集 X 帳號貼文，使用者貼給 Claude | 自動：盤前新聞＋速覽全文（Actions）；或使用者貼 Muse 新聞清單做手動版 |
| 產生 | Claude 歸組 → `scripts/cloud_build.py` | 自動版 `scripts/news_cloud.py`（Gemini 歸組＋數字檢查） |
| 檔名 | `YYYY-MM-DD-am-x.html`／`-pm-x.html` | `YYYY-MM-DD-news-cloud.html` |
| 目錄 | `x-index.json` | `news-cloud-index.json`（`src`：auto／muse，muse 不被自動版覆蓋） |
| 入口 | `x-cloud.html`（打開目錄第一筆） | `news-cloud.html` |

- 模板：`cloud/templates/x-template.html`、`news-template.html`。「兩邊都有」對照已停用（`scripts/cloud_cross.py` 留著但不用）。
- 對應規則：新聞雲＝同一天；X 雲＝同一天「早」或前一天「晚」。
- Muse 指令（X、新聞兩份）在 skill 的 `references/muse-prompts.md`。Muse 只收集，分析一律由 Claude 做。
- 舊的 `x-hotwords.html`＋`xhot/` 保留，雲頁上方有「舊版 X 熱詞」連結。

## 其他頁面與近期決定（12/21 起，部分在其他對話完成，實作狀態以 repo 為準）

- **網站定位**：以 py 自己看為主；資料收集要合法；不做複雜權限控管（用 noindex／robots）；中國資料部分要特別小心。只能放在 GitHub。
- **首頁原則**：保持精簡，以各頁入口＋站內搜尋為主；主要功能按鈕放在最上方（放到底部時不好用）。保留現有頁面功能、往上加區塊，不要整頁換成新設計原型。
- **觀測台設計**（金／青色、深色 #08090d）：12/21 曾核准作為首頁設計，但 12/22 線上首頁仍是藍色版；目前首頁改版都以藍色版為底。風向雲頁面用的是觀測台色系。
- **歷史速覽**：首頁只留最近 5 天（一天一行），完整歷史在 `history.html`。
- **盤後整理**：首頁卡片＋完整頁；要有自動的 AI 重點摘要；盤前速覽與盤後整理都要標「AI 整理」。
- **亞股卡片**（原日韓 → 亞股，含中國）：首頁卡片保持簡短，完整版在 `asia.html`；要有日韓陸的最熱族群、成交值前幾名與新聞脈絡，不只價格；太陽誘電是日本被動元件指標；亞股盤後資料只保留 7 天。
- **主流的定義**（py 看資金流主要看主流族群）：主流雷達放在族群指數頁（`sector.html`），★／○ 以族群指數走勢圖自己的定義（`sector-marks.js`）為準，需 ≥2 檔創一年新高；另有「轉強觀察」△；預設看概念股分類。主流的其他觀察角度：成交值排行新進、大盤回測時抗跌；成交值歷史要回補到 2018 供回測。
- **PTT**：評估後決定不抓（邊際價值低）。

## 每日自動流程（.github/workflows/news.yml，台北 06:30 左右）

1. `news_collect.py`：盤前新聞清單 → `news/日期.json`
2. `brief_v2.py`：讀內文的 AI 盤前速覽 → `brief/日期.json`
3. `news_cloud.py`：新聞風向雲（失敗不影響其他步驟）
4. `us_charts.py`：美股 TOP20 走勢圖

## 變更紀錄

- 2026-12-21～22：新增 X 風向雲、新聞風向雲（含結論、5 點重點、手機精簡版）；首頁導覽改圖示卡片、盤前卡片改成與盤後同款、加風向雲入口；news.html、history.html 加風向雲入口；news.yml 加自動新聞風向雲；新增本說明與 skill。決定不抓 PTT（邊際價值低）。
- 2026-12-22 晚：新增 12/22 晚 X 風向雲（`2026-12-22-pm-x.html`）；停用「兩邊都有」對照，12/22 早 X 雲與 12/22 新聞雲重新產出、拿掉對照標示。
- 2026-12-23：盤前新聞頁加「補充新聞」（Muse 清單，不限盤前）；新增 `scripts/muse_news.py`、`muse-news/`；新聞風向雲以自動版為主，Muse 版有傳才覆蓋（src: muse）。
