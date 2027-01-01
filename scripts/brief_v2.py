#!/usr/bin/env python3
"""盤前速覽（自動新版，資料格式 v2，brief2.html 顯示）。
2026-12-29 起只根據新聞標題整理，不讀新聞內文，也不抓富途「要聞」頁和「成交額 TOP20」（那些頁面的條款不允許自動抓取和改寫全文；不要再加回來）。
步驟：
  1 讀當天的盤前新聞清單（news/日期.json，只有標題和連結），請 Gemini 挑最多 18 件並標重要度；重要的全留、不重要的不湊，不分國內外（看對台股供應鏈的影響、是不是新消息、有沒有具體數字；人名不加分）
  2 請 Gemini 只依標題寫重點。同一件事有好幾家報導時，其他標題多出來的資訊寫成補充；只有一則標題的就只放標題和出處
  2b 一件事併了好幾則標題時，AI 要挑出其實是別件事的標題（程式拿掉它的出處），寫完再單獨檢查一次補充和標題是不是同一件事，不是就刪（2027-01-01）
  3 寫出來的每個數字都要在標題找得到，找不到的那一句直接刪掉
  4 族群漲跌、營收年增、股價由程式用網站自己的資料計算，不讓 AI 填
輸出：brief/YYYY-MM-DD.json（手動版不覆蓋；"tl": 1＝只依標題）。測試：BRIEF_TEST=1 → 只寫 brief/test.json，網址 brief2.html?d=test
正式執行時如果失敗，會改用舊版 brief_auto.py，不會整天沒有速覽。"""
import datetime as dt, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brief_auto as A
import offday
import story

TPE = dt.timezone(dt.timedelta(hours=8))
TEST = os.environ.get("BRIEF_TEST") == "1"
PICK, SHOW = 18, 15                      # 先挑幾件、最多留幾件（實際幾件看當天，見 choose()）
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
「同一件事」是指同一個公司或機構的同一個動作。只是同產業、同一家公司的另一件事、同一位人物的另一則新聞，都不算，寧可不合併。

評分看三件事：
1. 影響有多直接：會改變整個市場或一個大族群的看法（龍頭公司財報財測、資本支出、漲價缺貨、訂單、擴產、出口管制、央行決策、重大併購）。
2. 是不是新消息：最近寫過、今天沒有新進展的不要挑。同一件事前後說法不同（例如先說會簽、後來改口不簽），以時間最新的為準，ids 把最新的放最前面。
3. 有沒有具體內容：有數字、公司、時程的優先。

不要挑：單純的漲跌收盤行情、喊盤與股價預測、投顧名嘴看法、除權息、和台股供應鏈無關的政治或人物新聞、沒有台股關聯的陸股港股、週末讀物與長文預測、一般消費新聞。
不要因為標題有川普、馬斯克、黃仁勳就加分，要看事情本身。
涵蓋面要夠：總經與大盤最多 3 件，同一個族群最多 3 件。
排序只看對台股的影響大小，不分國內外：會牽動整體市場的國際大事（聯準會、關稅、出口管制、美國大廠財報與資本支出）該排前面就排前面，不要為了放台灣公司而往後排。
排完之後檢查一次：裡面最好有 5 件以上直接影響台灣上市櫃公司或台股族群（公司本身的營收、法說財測、訂單、擴產、漲價，或主要客戶、競爭對手的動作會直接改變台廠生意）。看內容，不看是哪家媒體報的。標了（台股）的是標題提到台灣公司的。真的不夠就用別的補，不要拿不重要的當重要。
每件加上 tw：直接影響台股寫 1，不是寫 0。
每件加上 lv（重要度，要從嚴）：3＝必看，可能改變大盤或一個大族群的走勢，平常的日子 1～3 件，沒有就不要給；2＝重要，有具體的新事實，會影響某個族群或龍頭公司的生意；1＝可看，影響小、還很遠、或只是延續舊消息。

最近幾天已經寫過的：
{OLD}

lv 是 3 的再加 q：1～3 個搜尋字（3～10 字，要能專指這件事，例如「晶片管制法」；不要只寫公司名或「AI」「財報」），之後每天會用它追後續。
標了（主線）的是還沒結束的大事：只要今天有新進展（時程、細節、各方回應、台廠影響），就算前幾天寫過也要挑一件，標題寫新進展。

