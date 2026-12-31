#!/usr/bin/env python3
"""公司公告：證交所、櫃買中心開放資料的每日重大訊息（公開資訊觀測站同一份），給盤前新聞清單用。
只收：近 5 個交易日成交值前 100 名、市值前 100 大、概念股名單，以及重點追蹤的公司。
龍頭、成交值大、營收爆發的公司（named.py 的 watch()），不在上面名單也收法說會公告（其他公告不收）。
只留對股票有意義的公告（法說會、獲利、投資擴產、籌資、併購、庫藏股、澄清、重大事件），捐贈、防詐騙、股東會程序等略過。"""
import datetime as dt, json, os, re, time
import requests

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPE = dt.timezone(dt.timedelta(hours=8))
URL = [("上市", "https://openapi.twse.com.tw/v1/opendata/t187ap04_L"),
       ("上櫃", "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap04_O")]
LINK = "https://mopsov.twse.com.tw/mops/web/t05st01"
DAYS = 4                      # 只收幾天內的公告（週一看得到週五的）
DROP = r"捐贈|詐騙|競業|資金貸與|背書保證|更名|變更名稱|面額|股東常會|股東臨時會|董事當選|選任情形|董事成員|董事會成員|委員會|永續|內部稽核|簽證會計師|除息基準日|配息基準日|員工認股|限制員工|註銷|會計主管|代理發言人|建築物改良|裝修|辦公室|理財產品|利害關係人|房屋租賃|租賃合約|代[子孫].{2,30}(總經理|董事長|財務長)"
KIND = [
    ("籌資", r"現金增資|現增|轉換公司債|公司債|私募|存託憑證|聯貸|聯合授信"),
    ("併購", r"收購|合併案|併購|股份轉換|公開收購|分割"),
    ("庫藏股・減資", r"買回|庫藏股|減資"),
    ("法說會", r"法人說明會|法說會|投資論壇|業績發表會|業績說明會|投資人說明會|投資人會議|受邀參加"),
    ("獲利", r"自結|損益|財務報告|財務報表|財報|營業收入|營收|注意交易資訊|盈餘|股利|財務業務"),
    ("投資・擴產", r"資本支出|設立|廠|土地|不動產|機器設備|設備|發包|入資|投資案|投標|得標|合資|合作|訂單|契約|合約|租入|購置|增資子公司|新臺?台?幣.*投資"),
    ("重大事件", r"火災|停工|地震|資安|駭|訴訟|起訴|裁罰|違約|重整|下市|停止買賣|災害|檢調|搜索|董事長|總經理|執行長|財務長|營運長"),
    ("澄清", r"澄清|媒體報導|報載|媒體報導之說明"),
]
ORDER = {"獲利": 0, "投資・擴產": 1, "法說會": 2, "併購": 3, "重大事件": 4, "籌資": 5, "庫藏股・減資": 6, "澄清": 7}


def jload(p):
    try:
        return json.load(open(f"{R}/{p}", encoding="utf-8"))
    except Exception:
        return None


def jsobj(p):
    try:
        t = open(f"{R}/{p}", encoding="utf-8").read()
        return json.JSONDecoder().raw_decode(t[t.index("=") + 1:].lstrip())[0]
    except Exception:
        return {}


def watch():
    """要看哪些公司"""
    W = set()
    for x in ((jload("data/top100-history.json") or {}).get("days") or [])[-5:]:
        W |= set(x["top"])
    for x in (jload("data/concepts.json") or {}).get("concepts", []):
        W |= set(x.get("codes") or [])
    V = jsobj("revenue-trade.js").get("v", {})
    Q = (jload("data/funding-bs.json") or {}).get("q") or {}
    if V and Q:
        cap = Q[max(Q)]
        mc = {c: v[2] * cap[c][1] for c, v in V.items() if re.fullmatch(r"[1-9]\d{3}", c) and v[2] and cap.get(c) and cap[c][1]}
        W |= set(sorted(mc, key=lambda c: -mc[c])[:100])
    return W


