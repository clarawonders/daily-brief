#!/usr/bin/env python3
"""每日更新「最近一個交易日」的成交值、成交量、收盤價，並累積收盤價歷史、算出股價創新高。

資料來源（官方開放資料，免金鑰）：
  上市：證交所  https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL（備援：證交所官網 MI_INDEX）
  上櫃：櫃買中心 https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes（備援：櫃買官網）
輸出：
  revenue-trade.js  →  var TR={d,n,w,v:{'2330':[成交值(億),成交量(張),收盤價,創高旗標,名稱,漲跌幅%,產業],...}};
  data/prices.json  →  每天收盤價歷史（最多保留 250 個交易日）
創高旗標（位元）：1=1 個月新高 2=3 個月新高 4=半年新高 8=1 年新高
  定義：今天收盤價 ≥ 前 N 個交易日的最高收盤價（20/60/120/240 日）。未還原除權息，除權息日前後可能有誤差。

用法：
  python scripts/update_trade.py             每天跑一次（排程用）
  python scripts/update_trade.py --backfill  一次性補過去約一年的收盤價（手動執行，約 30～40 分鐘）

本機測試：把 TWSE_FILE / TPEX_FILE 環境變數指到 json 檔，就不會連網。
"""
import json, os, sys, time, datetime as dt
import requests

TWSE = "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"
TPEX = "https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes"
OUT = os.environ.get("OUT_FILE", "revenue-trade.js")
PRICES = os.environ.get("PRICES_FILE", "data/prices.json")
KEEP = 250                                   # 最多保留幾個交易日（1 年新高需要約 240 日）
WIN = [("1M", 20), ("3M", 60), ("6M", 120), ("1Y", 240)]   # 旗標位元依序 1,2,4,8
HDR = {"User-Agent": "Mozilla/5.0"}

# 欄位名稱可能因官方調整而改變，這裡列出每個欄位可能的名稱，找到第一個存在的就用。
KEYS = {
    "code":   ["Code", "SecuritiesCompanyCode", "股票代號", "代號"],
    "date":   ["Date", "日期"],
    "volume": ["TradeVolume", "TradingShares", "成交股數", "成交數量"],
    "value":  ["TradeValue", "TransactionAmount", "TradingAmount", "成交金額", "成交值"],
    "name":   ["Name", "CompanyName", "名稱", "公司名稱"],
    "chg":    ["Change", "漲跌價差", "漲跌"],
    "price":  ["ClosingPrice", "Close", "收盤價"],      # 收盤價（找不到不會中斷，只是沒有股價）
}

import re
def keep(code):
    """只留一般股票（4 位數代號，另含 91 開頭的 TDR）；排除權證、ETF、債券等，檔案才不會暴增"""
    return bool(re.fullmatch(r"\d{4}|91\d{4}", code))

def load(url, local_env, tries=5):
    p = os.environ.get(local_env)
    if p:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    # 證交所／櫃買中心偶爾很慢或逾時：最多試 tries 次，每次多等一點，不要一次失敗就整個流程停掉
    err = None
    for k in range(tries):
        try:
            r = requests.get(url, timeout=(20, 120), headers=HDR)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            err = e
            print(f"[重試 {k+1}/{tries}] {url.split('/')[2]} 讀取失敗：{e}", flush=True)
            if k < tries - 1:
                time.sleep(30 * (k + 1))
    raise err

def pick(row, names):
    for n in names:
        if n in row:
            return row[n]
    return None

def num(s):
    try:
        return float(str(s).replace(",", "").strip())
    except ValueError:
        return None

def roc_to_iso(s):
    """'1151205' 或 '115/12/05' 或 '20261205' → '2026-12-05'"""
    s = str(s).replace("/", "").replace("-", "").strip()
    if len(s) == 7:   # 民國
        return f"{int(s[:3]) + 1911}-{s[3:5]}-{s[5:7]}"
    if len(s) == 8:
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    return None

