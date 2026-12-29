#!/usr/bin/env python3
"""盤前速覽（自動新版，資料格式 v2，brief2.html 顯示）。和舊版 brief_auto.py 的差別：會讀內文，不是只看標題。
步驟：
  1 富途「要聞」頁＋「成交額 TOP20」全文（用瀏覽器讀，不需登入）
  2 和當天的盤前新聞清單合併，請 Gemini 挑最多 18 件並標重要度；重要的全留、不重要的不湊，每天約 6～15 件，不分國內外（看對台股供應鏈的影響、是不是新消息、有沒有具體數字；人名不加分）
  3 去讀這些新聞的內文
  4 請 Gemini 依內文寫重點。寫出來的每個數字都要在原文找得到，找不到的那一句直接刪掉；只讀到標題的會註明
  5 族群漲跌、營收年增、股價由程式用網站自己的資料計算，不讓 AI 填
輸出：brief/YYYY-MM-DD.json（手動版不覆蓋）。測試：BRIEF_TEST=1 → 只寫 brief/test.json，網址 brief2.html?d=test
正式執行時如果失敗，會改用舊版 brief_auto.py，不會整天沒有速覽。"""
import datetime as dt, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brief_auto as A
import story
from zoneinfo import ZoneInfo

TPE = dt.timezone(dt.timedelta(hours=8))
TEST = os.environ.get("BRIEF_TEST") == "1"
MAIN = "https://news.futunn.com/hk/main"
PICK, SHOW, BODY = 18, 15, 2600          # 先挑幾件、最多留幾件（實際幾件看當天，見 choose()）、每篇內文最多幾個字
LEAST = 8                                # 再平淡的日子也至少留幾件（2026-12-28 從 6 改 8）
CAND = 12                                # AI 至少交幾件候選；交太少，LEAST 就沒東西可補
OLDN = 3                                 # 舊聞比對最近幾份速覽（只比前一份的話，隔一天的舊聞會再出現）
TWMIN = 3                                # 直接影響台股的不到這個數，就把剩下的台股消息補在後面（不換掉別的，當天沒有就算了）
W7 = "一二三四五六日"