只輸出 JSON：{{"ev":[{{"ids":["N12","N30"],"lv":2,"q":[],"tw":1,"c":"分類（2～6 字，例如：記憶體、AI 算力、晶圓代工、ABF 載板、總經、大盤、光通訊、PQC 資安）"}}]}}

新聞（編號｜時間｜標題）：
{NEWS}"""

P2 = """你是台股盤前研究助理。下面是 {N} 件事的新聞標題，同一件事可能有好幾家的標題。請只根據這些標題，各寫成一則重點，用繁體中文、台灣用語（輝達、美光、聯準會、晶片、記憶體）。

規則：
- 你沒有看到內文。標題沒寫的事實、原因、背景、數字、日期都不要補，寧可寫少。
- 數字照標題，不要自己計算或換算單位。
- 用自己的話寫短句。不要用問句、驚嘆號或「震撼」「暴衝」這類詞。
- t：標題，26 字內，寫清楚「誰做了什麼」，盡量帶一個最重要的數字。只看 t 就要知道發生什麼事：把媒體的比喻和賣關子的說法換成實際動作。例如「輝達再次搬出黃仁勳的供應鏈 playbook，砸下 61 億美元向三星採購 FC-BGA」，要寫「輝達砸 61 億美元向三星採購 FC-BGA」，不要寫「輝達再次搬出供應鏈錦囊妙計」。標題真的沒寫做了什麼，就照標題寫，不要猜。
- 每件事的標題前面有編號，(1) 是主要的那件事。其他標題如果不是在講 (1) 的同一件事（別的公司、同一家公司的另一件事、只是同產業），把編號列在 x，而且不要用它的內容。都是同一件事就給空陣列。
- 一個標題講兩件事時（例如「美晶片管制是挑戰　經長：GDP 有信心成長 7%」），只取和 (1) 有關的那一半。
- k：一句補充，28 字內，寫其他標題才有、t 沒寫到的資訊，要直接補充 t 這件事。沒有就給空字串，不要拿別的消息來湊。
- b：0～3 點，每點 40 字內，寫其他標題多出來的細節，和 t、k 不重複。只有一則標題、或標題內容都一樣的，給空陣列。
- 標題之間說法不一致、或寫明傳聞的，要寫出來（例如「公司否認」「媒體報導，尚未證實」）。
- 不預測股價，不給買賣建議。

只輸出 JSON：{{"ev":[{{"i":編號數字,"x":[],"t":"","k":"","b":[]}}]}}

{BODY}"""

P3 = """你是校對。下面每一行是「編號｜標題｜補充」。請檢查補充是不是在補充標題那件事。
不相干的意思：換了一件事、換了主角，讀者會覺得這兩句放在一起很奇怪。例如標題是「晶片出口管制生效」，補充是「經濟部長看好明年 GDP 成長 7%」；標題是「SpaceX 建月球星鏈」，補充是「馬斯克成為戰場關鍵人物」。
這些算相關，不要列：同一件事的細節、原因、時程、金額、各方回應，直接造成的股價反應，或競爭對手對這件事的動作。
拿不準的不要列。
只輸出 JSON：{{"bad":["不相干的編號"]}}

{BODY}"""

P5 = """下面幾則新聞重點的標題用了比喻，看不出發生什麼事。請只根據原始標題重寫，26 字內，寫「誰做了什麼」，有數字就帶一個最重要的。用繁體中文、台灣用語，不要用比喻，原始標題沒寫的不要補。
只輸出 JSON：{{"t":[{{"i":編號數字,"t":""}}]}}