def parse(rows, label):
    if not rows:
        sys.exit(f"[錯誤] {label} 沒有資料")
    first = rows[0]
    missing = [k for k in ("code", "volume", "value") if pick(first, KEYS[k]) is None]
    if missing:
        sys.exit(f"[錯誤] {label} 找不到欄位 {missing}；實際欄位：{list(first.keys())}")
    if pick(first, KEYS["price"]) is None:
        print(f"[提醒] {label} 找不到收盤價欄位，股價篩選會停用；實際欄位：{list(first.keys())}")
    out, date = {}, None
    for r in rows:
        code = str(pick(r, KEYS["code"]) or "").strip()
        v, a = num(pick(r, KEYS["volume"])), num(pick(r, KEYS["value"]))
        if not keep(code) or v is None or a is None:
            continue
        px = num(pick(r, KEYS["price"]))                  # 無成交時官方可能寫 "--"
        px = px if px and px > 0 else None
        ch = num(pick(r, KEYS["chg"]))                    # 官方漲跌價差（除權息日已用參考價，比自己算準）
        pct = round(ch / (px - ch) * 100, 2) if (px and ch is not None and px - ch > 0) else None
        out[code] = [round(a / 1e8, 2), round(v / 1000), px, str(pick(r, KEYS["name"]) or "").strip(), pct]
        date = date or roc_to_iso(pick(r, KEYS["date"]) or "")
    print(f"{label}: {len(out)} 檔，日期 {date}")
    return out, date

# ───────────── 收盤價歷史 ─────────────
def load_prices():
    if os.path.exists(PRICES):
        with open(PRICES, encoding="utf-8") as f:
            return json.load(f)
    return {"dates": [], "c": {}, "off": []}

def to_daymap(P):
    dm = {}
    for i, d in enumerate(P["dates"]):
        dm[d] = {c: arr[i] for c, arr in P["c"].items() if arr[i] is not None}
    return dm

def from_daymap(dm, off):
    dates = sorted(dm)[-KEEP:]
    codes = sorted({c for d in dates for c in dm[d]})
    c = {code: [dm[d].get(code) for d in dates] for code in codes}
    return {"dates": dates, "c": c, "off": sorted(set(off))[-400:]}

def save_prices(P):
    os.makedirs(os.path.dirname(PRICES) or ".", exist_ok=True)
    with open(PRICES, "w", encoding="utf-8") as f:
        json.dump(P, f, ensure_ascii=False, separators=(",", ":"))

def add_day(P, date, closes):
    dm = to_daymap(P)
    dm[date] = {c: p for c, p in closes.items() if p}
    return from_daymap(dm, P.get("off", []))

def flags(P):
    """回傳 ({code: 旗標}, 各視窗是否有足夠歷史 [1,1,0,0])"""
    n = len(P["dates"])
    avail = [1 if n - 1 >= int(N * 0.9) else 0 for _, N in WIN]
    res = {}
    for code, L in P["c"].items():
        today = L[-1] if L else None
        if not today:
            continue
        f = 0
        for j, (_, N) in enumerate(WIN):
            if not avail[j]:
                continue
            w = [x for x in L[-N - 1:-1] if x]
            if len(w) >= 0.7 * min(N, n - 1) and today >= max(w) > min(w):
                f |= 1 << j
        res[code] = f
    return res, avail

# ───────────── 市場廣度：每天新高／新低家數、站上均線比例 ─────────────
BREADTH = os.environ.get("BREADTH_FILE", "data/breadth.json")
BR_OUT = os.environ.get("BREADTH_JS", "revenue-breadth.js")
BR_COLS = ["日期", "有收盤價家數", "新高1M", "新高3M", "新高6M", "新高1Y", "新低1M", "新低3M", "新低6M", "新低1Y",
           "站上20日均線", "可算20日", "站上60日均線", "可算60日"]