def load(p, d=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def bar(i, n, t0, s):
    el = time.time() - t0
    print(f"   [{i:2}/{n}] {'█' * (i * 20 // n):<20} {i * 100 // n:3}% 約剩 {el / i * (n - i):.0f} 秒　{s}", flush=True)


# ---------- 文字：中港用語換成台灣用語、檢查數字 ----------
REP = dict((load("data/news-filter.json", {}) or {}).get("replace") or {})
REP.update({"萬億": "兆", "谷歌": "Google", "美國超微公司": "超微", "美光科技": "美光", "伯克希爾": "波克夏", "存儲": "記憶體", "納斯達克": "那斯達克",
            "高通脹": "高通膨", "通脹": "通膨", "衛星互聯網": "衛星網路", "互聯網": "網路", "定製": "客製化", "算力芯片": "算力晶片", "期權": "選擇權", "質量": "品質"})
_RK = sorted(REP, key=len, reverse=True)
_RX = re.compile("|".join(map(re.escape, _RK)))


def tw(s):
    return _RX.sub(lambda m: REP[m[0]], str(s or "")).strip()


def nums(s):
    """抓出文字裡的數字（去掉千分位）"""
    s = re.sub(r"(?<=\d)[,，](?=\d{3})", "", str(s or ""))
    return [(float(x), len(x.split(".")[1]) if "." in x else 0) for x in re.findall(r"\d+(?:\.\d+)?", s)]


def backed(out, src):
    """out 裡的每個數字都要在 src 找得到；允許四捨五入到較少小數位"""
    S = [a for a, _ in nums(src)]
    return all(any(abs(round(b, d) - a) < 1e-9 for b in S) for a, d in nums(out))


def about(x, b):
    """內文和標題是不是同一件事"""
    if len(re.findall(r"[一-鿿]", b[:1500])) > 150:
        g = lambda t: {t[j:j + 2] for j in range(len(t) - 1)}
        return len(g(x["t"]) & g(b[:6000])) >= 4
    w = {a.lower() for a in re.findall(r"[A-Za-z]{3,}|\d{2,}", x["t"] + " " + str(x.get("o") or ""))}      # 英文、韓文網站：標題是翻譯過的，比對公司名和數字
    return sum(a in b.lower() for a in w) >= min(2, len(w)) and bool(w)


def units(s):
    """英文金額補上中文單位的數字，方便比對：1.5 billion＝15 億、300 million＝3 億＝30,000 萬"""
    out = []
    for a, u in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*(trillion|billion|million)\b", s, re.I):
        v = float(a.replace(",", "")); u = u[0].lower()
        out += [v * 10, v * 1000 / 1000] if u == "b" else [v / 100, v * 100] if u == "m" else [v]
    return " ".join(f"{v:.4f}".rstrip("0").rstrip(".") for v in out)


ADV = re.compile(r"買進|賣出|加碼|減碼|佈局|布局|進場|逢低|逢高|開盤有望|具支撐|可望上漲|值得留意買")


def txt(s, n):
    return tw(re.sub(r"\s+", " ", re.sub(r"[*#`]", "", str(s or ""))))[:n].strip()


def fit(s, n, top=60):
    """標題、重點太長時，退到最後一個完整的句讀，不從字中間切斷；找不到句讀就整句留著（最多 top 字）"""
    s = txt(s, 400).rstrip("。")
    if len(s) <= n:
        return s
    i = max(s.rfind(c, 0, n + 1) for c in "，；。")
    return s[:i] if i >= 10 else s if len(s) <= top else s[:top - 1] + "…"


def link(u):
    """比對是不是同一篇文章用；gu.qq 的文章編號在 # 後面，要留著"""
    if "gu.qq.com" in u:
        m = re.search(r"[?&]id=(\w+)", u)
        return m.group(1) if m else u
    m = re.search(r"futunn\.com/.*?(?:post|flash)/(\d+)", u)
    return "futu" + m.group(1) if m else u.split("?")[0]


def stale(L, OLD, SL=()):
    """最近幾份速覽寫過的：主要出處是同一篇就拿掉；同一件事但有新報導的降成「可看」（追蹤主線不降，它本來就天天有進展）"""
    urls = {link(u) for e in OLD for _, u in e.get("src") or []}; out = []
    for x in L:
        if x["src"] and link(x["src"][0][1]) in urls:
            print(f"   舊聞，拿掉：{x['t'][:30]}", flush=True); continue
        if x["_l"] > 1 and not story.hit(x["t"], SL) and any(story.same(x, {**e, "b": e["b"] if isinstance(e.get("b"), list) else []}) for e in OLD):
            print(f"   前幾天寫過，降為可看：{x['t'][:30]}", flush=True); x["_l"] = 1
        out.append(x)
    return out


# ---------- 1. 用瀏覽器讀頁面 ----------
class Web:
    def __enter__(self):
        from playwright.sync_api import sync_playwright
        self.p = sync_playwright().start()
        self.b = self.p.chromium.launch()
        self.c = self.b.new_context(locale="zh-HK", timezone_id="Asia/Taipei")
        self.c.route("**/*", lambda r: r.abort() if r.request.resource_type in ("image", "media", "font") else r.continue_())
        self.g = self.c.new_page()
        return self

    def __exit__(self, *a):
        try:
            self.b.close(); self.p.stop()
        except Exception:
            pass

    def main(self, more):
        """要聞清單 [(標題, 網址, 時間戳或 None)]"""
        self.g.goto(MAIN, timeout=60000, wait_until="domcontentloaded")
        self.g.wait_for_selector("a[href*='/post/']", timeout=30000)
        for _ in range(more):                                # 往前多抓：按「加載更多」
            try:
                self.g.get_by_text("加載更多").last.click(timeout=5000)
                self.g.wait_for_timeout(2500)
            except Exception:
                break
        L = self.g.evaluate("""[...document.querySelectorAll("a[href*='/post/'],a[href*='/flash/']")].filter(a=>a.querySelector('h2')).map(a=>[a.querySelector('h2').innerText.trim(),a.href,a.innerText])""")
        out, seen = [], set()
        for t, u, full in L:
            u = u.split("?")[0]
            if u in seen or not t:
                continue
            seen.add(u); out.append((t, u, when(full.replace(t, " "))))
        return out

    def body(self, u):
        """內文段落。先找文章本體，找不到才收整頁的 <p>"""
        self.g.goto(u, timeout=45000, wait_until="domcontentloaded")
        js = """()=>{const c=s=>(s||'').replace(/\\s+/g,' ').trim();
let best='';for(const s of document.querySelectorAll('script[type="application/ld+json"]')){try{const w=JSON.parse(s.textContent),q=[].concat(w,w['@graph']||[]);for(const x of q)if(x&&x.articleBody&&c(x.articleBody).length>best.length)best=c(x.articleBody)}catch(e){}}
if(best.length>300)return best;
const boxes=[...document.querySelectorAll('article,[itemprop=articleBody],.caas-body,.atoms,.indent,.entry-content,.inner,main')].map(e=>[...e.querySelectorAll('p')].map(p=>c(p.innerText)).filter(x=>x.length>14).join('\\n')).sort((a,b)=>b.length-a.length);
const all=[...document.querySelectorAll('p')].map(p=>c(p.innerText)).filter(x=>x.length>14).join('\\n');
return boxes[0]&&boxes[0].length>200?boxes[0]:all}"""
        x = ""
        for _ in range(6):                                   # 有些頁面要等一下才出現內文
            self.g.wait_for_timeout(1200)
            x = self.g.evaluate(js)
            if len(x) > 250:
                break
        x = re.split(r"編輯[/／]\w+|譯文內容由第三人|以上內容僅用作資訊|風險提示及免責", x)[0]
        return x.strip()


def when(s):
    """要聞列表的時間：05:45／12/18 21:44／15分鐘前／3小時前／昨天 21:00"""
    now = dt.datetime.now(TPE)
    m = re.search(r"(\d+)\s*(分鐘|小時)前", s)
    if m:
        return (now - dt.timedelta(minutes=int(m[1]) * (60 if m[2] == "小時" else 1))).timestamp()
    m = re.search(r"(?:(\d{1,2})/(\d{1,2})|(昨[天日]))?\s*(\d{1,2}):(\d{2})\s*$", s.strip())
    if not m:
        return None
    d = now.replace(hour=int(m[4]), minute=int(m[5]), second=0, microsecond=0)
    if m[1]:
        d = d.replace(month=int(m[1]), day=int(m[2]))
        if d > now + dt.timedelta(days=2):
            d = d.replace(year=d.year - 1)
    elif m[3]:
        d -= dt.timedelta(days=1)
    return d.timestamp()


# ---------- 美股成交額 TOP20（只讀來寫 3 則重點，不公開排行） ----------
NAME = {"ANT": "Anthropic", "SPCX": "SpaceX", "MU": "美光", "NVDA": "輝達", "AAPL": "蘋果", "AVGO": "博通", "MSFT": "微軟", "AMZN": "亞馬遜", "TSLA": "特斯拉",
        "AMD": "超微", "GOOGL": "Google-A", "GOOG": "Google-C", "META": "Meta", "BRK-B": "波克夏-B", "SNDK": "閃迪", "CSCO": "思科", "INTC": "英特爾",
        "PLTR": "Palantir", "ORCL": "甲骨文", "TSM": "台積電 ADR", "ARM": "Arm", "MRVL": "邁威爾", "LITE": "Lumentum", "QCOM": "高通", "ASML": "艾司摩爾"}
LINK = {"ANT": "AI 伺服器代工", "NVDA": "AI 伺服器代工", "AMD": "AI 伺服器代工", "ORCL": "AI 伺服器代工", "SMCI": "AI 伺服器代工", "DELL": "AI 伺服器代工",
        "SPCX": "低軌衛星／太空", "ASTS": "低軌衛星／太空", "RKLB": "低軌衛星／太空", "MU": "記憶體 IC／製造", "SNDK": "記憶體模組／控制", "WDC": "記憶體模組／控制", "STX": "記憶體模組／控制",
        "AAPL": "光學鏡頭", "AVGO": "IC 設計：ASIC／IP", "MRVL": "IC 設計：ASIC／IP", "ARM": "IC 設計：ASIC／IP", "MSFT": "資安軟體／服務（含 PQC）", "PANW": "資安軟體／服務（含 PQC）", "CRWD": "資安軟體／服務（含 PQC）",
        "TSLA": "汽車零組件", "CSCO": "網通設備", "ANET": "網通設備", "LITE": "光收發／光被動", "COHR": "光收發／光被動", "TSM": "晶圓代工", "AMAT": "先進封裝設備", "VRT": "散熱", "GEV": "重電／電力設備", "QCOM": "IC 設計：手機／網通／介面"}
RANK = re.compile(r"第\s*(\d{1,2})\s*名\s*\$?\s*([^$()（）]{1,40}?)\s*[(（]\s*([A-Z][A-Z.\-]*?)\.US\s*[)）]\s*\$?\s*收\s*([漲升跌平])\s*([\d.]+)?\s*[%％]?\s*[，,]?\s*成交(?:額)?\s*([\d,.]+)\s*億")


def top_day(ts, md, now):
    """TOP20 是哪一個美股交易日：以文章發布時間換算紐約日期為準（富途的開頭不一定寫日期）；沒有發布時間才看內文日期，都沒有就用最近一個平日"""
    if not ts and md:
        d = dt.date(now.year, *md)
        return d.replace(year=d.year - 1) if d > now.date() else d
    t = dt.datetime.fromtimestamp(ts or now.timestamp(), ZoneInfo("America/New_York"))
    d = t.date() if t.hour >= 13 else t.date() - dt.timedelta(days=1)      # 13 點：半日市也已收盤
    while d.weekday() > 4:
        d -= dt.timedelta(days=1)
    return d


def parse_top(x):
    ms = list(RANK.finditer(x)); rows = []
    for i, m in enumerate(ms):
        y = m[3].replace(".", "-"); p = float(m[5] or 0)
        rows.append({"r": int(m[1]), "n": NAME.get(y, tw(m[2])), "y": y, "p": -p if m[4] == "跌" else p, "a": float(m[6].replace(",", "")),
                     "_x": tw(x[m.end():ms[i + 1].start() if i + 1 < len(ms) else m.end() + 260])[:420]})
    d = re.search(r"(\d{1,2})\s*月\s*(\d{1,2})\s*日", x[:200])
    return rows, (int(d[1]), int(d[2])) if d else None, tw(x[:ms[0].start()]) if ms else ""


# ---------- 網站自己的資料：族群與個股漲跌、營收 ----------
class Mkt:
    def __init__(s):
        P = load("data/prices.json"); s.d = P["dates"][-1]; s.C = P["c"]
        s.G = load("groups.json")["themes"]; s.R = {}; s.V = {}
        try:
            t = open("screener-data.js", encoding="utf-8").read(); s.R = json.JSONDecoder().raw_decode(t[t.index("{"):])[0]["R"]
        except Exception:
            pass
        TV = load("data/tv-history.json", {}) or {}
        if TV:
            s.V = TV[max(TV)]
        s.N = {v[0]: c for c, v in s.R.items()}

    def chg(s, c):
        a = s.C.get(c) or []
        return round((a[-1] / a[-2] - 1) * 100, 1) if len(a) > 1 and a[-1] and a[-2] else None

    def name(s, c):
        return (s.R.get(c) or [c])[0]

    def grp(s, g):
        """族群平均漲跌、成交最大的三檔"""
        L = [(c, s.chg(c)) for c in s.G.get(g, [])]; L = [x for x in L if x[1] is not None]
        if not L:
            return None, []
        big = sorted(L, key=lambda x: -(s.V.get(x[0]) or 0))[:3]
        return round(sum(x[1] for x in L) / len(L), 1), [[s.name(c), p] for c, p in big]


# ---------- Gemini ----------
def ask(p, tag):
    t = time.time(); r = A.ask(p)
    print(f"   {tag}：{time.time() - t:.0f} 秒", flush=True)
    return r


P1 = """你是台股盤前新聞編輯。從下面的新聞標題，挑出對「台股接下來的盤勢與供應鏈」最重要的事，依重要性排序，至少 {MIN} 件、最多 {N} 件。真正重要的有幾件就標幾件，其餘照實標 lv 1，程式會再篩，不要為了湊數提高重要度。
同一件事的多則標題要合併成一件（ids 把編號都列出來，內容最具體的放最前面）。

評分看三件事：
1. 影響有多直接：會改變整個市場或一個大族群的看法（龍頭公司財報財測、資本支出、漲價缺貨、訂單、擴產、出口管制、央行決策、重大併購）。
2. 是不是新消息：最近寫過、今天沒有新進展的不要挑。同一件事前後說法不同（例如先說會簽、後來改口不簽），以時間最新的為準，ids 把最新的放最前面。
3. 有沒有具體內容：有數字、公司、時程的優先。

不要挑：單純的漲跌收盤行情、喊盤與股價預測、投顧名嘴看法、除權息、和台股供應鏈無關的政治或人物新聞、沒有台股關聯的陸股港股、週末讀物與長文預測、一般消費新聞。
不要因為標題有川普、馬斯克、黃仁勳就加分，要看事情本身。
涵蓋面要夠：總經與大盤最多 3 件，同一個族群最多 3 件。
排序只看對台股的影響大小，不分國內外：會牽動整體市場的國際大事（聯準會、關稅、出口管制、美國大廠財報與資本支出）該排前面就排前面，不要為了放台灣公司而往後排。
排完之後檢查一次：裡面最好有 5 件以上直接影響台灣上市櫃公司或台股族群（公司本身的營收、法說財測、訂單、擴產、漲價，或主要客戶、競爭對手的動作會直接改變台廠生意）。看內容，不看是哪家媒體報的。標了（台股）的是標題提到台灣公司的。真的不夠就用別的補，不要拿不重要的當重要。
只有標題、沒有內文的也可以挑，一樣照重要性排。
每件加上 tw：直接影響台股寫 1，不是寫 0。
每件加上 lv（重要度，要從嚴）：3＝必看，可能改變大盤或一個大族群的走勢，平常的日子 1～3 件，沒有就不要給；2＝重要，有具體的新事實，會影響某個族群或龍頭公司的生意；1＝可看，影響小、還很遠、或只是延續舊消息。

最近幾天已經寫過的：
{OLD}

lv 是 3 的再加 q：1～3 個搜尋字（3～10 字，要能專指這件事，例如「晶片管制法」；不要只寫公司名或「AI」「財報」），之後每天會用它追後續。
標了（主線）的是還沒結束的大事：只要今天有新進展（時程、細節、各方回應、台廠影響），就算前幾天寫過也要挑一件，標題寫新進展。

只輸出 JSON：{{"ev":[{{"ids":["N12","F3"],"lv":2,"q":[],"tw":1,"c":"分類（2～6 字，例如：記憶體、AI 算力、晶圓代工、ABF 載板、總經、大盤、光通訊、PQC 資安）"}}]}}

新聞（編號｜時間｜標題）：
{NEWS}"""

P2 = """你是台股盤前研究助理。下面是 {N} 件事的新聞內文，請各寫成一則重點，用繁體中文、台灣用語（輝達、美光、聯準會、晶片、記憶體）。

規則：
- 只能寫內文裡有的事實。數字照原文，不要自己計算（英文的 billion、million 可以換成億、萬，其他單位不要換算），不要補內文沒有的公司、日期或原因。
- 用自己的話寫短句，不要照抄原文句子。專有名詞第一次出現時，用幾個字說明它是什麼。
- t：標題，22 字內，寫清楚「誰做了什麼」，盡量帶一個最重要的數字。不要用問句、驚嘆號或「震撼」「暴衝」這類詞。
- k：一句補充，28 字內，寫標題沒有的資訊（例如時程、相關股價反應、比較基準）。不要重複標題。
- b：2～4 點，每點 45 字內，寫細節：金額、時程、數量、對象、公司怎麼說。和 t、k 不重複。
- 內文說法不一致或還沒證實的，要寫出來（例如「公司否認」「媒體報導，尚未證實」）。
- 不預測股價，不給買賣建議。
- 內文和這件事無關，或太少寫不出來，就把 b 設成空陣列。

只輸出 JSON：{{"ev":[{{"i":編號數字,"t":"","k":"","b":["",""]}}]}}

{BODY}"""

P3 = """你是台股盤前研究助理。下面是美股成交額排行的報導。請挑出 3 件對台股投資人最有用的事，用繁體中文、台灣用語，用自己的話寫，不要照抄。
- 要有具體原因（消息、訂單、報價、財報、政策）。只說漲跌、沒有原因的不要挑；講同一件事的幾家公司合成一則。
- 優先挑和台股供應鏈有關的：晶片、記憶體、設備、AI 伺服器、網通、資安、蘋果供應鏈。三則盡量是不同族群。
- 只能用原文有的事實，數字照原文；原文是傳聞或預期的，要寫「傳」「市場預期」。不預測、不給建議。
- 不要寫名次、成交額，也不要列出整張排行。不要提台股的漲跌。
h：重點，12 字內，例如「記憶體被拋售」。b：發生什麼事、為什麼、主要個股漲跌多少，55 字內。r：這則講的是哪幾名（最主要的放最前面）。

只輸出 JSON：{{"pts":[{{"h":"","b":"","r":[1]}}]}}

總述：{HEAD}

{ROWS}"""

P4 = """你是台股盤前研究助理。根據今天的重點與公司公告，整理下面四項，用繁體中文、台灣用語。只能用材料裡的事實，數字照原文，不預測股價，不給買賣建議。

1. one：一句話總結今天盤前重點，48 字內，把 2～3 個主要族群或關鍵字用【】框起來。
2. gr：今天的重點會影響到的台股族群，挑 5 個。g 只能從「族群名單」照抄；d 是消息方向，只能寫 偏多、偏空 或 分歧；w 是原因，22 字內；e 是根據哪一件重點（編號數字）。
3. st：值得看的台股公司消息，6～8 則，從「公司公告」和重點裡挑。優先：擴產、資本支出、訂單、籌資（現金增資、私募、可轉債）、獲利、併購。不要：例行公告、受邀參加法說會、注意股自結數。
   id 是公告編號（例如 M3）或重點編號（例如 E4）；n 是台股公司名稱；c 是類別（擴產、訂單、籌資、獲利、投資、併購、澄清…）；t 是 24 字內重點；b 是 1～2 句說明，70 字內。
   子公司的公告，要寫清楚是子公司。籌資類要提到股本會增加。
4. cal：材料裡明確寫到的未來時間點（今天是 {TODAY}），最多 6 個。d 寫成 12/21、1 月中、1Q27 這種格式；t 是 22 字內；g 是相關族群或公司；e 是根據哪一件重點（編號數字）。沒有明確日期的不要寫。

只輸出 JSON：{{"one":"","gr":[{{"g":"","d":"","w":"","e":1}}],"st":[{{"id":"","n":"","c":"","t":"","b":""}}],"cal":[{{"d":"","t":"","g":"","e":1}}]}}

族群名單：{GR}

今天的重點：
{EV}

公司公告：
{MO}"""


TWX = re.compile(r"台股|台灣|臺灣|台廠|台商|台系|國內(?:廠商|業者)|經濟部|外銷訂單|加權指數|櫃買")


def tw_words():
    """台灣上市櫃公司名稱：3 個字以上的全部，兩個字的只收族群名單裡不容易混淆的"""
    try:
        import news_filter as F
        W = {w for w in F.tw_names() | F.tw_short() if len(w) >= 2}
        return re.compile("|".join(map(re.escape, sorted(W, key=len, reverse=True)))) if W else TWX
    except Exception as e:
        print(f"   台股公司名單讀取失敗：{e}", flush=True)
        return TWX


def choose(L):
    """則數看當天：重要度 3（必看）、2（重要）全留，最多 SHOW 件；1（可看）只在不到 LEAST 件、或台股消息不到 TWMIN 件時補。順序照重要性"""
    a = [x for x in L if x["_l"] >= 2][:SHOW]
    for x in L:
        if x not in a and len(a) < SHOW and (len(a) < LEAST or (x.get("tw") and sum(bool(y.get("tw")) for y in a) < TWMIN)):
            a.append(x)
    return sorted(a, key=lambda x: (-x["_l"], L.index(x)))


def src_name(x):
    h = re.sub(r"^https?://(www\.)?", "", x["u"]).split("/")[0]
    n = "富途" if "futunn" in h else (x.get("src") or {"ec.ltn.com.tw": "自由時報"}.get(h) or h)
    return n.split("・")[0] + " " + dt.datetime.fromtimestamp(x["ts"], TPE).strftime("%-m/%-d")


def merge_cal(new, old, today):
    """新抓到的日程＋前一份還沒到期的＋固定的月營收日"""
    def key(s):
        m = re.match(r"(\d{1,2})/(\d{1,2})", s)
        if m:
            try:
                d = dt.date(today.year, int(m[1]), int(m[2]))
            except ValueError:
                return None
            return d if d >= today - dt.timedelta(days=60) else d.replace(year=d.year + 1)
        m = re.match(r"(\d{1,2})\s*月", s)
        if m and 1 <= int(m[1]) <= 12:
            d = dt.date(today.year, int(m[1]), 20)
            return d if d >= today - dt.timedelta(days=60) else d.replace(year=d.year + 1)
        m = re.match(r"([1-4])Q(\d\d)|([12])H(\d\d)", s)
        if m:
            return dt.date(2000 + int(m[2] or m[4]), int(m[1]) * 3 if m[1] else int(m[3]) * 6, 28)
        return None
    nx = (today.replace(day=1) + dt.timedelta(days=32)).replace(day=10) if today.day > 10 else today.replace(day=10)
    fixed = [[f"{nx.month}/{nx.day}", "前", f"{(nx.month - 2) % 12 + 1} 月營收公布", "全市場"]]
    out, seen = [], []
    for x in new + [o for o in old if len(o) == 4] + fixed:
        k = key(x[0]); g = {x[2][i:i + 2] for i in range(len(x[2]) - 1)}
        if not k or k < today or any(len(g & s) >= max(3, .5 * min(len(g), len(s))) and (dd == k) for s, dd in seen):
            continue
        seen.append((g, k))
        if re.match(r"\d{1,2}/\d", x[0]) and x[1] != "前":
            x[1] = "週" + W7[k.weekday()]
        out.append((k, x))
    return [x for _, x in sorted(out, key=lambda z: z[0])][:8]


def build():
    now = dt.datetime.now(TPE); day = now.strftime("%Y-%m-%d")
    if not TEST and (load(f"brief/{day}.json", {}) or {}).get("src") not in (None, "auto"):
        print(f"brief/{day}.json 是手動版，不覆蓋"); A.write_days(); return None
    nd = day if os.path.exists(f"news/{day}.json") else max(f[:10] for f in os.listdir("news") if re.fullmatch(r"\d{4}-\d\d-\d\d\.json", f))
    news = load(f"news/{nd}.json"); fx = []
    if news.get("fx") and os.environ.get("PAGE_PASSWORD"):
        try:
            fx = A.decrypt_secret(news["fx"], os.environ["PAGE_PASSWORD"])
        except Exception:
            print("重點追蹤新聞解不開（略過）", flush=True)
    gap = {0: 78, 6: 50}.get(now.weekday(), 34)              # 星期一往回看到星期五晚上
    cut = now.timestamp() - gap * 3600
    M = Mkt()
    with Web() as w:
        # 1
        print("[1/6] 讀富途要聞與成交額 TOP20", flush=True)
        futu = w.main(4 if gap > 70 else 2 if gap > 40 else 1)
        F = [(t, u, s) for t, u, s in futu if (s or now.timestamp()) >= cut]
        print(f"   要聞 {len(futu)} 則，最近 {gap} 小時內 {len(F)} 則", flush=True)
        top, head, rows = None, "", []
        hit = next(((t, u, s) for t, u, s in futu if re.search(r"TOP\s*20", t, re.I)), None)
        if hit:
            try:
                rows, md, head = parse_top(w.body(hit[1]))
                td = top_day(hit[2], md, now)
                if (now.date() - td).days > 5:
                    rows = []; print(f"   TOP20 是 {td} 的，太舊，不用", flush=True)
                top = {"d": td.isoformat(), "src": [f"富途 {td.month}/{td.day}", hit[1]]}
            except Exception as e:
                print(f"   TOP20 讀取失敗：{str(e)[:100]}", flush=True)
        print(f"   TOP20 解析 {len(rows)} 檔" + (f"（美股 {top['d']}）" if rows and top else ""), flush=True)
        if len(rows) < 10:
            print("::warning::盤前速覽：美股 TOP20 " + ("要聞裡找不到文章" if not hit else f"只解析到 {len(rows)} 檔，請檢查富途文章格式"), flush=True)
        # 2
        print("[2/6] 挑重點", flush=True)
        IT = {}
        for i, x in enumerate(sorted(news["items"], key=lambda x: -x["ts"])[:360], 1):
            IT[f"N{i}"] = {"t": tw(x["t"]), "u": x["u"], "ts": x["ts"], "src": x.get("src"), "c": x.get("c"), "o": x.get("o")}
        for i, x in enumerate(fx[:30], 1):
            IT[f"P{i}"] = {"t": tw(x["t"]), "u": x["u"], "ts": x["ts"], "src": x.get("src"), "_p": 1}
        for i, (t, u, s) in enumerate([x for x in F if not re.search(r"TOP\s*20|週末讀物|牛股|短視頻", x[0])], 1):
            IT[f"F{i}"] = {"t": tw(t), "u": u, "ts": s or now.timestamp()}
        TWN = tw_words(); SL = story.active(day)
        prev = sorted(f[:10] for f in os.listdir("brief") if re.fullmatch(r"\d{4}-\d\d-\d\d\.json", f) and f[:10] < (nd if TEST else day))
        OB = load(f"brief/{prev[-1]}.json", {}) if prev else {}
        OLD = [{**e, "_d": f[5:]} for f in prev[-OLDN:] for e in (load(f"brief/{f}.json", {}) or {}).get("ev", []) if e.get("t")]
        line = lambda k, x: f"{k}｜{dt.datetime.fromtimestamp(x['ts'], TPE):%m/%d %H:%M}｜{x['t'][:110]}" + (f"（{x['c']} 家報導）" if x.get("c") else "") + ("（編輯精選）" if k[0] == "F" else "") + ("（台股）" if TWN.search(x["t"]) or TWX.search(x["t"]) else "") + ("（主線）" if story.hit(x["t"], SL) else "")
        r = ask(P1.format(N=PICK, MIN=CAND, OLD="\n".join(f"- {e['_d']} {e['t']}" for e in OLD) or "（沒有）", NEWS="\n".join(line(k, x) for k, x in IT.items())), "挑選")
        EV, used = [], set()
        for e in r.get("ev", []):
            ids = [i for i in e.get("ids", []) if i in IT and i not in used][:6]
            if ids:
                used.update(ids); EV.append({"ids": ids, "c": txt(e.get("c"), 8), "tw": str(e.get("tw")) in ("1", "True"),
                           "q": e.get("q") if isinstance(e.get("q"), list) else [], "lv": int(e["lv"]) if str(e.get("lv")) in ("1", "2", "3") else 2 if len(EV) < 10 else 1})   # AI 沒標重要度時，前 10 件當作重要
        EV = EV[:PICK]
        if len(EV) < 3:
            raise RuntimeError(f"只挑到 {len(EV)} 件")
        for s, ids in story.missed(SL, IT, [e["ids"] for e in EV]):     # 漏網檢查：主線有新報導卻沒挑到，補一則
            print(f"   漏網補上：{s['n']}（{len(ids)} 則）", flush=True)
            EV.insert(min(3, len(EV)), {"ids": ids, "c": txt(s["n"], 8), "tw": False, "q": [], "lv": 2})
        if not TEST:
            try:                                             # 必看的事自動追 14 天（重點追蹤的不寫進公開檔）
                L = story.learn(day, [(IT[e["ids"][0]]["t"], e["q"]) for e in EV if e["lv"] == 3 and not any(IT[k].get("_p") for k in e["ids"])])
                print("   自動追蹤：" + ("、".join(x["n"] for x in L) or "沒有"), flush=True)
            except Exception as err:
                print(f"   自動追蹤失敗（不影響速覽）：{type(err).__name__} {err}", flush=True)
        # 3
        print(f"[3/6] 讀內文：{len(EV)} 件", flush=True); t0 = time.time()
        for i, e in enumerate(EV, 1):
            e["x"], e["src"] = [], []
            for k in sorted(e["ids"], key=lambda k: "futunn" not in IT[k]["u"]):
                if len(e["x"]) >= 2 or len(e["src"]) >= 4:
                    break
                x = IT[k]
                try:
                    b = tw(re.sub(r"\$([^$()]{1,30}?)\s*\([A-Z0-9.\-]+\)\$", r"\1", w.body(x["u"])))   # $美光科技(MU.US)$ → 美光科技
                except Exception:
                    b = ""
                ok = len(b) > 200 and about(x, b)            # 內文要真的和標題有關，擋掉登入頁之類
                if ok:
                    e["x"].append(b[:BODY])
                e["src"].append((ok, [src_name(x), x["u"]]))
                time.sleep(1)
            hide = any(IT[k].get("_p") for k in e["ids"])
            bar(i, len(EV), t0, ("（重點追蹤）" if hide else IT[e["ids"][0]]["t"][:34]) + f"　內文 {sum(map(len, e['x']))} 字")
    # 4
    print("[4/6] 依內文寫重點，檢查數字", flush=True)
    for e in EV:
        e["tt"] = [IT[k]["t"] for k in e["ids"]]
        e["all"] = " ".join(e["tt"] + e["x"]); e["all"] += " " + units(e["all"])
        good = [s for ok, s in e["src"] if ok]
        e["src"] = (good or [s for _, s in e["src"]])[:3]
    R2 = {}
    full = [i for i, e in enumerate(EV, 1) if e["x"]]
    for part in (full[:7], full[7:14], full[14:]):
        if part:
            blk = "\n\n".join(f"===== 第 {i} 件 =====\n標題：" + "；".join(EV[i - 1]["tt"][:3]) + "\n內文：\n" + "\n---\n".join(EV[i - 1]["x"]) for i in part)
            try:
                for z in ask(P2.format(N=len(part), BODY=blk), f"撰寫第 {part[0]}～{part[-1]} 件").get("ev", []):
                    R2[int(z.get("i", 0))] = z
            except SystemExit as err:
                print(f"   這一批失敗：{err}", flush=True)
    out, cutn = [], 0
    for i, e in enumerate(EV, 1):
        z = R2.get(i) or {}
        b = [fit(y, 80, 110) for y in z.get("b") or []]
        keep = [y for y in b if y and backed(y, e["all"]) and not ADV.search(y)][:4]; cutn += len([y for y in b if y]) - len(keep)
        t = fit(z.get("t"), 34); k = fit(z.get("k"), 46)
        if not t or not backed(t, e["all"]) or ADV.search(t):
            t = fit(e["tt"][0], 40)
        if not backed(k, e["all"]) or ADV.search(k):
            k = ""; cutn += 1
        if not keep:
            k, keep = k or "只讀到標題", ["這一則只讀到標題，細節請點出處。"]; e["h"] = 1
        out.append({"c": e["c"], "t": t, "k": k, "b": keep, "src": e["src"], **({"h": 1} if e.get("h") else {}),
                    **({"tw": 1} if e["tw"] and (TWN.search(e["all"]) or TWX.search(e["all"])) else {}), "_a": e["all"], "_l": e["lv"]})   # AI 說直接影響台股，內容也真的提到台灣公司才算
    out = choose(stale(story.dedupe(out), OLD, SL))                                        # 只讀到標題的不往後排，照重要性
    if sum(not x.get("h") for x in out) < min(3, (len(out) + 1) // 2):
        raise RuntimeError("幾乎都讀不到內文")
    print(f"   完成 {len(out)} 件（必看 {sum(x['_l'] == 3 for x in out)}、重要 {sum(x['_l'] == 2 for x in out)}、可看 {sum(x['_l'] == 1 for x in out)}），直接影響台股 {sum(bool(x.get('tw')) for x in out)} 件，只有標題的 {sum(bool(x.get('h')) for x in out)} 件；刪掉數字對不上的 {cutn} 句", flush=True)
    # TOP20
    print("[5/6] 美股 TOP20、族群、公司動態、日程", flush=True)
    if rows and top:
        z = {}
        try:
            z = ask(P3.format(HEAD=head[:700], ROWS="\n".join(f"第 {x['r']} 名 {x['n']} {x['p']:+.2f}%：{x['_x']}" for x in rows)), "TOP20")
        except SystemExit as err:
            print(f"   TOP20 說明失敗：{err}", flush=True)
        raw = head + " ".join(f"{x['n']} {x['p']} {x['a']} {x['r']} {x['_x']}" for x in rows)
        raw += " ".join(str(abs(x["p"])) for x in rows); R = {x["r"]: x for x in rows}; pts = []
        for q in z.get("pts") or []:                         # 只存 3 則重點和原文連結，不存排行（富途條款不准匯編）
            h, v = txt(q.get("h"), 18), fit(q.get("b"), 70, 90); r = q.get("r") if isinstance(q.get("r"), list) else [q.get("r")]
            y = next((R[int(k)]["y"] for k in r if str(k).isdigit() and int(k) in R), None)
            if not h or not v or not y or not backed(h + " " + v, raw) or ADV.search(h + v):
                continue
            g = LINK.get(y); p = M.grp(g)[0] if g else None  # 台股對應由程式查，不讓 AI 寫
            pts.append([h, v, g if p is not None else None, p])
        print(f"   美股資金重點 {min(len(pts), 3)} 則", flush=True)
        top = {**top, "pts": pts[:3]} if pts else None
    else:
        top = None
    # 族群、公司、日程
    mo = [x for x in (news.get("mo") or []) if x.get("c0") and not re.search(r"受邀|注意標準", x["t"])][:40]
    z = ask(P4.format(TODAY=f"{day}（週{W7[now.weekday()]}）", GR="、".join(M.G), EV="\n".join(f"{i}. [{x['c']}] {x['t']}；{x['k']}；" + "；".join(x["b"]) for i, x in enumerate(out, 1)),
                      MO="\n".join(f"M{i}｜{tw(x['t'])}｜" + tw(re.sub(r"\s+", " ", x.get("dx") or ""))[:420] for i, x in enumerate(mo, 1)) or "（今天沒有）"), "族群與公司")
    ref = lambda v: out[int(v) - 1] if str(v).isdigit() and 1 <= int(v) <= len(out) else None
    gr = []
    for x in z.get("gr") or []:
        if x.get("g") in M.G and x.get("d") in ("偏多", "偏空", "分歧") and ref(x.get("e")) and x["g"] not in [y["n"] for y in gr]:
            p, ss = M.grp(x["g"]); v = txt(x.get("w"), 34)
            if backed(v, ref(x["e"])["_a"]) and not ADV.search(v):
                gr.append({"n": x["g"], "d": x["d"], "w": v, "p": p, "ss": ss, "s": "、".join(a for a, _ in ss)})
    st = []
    for x in z.get("st") or []:
        i = str(x.get("id", "")); m = mo[int(i[1:]) - 1] if re.fullmatch(r"M\d+", i) and 1 <= int(i[1:]) <= len(mo) else None
        e = ref(i[1:]) if re.fullmatch(r"E\d+", i) else None
        c = m["c0"] if m else M.N.get(txt(x.get("n"), 20))
        if not (m or e) or not c or c in [y["_c"] for y in st] or (e and M.name(c) not in e["_a"]):
            continue
        a = tw(m["t"] + " " + (m.get("dx") or "")) if m else e["_a"]; t, b = fit(x.get("t"), 34), txt(x.get("b"), 110)
        if not backed(t, a) or ADV.search(t + b):
            continue
        b = b if backed(b, a) else "細節請看出處。"
        yv = (M.R.get(c) or [None] * 7)[6]
        st.append({"n": M.name(c) if c in M.R else txt(x.get("n"), 12), "c": txt(x.get("c"), 6), "t": t, "y": yv, "p": M.chg(c), "b": b, "_c": c,
                   "src": [["公開資訊觀測站 " + dt.datetime.fromtimestamp(m["ts"], TPE).strftime("%-m/%-d"), m["u"]]] if m else e["src"]})
    cal = []
    for x in z.get("cal") or []:
        e = ref(x.get("e")); t = txt(x.get("t"), 30)
        if e and t and backed(x.get("d", ""), e["_a"]) and backed(t, e["_a"]):
            cal.append([txt(x["d"], 8), "", t, txt(x.get("g"), 12)])
    one = txt(z.get("one"), 90)
    if not one or not backed(one, " ".join(x["_a"] for x in out) + " " + head):
        one = "；".join(x["t"] for x in out[:2])
    print(f"   族群 {len(gr)}、公司 {len(st)}、日程 {len(cal)}（新）", flush=True)
    rb = None
    try:                                                     # 反彈後的強勢名單：大跌後隔天收紅才有
        from reverse_check import rebound
        rb = rebound()
        print("   反彈名單：" + ("、".join(x["k"] for x in rb["g"]) if rb else "條件不符，不放"), flush=True)
    except Exception as e:
        print(f"   反彈名單失敗（不影響其他）：{type(e).__name__} {e}", flush=True)
    print("[6/6] 美股與台股指數", flush=True)
    us = {("費半" if n == "費城半導體" else n): v for n, v in A.us_moves()}
    mk = [{"n": x["n"].replace("指數", ""), "v": x["v"].split(".")[0] if "加權" in x["n"] else x["v"], "p": x["p"]} for x in A.tw_close()]
    for x in out + st:
        x.pop("_a", None); x.pop("_c", None); x.pop("_l", None)
    return {"v": 2, "d": nd if TEST else day, "src": "auto", "at": now.strftime("%H:%M"), "title": "週末整理" if now.weekday() > 4 else "盤前速覽", "one": one,
            "us": [[k, us[k]] for k in ("那斯達克", "費半", "台積電 ADR", "輝達", "美光", "超微", "博通", "標普 500") if k in us][:8], "ev": out,
            **({"top": top} if top else {}), "gd": M.d, "gr": gr[:6], **({"rb": rb} if rb else {}), "st": st[:8], "cal": merge_cal(story.soon(now.date()) + cal, OB.get("cal") or [], now.date()), "mk": mk}


def main():
    if not A.KEY:
        sys.exit("[錯誤] 沒有設定 GEMINI_API_KEY")
    try:
        b = build()
    except (Exception, SystemExit) as e:
        print(f"[提醒] 新版失敗：{type(e).__name__}: {str(e)[:200]}", flush=True)
        if TEST:
            raise
        if (load(f"brief/{dt.datetime.now(TPE):%Y-%m-%d}.json", {}) or {}).get("v") == 2:   # 08:00 第二次失敗時，留著 06:30 那份
            print("今天已經有讀內文的版本，保留不動", flush=True); return
        print("改用舊版（只看標題）", flush=True)
        return A.main()
    if not b:
        return
    if not TEST and not b.get("top"):                        # 第二次沒抓到美股 TOP20，沿用早上那份
        t = (load(f"brief/{b['d']}.json", {}) or {}).get("top")
        if t:
            b["top"] = t
    os.makedirs("brief", exist_ok=True)
    p = "brief/test.json" if TEST else f"brief/{b['d']}.json"
    json.dump(b, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    if not TEST:
        L = [x for x in load("brief/index.json", []) if x.get("d") != b["d"]]
        L = sorted([{"d": b["d"], "one": b["one"]}] + L, key=lambda x: x["d"], reverse=True)
        json.dump(L, open("brief/index.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        A.write_days()
    print(f"完成：{p}；{re.sub(r'[【】]', '', b['one'])}", flush=True)


if __name__ == "__main__":
    main()