{BODY}"""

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


VAGUE = re.compile(r"playbook|錦囊|妙計|劇本|殘羹|大招|絕招|祕密武器|秘密武器|王牌|底牌|葫蘆裡|意外的是|竟然|原因曝光|關鍵曝光|內幕", re.I)


def plain(out):
    """標題是比喻、看不出發生什麼事的（VAGUE），請 AI 重寫一次（2027-01-01，起因：「輝達再次搬出黃仁勳的供應鏈 playbook」）。數字對不上、還是比喻，或這一步失敗，就照原樣"""
    Q = {i: x for i, x in enumerate(out, 1) if VAGUE.search(x["t"])}
    if not Q:
        return 0
    n = 0
    try:
        r = ask(P5.format(BODY="\n\n".join(f"===== 第 {i} 則 =====\n目前標題：{x['t']}\n原始標題：\n" + "\n".join("- " + y for y in x["_t"]) for i, x in Q.items())), "重寫看不出重點的標題")
        for z in r.get("t") or []:
            x = Q.get(int(z.get("i") or 0)); t = fit(z.get("t"), 34)
            if x and t and not VAGUE.search(t) and backed(t, x["_a"]) and not ADV.search(t):
                print(f"   標題重寫：{x['t'][:24]} → {t}", flush=True)
                x["t"] = t; n += 1
    except (Exception, SystemExit) as err:
        print(f"   標題重寫失敗（不影響速覽）：{type(err).__name__} {str(err)[:80]}", flush=True)
    return n


def offtopic(out):
    """寫完再檢查一次：補充（k）和細節（b）跟標題不是同一件事的刪掉。這一步失敗就照原樣，不影響速覽"""
    Q = {}
    for i, x in enumerate(out, 1):
        for j, y in enumerate([x["k"]] + x["b"]):
            if y:
                Q[f"{i}-{j}"] = (x, j, y)
    if not Q:
        return 0
    try:
        r = ask(P3.format(BODY="\n".join(f"{k}｜{x['t']}｜{y}" for k, (x, j, y) in Q.items())), "檢查補充是否相干")
        bad = [k for k in dict.fromkeys(str(z) for z in (r.get("bad") or [])) if k in Q]
    except (Exception, SystemExit) as err:
        print(f"   相干檢查失敗（不影響速覽）：{type(err).__name__} {str(err)[:80]}", flush=True)
        return 0
    if len(bad) > max(3, len(Q) * .4):                       # 一次要刪掉四成以上，比較像是 AI 判斷錯，不採用
        print(f"   相干檢查列了 {len(bad)}／{len(Q)} 句，太多，不採用", flush=True)
        return 0
    for k in bad:
        x, j, y = Q[k]
        print(f"   不相干，刪掉：{x['t'][:20]} ← {y[:30]}", flush=True)
        if j == 0:
            x["k"] = ""
        else:
            x["b"] = [z for z in x["b"] if z != y]
    return len(bad)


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
    M = Mkt()
    # 1
    print("[1/4] 挑重點", flush=True)
    IT = {}
    for i, x in enumerate(sorted(news["items"], key=lambda x: -x["ts"])[:360], 1):
        IT[f"N{i}"] = {"t": tw(x["t"]), "u": x["u"], "ts": x["ts"], "src": x.get("src"), "c": x.get("c"), "o": x.get("o")}
    for i, x in enumerate(fx[:30], 1):
        IT[f"P{i}"] = {"t": tw(x["t"]), "u": x["u"], "ts": x["ts"], "src": x.get("src"), "_p": 1}
    TWN = tw_words(); SL = story.active(day)
    prev = sorted(f[:10] for f in os.listdir("brief") if re.fullmatch(r"\d{4}-\d\d-\d\d\.json", f) and f[:10] < (nd if TEST else day))
    OB = load(f"brief/{prev[-1]}.json", {}) if prev else {}
    OLD = [{**e, "_d": f[5:]} for f in prev[-OLDN:] for e in (load(f"brief/{f}.json", {}) or {}).get("ev", []) if e.get("t")]
    line = lambda k, x: f"{k}｜{dt.datetime.fromtimestamp(x['ts'], TPE):%m/%d %H:%M}｜{x['t'][:110]}" + (f"（{x['c']} 家報導）" if x.get("c") else "") + ("（台股）" if TWN.search(x["t"]) or TWX.search(x["t"]) else "") + ("（主線）" if story.hit(x["t"], SL) else "")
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
    # 2
    print("[2/4] 依標題寫重點，檢查數字", flush=True)
    def fill(e):
        e["tt"] = [IT[k]["t"] for k in e["ids"]]
        e["all"] = " ".join(e["tt"] + [str(IT[k].get("o") or "") for k in e["ids"]]); e["all"] += " " + units(e["all"])
        e["src"], site = [], set()
        for k in e["ids"]:                                   # 出處最多 3 個，不同網站優先
            n = src_name(IT[k])
            if n.split(" ")[0] not in site:
                site.add(n.split(" ")[0]); e["src"].append([n, IT[k]["u"]])
        e["src"] = (e["src"] + [[src_name(IT[k]), IT[k]["u"]] for k in e["ids"] if IT[k]["u"] not in [u for _, u in e["src"]]])[:3]
    for e in EV:
        fill(e)
    R2 = {}
    al = list(range(1, len(EV) + 1))
    for part in (al[:10], al[10:]):
        if part:
            blk = "\n\n".join(f"===== 第 {i} 件 =====\n" + "\n".join(f"({n}) {t}" for n, t in enumerate(EV[i - 1]["tt"], 1)) for i in part)
            try:
                for z in ask(P2.format(N=len(part), BODY=blk), f"撰寫第 {part[0]}～{part[-1]} 件").get("ev", []):
                    R2[int(z.get("i", 0))] = z
            except SystemExit as err:
                print(f"   這一批失敗：{err}", flush=True)
    out, cutn = [], 0
    for i, e in enumerate(EV, 1):
        z = R2.get(i) or {}
        xs = {int(n) for n in (z.get("x") if isinstance(z.get("x"), list) else []) if str(n).isdigit() and 2 <= int(n) <= len(e["ids"])}
        if xs:                                               # 併錯的標題：出處和數字比對都不再用它
            for n in sorted(xs):
                print(f"   不是同一件事，拿掉：{e['tt'][0][:22]} ← {e['tt'][n - 1][:30]}", flush=True)
            e["ids"] = [k for n, k in enumerate(e["ids"], 1) if n not in xs]; fill(e)
        b = [fit(y, 80, 110) for y in z.get("b") or []]
        keep = [y for y in b if y and backed(y, e["all"]) and not ADV.search(y)][:4]; cutn += len([y for y in b if y]) - len(keep)
        t = fit(z.get("t"), 34); k = fit(z.get("k"), 46)
        if not t or not backed(t, e["all"]) or ADV.search(t):
            t = fit(e["tt"][0], 40)
        if not backed(k, e["all"]) or ADV.search(k):
            k = ""; cutn += 1
        out.append({"c": e["c"], "t": t, "k": k, "b": keep, "src": e["src"],
                    **({"tw": 1} if e["tw"] and (TWN.search(e["all"]) or TWX.search(e["all"])) else {}), "_a": e["all"], "_t": e["tt"], "_l": e["lv"]})   # AI 說直接影響台股，內容也真的提到台灣公司才算
    out = choose(stale(story.dedupe(out), OLD, SL))                                        # 照重要性
    print(f"   完成 {len(out)} 件（必看 {sum(x['_l'] == 3 for x in out)}、重要 {sum(x['_l'] == 2 for x in out)}、可看 {sum(x['_l'] == 1 for x in out)}），直接影響台股 {sum(bool(x.get('tw')) for x in out)} 件；刪掉數字對不上的 {cutn} 句", flush=True)
    plain(out)
    offtopic(out)
    print("[3/4] 族群、公司動態、日程", flush=True)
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
    if not one or not backed(one, " ".join(x["_a"] for x in out)):
        one = "；".join(x["t"] for x in out[:2])
    print(f"   族群 {len(gr)}、公司 {len(st)}、日程 {len(cal)}（新）", flush=True)
    rb = None
    try:                                                     # 反彈後的強勢名單：大跌後隔天收紅才有
        from reverse_check import rebound
        rb = rebound()
        print("   反彈名單：" + ("、".join(x["k"] for x in rb["g"]) if rb else "條件不符，不放"), flush=True)
    except Exception as e:
        print(f"   反彈名單失敗（不影響其他）：{type(e).__name__} {e}", flush=True)
    print("[4/4] 美股與台股指數", flush=True)
    us = {("費半" if n == "費城半導體" else n): v for n, v in A.us_moves()}
    mk = [{"n": x["n"].replace("指數", ""), "v": x["v"].split(".")[0] if "加權" in x["n"] else x["v"], "p": x["p"]} for x in A.tw_close()]
    for x in out + st:
        x.pop("_a", None); x.pop("_c", None); x.pop("_l", None); x.pop("_t", None)
    return {"v": 2, "d": nd if TEST else day, "src": "auto", "tl": 1, "at": now.strftime("%H:%M"), "title": offday.title(nd if TEST else day, news["items"]), "one": one,
            "us": [[k, us[k]] for k in ("那斯達克", "費半", "台積電 ADR", "輝達", "美光", "超微", "博通", "標普 500") if k in us][:8], "ev": out,
            "gd": M.d, "gr": gr[:6], **({"rb": rb} if rb else {}), "st": st[:8], "cal": merge_cal(story.soon(now.date()) + cal, OB.get("cal") or [], now.date()), "mk": mk}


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
            print("今天已經有一份，保留不動", flush=True); return
        print("改用舊版格式", flush=True)
        return A.main()
    if not b:
        return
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