def breadth_day(P, t):
    """第 t 個交易日（0 起算）的市場廣度，回傳一列（欄位見 BR_COLS）；歷史不夠的視窗為 None。"""
    avail = [t >= int(N * 0.9) for _, N in WIN]
    n = 0
    hi, lo = [0] * 4, [0] * 4
    ab, ms = [0, 0], [0, 0]
    for L in P["c"].values():
        today = L[t]
        if not today:
            continue
        n += 1
        for j, (_, N) in enumerate(WIN):
            if not avail[j]:
                continue
            w = [x for x in L[max(0, t - N):t] if x]
            if len(w) < 0.7 * min(N, t):
                continue
            mx, mn = max(w), min(w)
            if mx == mn:                    # 價格完全沒動（停牌等）不算
                continue
            if today >= mx:
                hi[j] += 1
            elif today <= mn:
                lo[j] += 1
        for k, M in enumerate((20, 60)):
            if t + 1 < int(M * 0.9):
                continue
            w = [x for x in L[max(0, t - M + 1):t + 1] if x]
            if len(w) < 0.7 * min(M, t + 1):
                continue
            ms[k] += 1
            if today > sum(w) / len(w):
                ab[k] += 1
    h = [hi[j] if avail[j] else None for j in range(4)]
    l = [lo[j] if avail[j] else None for j in range(4)]
    return [P["dates"][t], n] + h + l + [ab[0] if ms[0] else None, ms[0], ab[1] if ms[1] else None, ms[1]]