def get(url):
    for k in range(3):
        try:
            r = requests.get(url, timeout=(15, 60), headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
            r.raise_for_status()
            j = r.json()
            return j if isinstance(j, list) else []
        except Exception as e:
            print(f"   第 {k+1} 次失敗：{str(e)[:100]}", flush=True)
            time.sleep(5 * (k + 1))
    return None


def pick(k, *names):
    for n in names:
        for a, v in k.items():
            if n.lower() in a.lower():
                return str(v or "").strip()
    return ""


def when(d, t):
    """115/12/18、1151218＋時間 93005 → 時間戳"""
    d = re.sub(r"\D", "", d); t = re.sub(r"\D", "", t).zfill(6)
    try:
        y = int(d[:-4])
        return dt.datetime(y + 1911 if y < 1911 else y, int(d[-4:-2]), int(d[-2:]), int(t[:2]), int(t[2:4]), tzinfo=TPE).timestamp()
    except Exception:
        return None


def kind(t):
    if re.search(DROP, t) or "使用權資產" in t and "土地" not in t:
        return None
    return next((k for k, w in KIND if re.search(w, t)), None)


def run(focus=(), now=None):
    """回傳公告清單（格式和新聞一樣：t 標題、ts 時間、y 類型、dx 公告內容）；兩個來源都失敗回傳 None"""
    try:
        import named
        X = set(named.watch())
    except Exception as e:
        print(f"   法說會名單讀不到（不影響其他）：{str(e)[:80]}", flush=True); X = set()
    now = now or time.time(); W = watch(); out = {}; bad = 0; raw = 0
    for n, (mk, url) in enumerate(URL, 1):
        rows = get(url)
        bad += rows is None
        hit = 0
        for x in rows or []:
            k = {re.sub(r"\s", "", str(a)): b for a, b in x.items()}
            c, nm = pick(k, "公司代號", "SecuritiesCompanyCode"), pick(k, "公司名稱", "公司簡稱", "CompanyName", "CompanyAbbreviation")
            t = re.sub(r"\s*[\r\n]+\s*", "", pick(k, "主旨", "subject"))
            raw += 1
            if not c or not t:
                continue
            only = not (c in W or any(w == c or w.lower() in nm.lower() for w in focus))   # 只因為速覽寫過才收：只收法說會
            if only and c not in X:
                continue
            ts = when(pick(k, "發言日期"), pick(k, "發言時間"))
            y = kind(t)
            if not y or not ts or ts < now - DAYS * 86400 or only and y != "法說會":
                continue
            hit += 1
            dx = re.sub(r"[ \t\u3000]+", " ", pick(k, "說明").replace("\r", "")).strip()
            s = re.sub(r"^(公告|更正|補充)?本公司", lambda m: (m.group(1) or "") if m.group(1) != "公告" else "", t)
            if "注意交易資訊" in t:
                s = "股價達注意標準，公布近期獲利"
            it = {"t": f"{nm}：{s[:90]}", "c0": c, "ts": int(ts), "y": y, "u": LINK, "src": f"公司公告（{mk}）", "dx": dx[:900]}
            if y == "法說會":                             # 法說會日期直接寫在標題
                m = re.search(r"日期[^\d]{0,8}(\d{3})[/年](\d{1,2})[/月](\d{1,2})", dx)
                if m:
                    it["dd"] = f"{int(m.group(2))}/{int(m.group(3))}"
            key = (c, y)                                   # 同一家同一類只列一則
            if key in out:
                out[key].setdefault("m", []).append({"t": it["t"], "dx": it["dx"][:400]})
            else:
                out[key] = it
        print(f"[公告 {n}/{len(URL)}] {mk}：{len(rows or [])} 則，跟追蹤公司有關 {hit} 則", flush=True)
    if bad == len(URL):
        return None
    L = sorted(out.values(), key=lambda x: (ORDER[x["y"]], -x["ts"]))
    print(f"公司公告：{raw} 則 → 留 {len(L)} 則", flush=True)
    return L


if __name__ == "__main__":
    for x in run() or []:
        print(x["y"], x["t"], x.get("dd", ""))