def update_breadth(P, force=()):
    rows = []
    if os.path.exists(BREADTH):
        try:
            rows = json.load(open(BREADTH, encoding="utf-8")).get("rows", [])
        except Exception:
            rows = []
    idx = {r[0]: i for i, r in enumerate(rows)}
    last = len(P["dates"]) - 1
    for t, d in enumerate(P["dates"]):
        if d in idx and t < last and d not in force:           # 過去的日子算過就固定，只重算最新一天（force＝指定要重算的日子）
            continue
        r = breadth_day(P, t)
        if d in idx:
            rows[idx[d]] = r
        else:
            idx[d] = len(rows)
            rows.append(r)
    rows.sort(key=lambda r: r[0])
    os.makedirs(os.path.dirname(BREADTH) or ".", exist_ok=True)
    obj = {"cols": BR_COLS, "rows": rows}
    with open(BREADTH, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    with open(BR_OUT, "w", encoding="utf-8") as f:
        f.write("var BR=" + json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + ";")
    return rows

# ───────────── 補歷史（一次性） ─────────────
def get_json(url, tries=4):
    for k in range(tries):
        try:
            r = requests.get(url, timeout=60, headers=HDR)
            if r.status_code == 200:
                return r.json()
        except Exception as e:      # 連線失敗、被擋、回傳不是 json
            err = e
        time.sleep(15 * (k + 1))
    return None

def _col(fields, names):
    for i, f in enumerate(fields):
        if any(n == str(f).strip() for n in names):
            return i
    return None

def twse_day(d):
    """d=date → {code: 收盤價}；沒開市回 {}；抓失敗回 None"""
    j = get_json(f"https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?date={d:%Y%m%d}&type=ALLBUT0999&response=json")
    if j is None:
        return None
    tables = j.get("tables") or []
    if not tables and j.get("fields9"):
        tables = [{"fields": j["fields9"], "data": j.get("data9", [])}]
    for t in tables:
        fl = t.get("fields") or []
        ic, ip = _col(fl, ["證券代號"]), _col(fl, ["收盤價"])
        if ic is not None and ip is not None:
            return {str(r[ic]).strip(): num(r[ip]) for r in t.get("data", []) if num(r[ip]) and keep(str(r[ic]).strip())}
    return {}

def tpex_day(d):
    roc = f"{d.year - 1911}/{d:%m/%d}"
    j = get_json(f"https://www.tpex.org.tw/www/zh-tw/afterTrading/otc?date={d:%Y/%m/%d}&type=EW&response=json")
    if j is not None:
        for t in j.get("tables") or []:
            fl = t.get("fields") or []
            ic, ip = _col(fl, ["代號", "股票代號"]), _col(fl, ["收盤", "收盤價"])
            if ic is not None and ip is not None:
                return {str(r[ic]).strip(): num(r[ip]) for r in t.get("data", []) if num(r[ip]) and keep(str(r[ic]).strip())}
    j = get_json(f"https://www.tpex.org.tw/web/stock/aftertrading/daily_close_quotes/stk_quote_result.php?l=zh-tw&d={roc}")
    if j is None:
        return None
    return {str(r[0]).strip(): num(r[2]) for r in j.get("aaData", []) if len(r) > 2 and num(r[2]) and keep(str(r[0]).strip())}

def backfill():
    P = load_prices()
    dm, off = to_daymap(P), set(P.get("off", []))
    today = dt.date.today()
    days = [today - dt.timedelta(days=k) for k in range(1, 420)]
    days = [d for d in days if d.weekday() < 5]
    todo = [d for d in days if d.isoformat() not in off and len(dm.get(d.isoformat(), {})) < 1000]
    todo = todo[:KEEP + 25]
    print(f"要補 {len(todo)} 個平日（已有 {len(dm)} 天資料）")
    ok = fail = 0
    for i, d in enumerate(todo, 1):
        a = twse_day(d); time.sleep(4)
        b = tpex_day(d); time.sleep(4)
        if a is None or b is None:
            fail += 1
            print(f"[失敗] {d} 抓不到（上市 {'失敗' if a is None else '成功'}、上櫃 {'失敗' if b is None else '成功'}）")
            continue
        if not a and not b:
            off.add(d.isoformat()); continue            # 休市日
        dm[d.isoformat()] = {**b, **a}
        ok += 1
        if i % 20 == 0:
            save_prices(from_daymap(dm, off)); print(f"進度 {i}/{len(todo)}，已補 {ok} 天")
    P = from_daymap(dm, off)
    save_prices(P)
    print(f"完成：補到 {ok} 天、失敗 {fail} 天；歷史共 {len(P['dates'])} 個交易日（{P['dates'][0] if P['dates'] else '-'} ～ {P['dates'][-1] if P['dates'] else '-'}）")
    if fail > 40:
        sys.exit("[錯誤] 失敗太多，可能被官方暫時擋住，過一小時再重跑（已補的不會重抓）")

# ───────────── 主流程 ─────────────
def load_industry():
    """從月營收歷史檔取各股產業別（沒有檔案就留空）"""
    p = os.environ.get("HIST_FILE", "data/history.json")
    if not os.path.exists(p):
        return {}
    try:
        h = json.load(open(p, encoding="utf-8"))
    except Exception:
        return {}
    res = {}
    for ym in sorted(h, key=lambda k: tuple(int(x) for x in k.split("/"))):   # 由舊到新，新的覆蓋
        for c, row in h[ym].items():
            if row[1]:
                res[c] = row[1]
    return res

def twse_official(d):
    """證交所官網「每日收盤行情」（MI_INDEX）：比開放資料介面早更新。回傳跟開放資料同樣欄位名稱的 dict 列表；當天還沒有就回傳 []。"""
    r = requests.get("https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX",
                     params=dict(date=f"{d:%Y%m%d}", type="ALLBUT0999", response="json"), timeout=(15, 60), headers=HDR)
    r.raise_for_status()
    j = r.json()
    if j.get("stat") != "OK":
        return []
    ds = str(j.get("date") or f"{d:%Y%m%d}")
    rows = []
    for t in j.get("tables") or []:
        fl = [re.sub(r"<[^>]*>", "", str(x)).strip() for x in (t.get("fields") or [])]
        if "證券代號" not in fl or "收盤價" not in fl:
            continue
        ic, inm, iv, ia, ip = (fl.index(x) if x in fl else None for x in ("證券代號", "證券名稱", "成交股數", "成交金額", "收盤價"))
        isg = fl.index("漲跌(+/-)") if "漲跌(+/-)" in fl else None
        idf = fl.index("漲跌價差") if "漲跌價差" in fl else None
        for row in t.get("data") or []:
            sign = ""
            if isg is not None:
                h = str(row[isg])
                sign = "+" if "+" in h else ("-" if "-" in h else "")
            diff = num(row[idf]) if idf is not None else None
            chg = ""
            if diff is not None:
                chg = str(diff if diff == 0 else (diff if sign == "+" else (-diff if sign == "-" else "")))
            rows.append({"Code": row[ic], "Name": row[inm] if inm is not None else "", "Date": ds,
                         "TradeVolume": row[iv], "TradeValue": row[ia], "ClosingPrice": row[ip], "Change": chg})
        break
    return rows

def load_twse(today):
    if os.environ.get("TWSE_FILE"):
        return load(TWSE, "TWSE_FILE")
    try:
        rows = twse_official(today)
        if len([1 for r in rows if keep(str(r["Code"]).strip())]) >= 700:
            print("上市資料來源：證交所官網 MI_INDEX")
            return rows
        print("[提醒] 官網今天還沒有完整資料，改用開放資料介面")
    except Exception as e:
        print(f"[提醒] 官網 MI_INDEX 讀取失敗（{e}），改用開放資料介面")
    return load(TWSE, "TWSE_FILE")

def tpex_official(d):
    """櫃買官網「每日收盤行情」：openapi 掛掉時的備援。回傳跟 openapi 同樣欄位名稱的 dict 列表；當天還沒有就回傳 []。"""
    r = requests.get("https://www.tpex.org.tw/www/zh-tw/afterTrading/otc",
                     params=dict(date=f"{d:%Y/%m/%d}", type="EW", response="json"),
                     timeout=(15, 60), headers={**HDR, "Referer": "https://www.tpex.org.tw/"})
    r.raise_for_status()
    j = r.json()
    ds = str(j.get("date") or f"{d:%Y%m%d}")
    rows = []
    for t in j.get("tables") or []:
        fl = [re.sub(r"<[^>]*>", "", str(x)).strip() for x in (t.get("fields") or [])]

        def ix(*names):
            for i, f in enumerate(fl):
                if any(f.startswith(n) for n in names):
                    return i
            return None

        ic, inm, ip, idf, iv, ia = ix("代號"), ix("名稱"), ix("收盤"), ix("漲跌"), ix("成交股數"), ix("成交金額")
        if None in (ic, ip, iv, ia):
            continue
        for row in t.get("data") or []:
            rows.append({"SecuritiesCompanyCode": row[ic], "CompanyName": row[inm] if inm is not None else "",
                         "Date": ds, "TradingShares": row[iv], "TransactionAmount": row[ia],
                         "Close": row[ip], "Change": row[idf] if idf is not None else ""})
        break
    return rows

def load_tpex(today):
    if os.environ.get("TPEX_FILE"):
        return load(TPEX, "TPEX_FILE")
    try:
        return load(TPEX, "TPEX_FILE", tries=2)          # openapi 只試 2 次，不行就換官網，不要空等
    except Exception as e:
        print(f"[提醒] 櫃買 openapi 讀取失敗（{e}），改用官網介面")
    rows = []
    for k in range(3):
        try:
            rows = tpex_official(today)
            break
        except Exception as e:
            print(f"[重試 {k+1}/3] 櫃買官網讀取失敗：{e}", flush=True)
            if k < 2:
                time.sleep(20 * (k + 1))
    if not rows:
        sys.exit("[錯誤] 櫃買兩個來源都沒有資料，不覆蓋舊檔")
    print("上櫃資料來源：櫃買官網")
    return rows

def main():
    today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)).date()
    a, da = parse(load_twse(today), "上市")
    b, db = parse(load_tpex(today), "上櫃")
    if len(a) < 700 or len(b) < 450:   # 過濾後：上市約 1000、上櫃約 800
        sys.exit(f"[錯誤] 檔數太少（上市 {len(a)}、上櫃 {len(b)}），不覆蓋舊檔")
    if da and db and da != db:
        # 兩個市場的資料日期不同（通常是證交所還沒公布）：不混用、也不寫檔，等兩邊都到齊的下一次再更新
        print(f"[提醒] 上市日期 {da} 與上櫃日期 {db} 不同，今天先不更新（避免把不同天的收盤價混在一起）。請晚點再跑。")
        return
    d = min(x for x in (da, db) if x)
    v = {**b, **a}
    P = load_prices()
    if any(x[2] for x in v.values()):
        P = add_day(P, d, {c: x[2] for c, x in v.items()})
        save_prices(P)
        fl, avail = flags(P)
        br = update_breadth(P)
        print(f"市場廣度：共 {len(br)} 天；最新 {br[-1][0]} 有收盤價 {br[-1][1]} 檔，新高 {br[-1][2:6]}、新低 {br[-1][6:10]}（1M/3M/6M/1Y）；站上20日均線 {br[-1][10]}/{br[-1][11]}")
    else:
        fl, avail = {}, [0, 0, 0, 0]
    ind = load_industry()
    out = {}
    for c, x in v.items():
        pct = x[4]
        if pct is None and x[2]:                      # 官方沒給漲跌價差時，用前一個交易日收盤價算
            prev = (P["c"].get(c) or [None, None])[-2:-1]
            if prev and prev[0]:
                pct = round((x[2] / prev[0] - 1) * 100, 2)
        out[c] = [x[0], x[1], x[2], fl.get(c, 0), x[3], pct, ind.get(c, "")]   # 億、張、收盤價、創高旗標、名稱、漲跌幅%、產業
    v = out
    print(f"收盤價歷史：{len(P['dates'])} 個交易日；視窗可用 {avail}；創高家數 " + "、".join(f"{n} {sum(1 for f in fl.values() if f >> j & 1)}" for j, (n, _) in enumerate(WIN)))
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("var TR=" + json.dumps({"d": d, "n": len(P["dates"]), "w": avail, "v": v}, ensure_ascii=False, separators=(",", ":")) + ";")
    print(f"已寫入 {OUT}：{len(v)} 檔，交易日 {d}")

def fix_otc(date_s):
    """修復：把某一天「上櫃」的收盤價換成那天真正的價格（用在曾經混到別天價格的日子），並重算那天的市場廣度。
    用法：python scripts/update_trade.py --fix-otc 2026-12-04"""
    d = dt.date.fromisoformat(date_s)
    P = load_prices()
    if date_s not in P["dates"]:
        sys.exit(f"[錯誤] 收盤價歷史裡沒有 {date_s}")
    t = P["dates"].index(date_s)
    new = tpex_day(d)
    if not new or len(new) < 450:
        sys.exit(f"[錯誤] 抓不到櫃買 {date_s} 的收盤價（檔數 {len(new or {})}），不修改")
    n = 0
    for c, p in new.items():
        arr = P["c"].get(c)
        if arr is not None and t < len(arr) and arr[t] != p:
            arr[t] = p
            n += 1
    save_prices(P)
    br = update_breadth(P, {date_s})
    print(f"已修正 {date_s} 的櫃買收盤價：{n} 檔有變動（櫃買共 {len(new)} 檔）；已重算 {date_s} 的市場廣度")

if __name__ == "__main__":
    if "--fix-otc" in sys.argv:
        fix_otc(sys.argv[sys.argv.index("--fix-otc") + 1])
    elif "--backfill" in sys.argv:
        backfill()
    else:
        main()
