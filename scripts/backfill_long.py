#!/usr/bin/env python3
"""長期市場訊號資料（給「止跌／過熱訊號」回測與檢核卡用）。只要手動跑一次，之後可重跑補缺。

做法：
  1. 用證交所每月加權指數取得交易日曆，再逐日抓上市（證交所）、上櫃（櫃買中心）全部股票收盤價。
     個股收盤價只存在 GitHub Actions 的快取（.cache/long），不放進倉庫，倉庫不會變大。
     data/prices.json 已有的日子直接沿用，不重抓。中途被中斷，重跑會從快取接續。
  2. 每天算一行彙總（新高／新低家數、站上月線比例、上漲下跌家數、加權、櫃買、成交金額、融資（上市）、
     類股／概念股脫鉤統計），存成 data/signals-long.json（約 150KB）。
  3. 順便算每個族群的長期指數，存成 sector-long.js（給族群指數頁的自訂區間拖曳軸）。

類股／概念股成員用目前 sector-index.js 的名單往回推（下市的股票不在名單內，結果會稍微偏樂觀）。
用法：python scripts/backfill_long.py            （預設從 2021-01 起）
      LONG_START=2020-01 python scripts/backfill_long.py
"""
import json, os, sys, time, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests
from update_trade import twse_day, tpex_day
from update_index import twse_month, tpex_month, iso, num

START = os.environ.get("LONG_START", "2021-01")
CACHE = ".cache/long"
OUT = "data/signals-long.json"
SLEEP = float(os.environ.get("LONG_SLEEP", "3"))
H = {"User-Agent": "Mozilla/5.0"}
os.makedirs(CACHE, exist_ok=True)


def months(start):
    y, m = map(int, start.split("-")[:2])
    t = dt.date.today()
    while (y, m) <= (t.year, t.month):
        yield y, m
        m += 1
        if m == 13:
            y, m = y + 1, 1


def bar(n, tot, t0, note=""):
    """在 Actions 紀錄裡印一行進度條：████░░░░ 42%  500/1200  剩約 1 小時 10 分"""
    p = n / tot if tot else 1
    el = time.time() - t0
    left = el / n * (tot - n) if n else 0
    h, m = divmod(int(left / 60), 60)
    eta = (f"{h} 小時 {m} 分" if h else f"{m} 分") if n < tot else "完成"
    print(f"[{'█' * int(p * 20)}{'░' * (20 - int(p * 20))}] {p * 100:5.1f}%  {n}/{tot}  剩約 {eta}  {note}", flush=True)

def retry(fn, *a, tries=4):
    for k in range(tries):
        try:
            return fn(*a)
        except Exception as e:
            print(f"  [重試 {k + 1}] {fn.__name__}{a}：{e}")
            time.sleep(10 * (k + 1))
    return {}


def twse_vol(y, m):
    """上市每日成交金額（億元）"""
    r = requests.get(f"https://www.twse.com.tw/rwd/zh/afterTrading/FMTQIK?date={y:04d}{m:02d}01&response=json", timeout=40, headers=H)
    r.raise_for_status()
    j = r.json()
    f = j.get("fields") or []
    ci = next((i for i, x in enumerate(f) if "成交金額" in x), 2)
    out = {}
    for row in j.get("data") or []:
        d, v = iso(row[0]), num(row[ci])
        if d and v:
            out[d] = round(v / 1e8, 1)
    return out


# ── 1. 指數、成交金額、交易日曆（每月一次請求，結果也放快取）──
MP = f"{CACHE}/monthly.json"
MON = json.load(open(MP)) if os.path.exists(MP) else {}
today = dt.date.today()
for y, m in months(START):
    k = f"{y:04d}-{m:02d}"
    cur = (y, m) == (today.year, today.month) or (y, m) == ((today.replace(day=1) - dt.timedelta(days=1)).year, (today.replace(day=1) - dt.timedelta(days=1)).month)
    if k in MON and MON[k].get("t") and not cur:
        continue
    MON[k] = {"t": retry(twse_month, y, m), "o": retry(tpex_month, y, m), "v": retry(twse_vol, y, m)}
    print(f"指數 {k}：加權 {len(MON[k]['t'])} 天、櫃買 {len(MON[k]['o'])} 天、成交金額 {len(MON[k]['v'])} 天")
    json.dump(MON, open(MP, "w"))
    time.sleep(SLEEP)
TW, OT, VOL = {}, {}, {}
for v in MON.values():
    TW.update(v["t"]); OT.update(v["o"]); VOL.update(v["v"])
DAYS = sorted(TW)
print(f"交易日 {len(DAYS)} 天：{DAYS[0]} ～ {DAYS[-1]}")

# ── 2. 個股收盤價（每月一個快取檔）──
P = json.load(open("data/prices.json")) if os.path.exists("data/prices.json") else {"dates": [], "c": {}}
PI = {d: i for i, d in enumerate(P["dates"])}


def cfile(d):
    return f"{CACHE}/px-{d[:7]}.json"


CC = {}


def cget(d):
    f = cfile(d)
    if f not in CC:
        CC[f] = json.load(open(f)) if os.path.exists(f) else {}
    return CC[f]


todo = []
for d in DAYS:
    if d in PI:
        i = PI[d]
        day = {c: a[i] for c, a in P["c"].items() if i < len(a) and a[i]}
        if len(day) > 1000:
            cget(d)[d] = day
            continue
    if len(cget(d).get(d, {})) > 800:
        continue
    todo.append(d)
print(f"要抓 {len(todo)} 天個股收盤價（約 {len(todo) * (SLEEP * 2 + 1) / 60:.0f} 分鐘）")
fail = 0
T0 = time.time()
for n, d in enumerate(todo, 1):
    dd = dt.date.fromisoformat(d)
    a = twse_day(dd); time.sleep(SLEEP)
    b = tpex_day(dd); time.sleep(SLEEP)
    if not a:
        fail += 1
        print(f"[失敗] {d} 上市抓不到")
        continue
    cget(d)[d] = {**(b or {}), **a}
    if n % 20 == 0 or n == len(todo):
        for f, v in CC.items():
            json.dump(v, open(f, "w"), separators=(",", ":"))
    if n % 10 == 0 or n == len(todo):
        bar(n, len(todo), T0, f"{d}・失敗 {fail}")
for f, v in CC.items():
    json.dump(v, open(f, "w"), separators=(",", ":"))

# ── 3. 組成價格矩陣 ──
PX = {}
for d in DAYS:
    PX[d] = cget(d).get(d, {})
D = [d for d in DAYS if len(PX[d]) > 800]
NT = len(D)
codes = sorted(set().union(*[set(PX[d]) for d in D]))
C = {c: [PX[d].get(c) for d in D] for c in codes}
print(f"可用交易日 {NT} 天、股票 {len(codes)} 檔")

# ── 4. 融資（上市；data/margin-history.json 2023-10 起，更早的日子向證交所補抓，存在快取）──
MH = json.load(open("data/margin-history.json")) if os.path.exists("data/margin-history.json") else {}
MP2 = f"{CACHE}/margin.json"
MB = json.load(open(MP2)) if os.path.exists(MP2) else {}
try:
    import margin as MG
    first = min(MH) if MH else D[-1]
    need = [d for d in D if d < first and d not in MB]
    print(f"要補 {len(need)} 天融資（約 {len(need) * (SLEEP + 1) / 60:.0f} 分鐘）")
    for n, d in enumerate(need, 1):
        try:
            day = MG.twse_day(dt.date.fromisoformat(d))
            if day:
                h = MG.calc(day, PX[d])
                MB[d] = {"loan": h["loan"], "mv": h["mv"], "cov": h["cov"]}
        except (Exception, SystemExit) as e:
            print(f"  [融資失敗] {d}：{e}")
        time.sleep(SLEEP)
        if n % 50 == 0:
            json.dump(MB, open(MP2, "w")); print(f"融資進度 {n}/{len(need)}")
    json.dump(MB, open(MP2, "w"))
except Exception as e:
    print("[提醒] 融資補抓略過：", e)


def margin(d):
    m = MH.get(d) or MB.get(d)
    if not m or not m.get("loan") or (m.get("cov") or 100) < 90:
        return None, None
    return round(m["mv"] / (m["loan"] * 1000) * 100, 1), round(m["loan"] / 1e5, 0)


# ── 5. 類股／概念股指數（等權、單日報酬限 ±11%，跟族群指數頁同算法）──
s = open("sector-index.js", encoding="utf8").read()
SI = json.loads(s[s.index("{"):s.rindex("}") + 1])
GRP = {"B": {}, "T": {}}
for k, g in SI["g"].items():
    if g["t"] in ("大類", "主題"):
        GRP["B" if g["t"] == "大類" else "T"][k] = [z[0] for z in g["m"] if z[0] in C]


def gseries(cs):
    out, v = [], 100.0
    for t in range(NT):
        if t:
            rs = []
            for c in cs:
                a, b = C[c][t], C[c][t - 1]
                if a and b:
                    rs.append(max(-.11, min(.11, a / b - 1)))
            if rs:
                v *= 1 + sum(rs) / len(rs)
        out.append(v)
    return out


GS = {ty: {k: gseries(cs) for k, cs in d.items() if len(cs) >= 3} for ty, d in GRP.items()}
TWS = [TW.get(d) for d in D]

# ── 5b. 族群指數長期歷史 sector-long.js（給族群指數頁的自訂區間拖曳軸；算法同 update_sector_index.py）──
def sseries(cs):
    out, lv = [100.0], 100.0
    for t in range(1, NT):
        rs = [max(-.11, min(.11, C[c][t] / C[c][t - 1] - 1)) for c in cs if C[c][t] and C[c][t - 1]]
        lv *= 1 + (sum(rs) / len(rs) if rs else 0)
        out.append(round(lv, 1))
    return out


_tw, _last = [], None
for d in D:
    _last = TW.get(d) or _last
    _tw.append(_last)
_b = next(v for v in _tw if v)
SL = {"dates": D, "tw": [round((v or _b) / _b * 100, 1) for v in _tw],
      "g": {k: sseries([z[0] for z in g["m"] if z[0] in C]) for k, g in SI["g"].items() if g.get("t") in ("大類", "產業", "主題")}}
open("sector-long.js", "w", encoding="utf8").write("window.SIL=" + json.dumps(SL, ensure_ascii=False, separators=(",", ":")) + ";\n")
print(f"族群長期指數：sector-long.js {len(SL['g'])} 個族群、{NT} 天，{os.path.getsize('sector-long.js') / 1024:.0f} KB", flush=True)


# ── 6. 每日彙總 ──
def win(a, t, n):
    return [x for x in a[max(0, t - n + 1):t + 1] if x]


cols = ["d", "n", "adv", "dec", "nh1", "nl1", "nh3", "nl3", "a20", "a60", "tw", "otc", "vol", "mr", "ml",
        "Bn", "Brsl", "Blag", "Bfar", "Tn", "Trsl", "Tlag", "Tfar"]
rows = []
for t in range(NT):
    n = adv = dec = nh1 = nl1 = nh3 = nl3 = u20 = c20 = u60 = c60 = 0
    for a in C.values():
        v = a[t]
        if not v:
            continue
        n += 1
        p = a[t - 1] if t else None
        if p:
            adv += v > p
            dec += v < p
        w = win(a, t, 250)
        if len(w) >= 200:
            nh1 += v >= max(w); nl1 += v <= min(w)
        w = win(a, t, 60)
        if len(w) >= 45:
            nh3 += v >= max(w); nl3 += v <= min(w)
            if len(w) >= 55:
                c60 += 1; u60 += v >= sum(w) / len(w)
        w = win(a, t, 20)
        if len(w) >= 18:
            c20 += 1; u20 += v >= sum(w) / len(w)
    ok1 = t >= 200
    mr, ml = margin(D[t])
    row = [D[t], n, adv, dec, nh1 if ok1 else None, nl1 if ok1 else None, nh3 if t >= 45 else None, nl3 if t >= 45 else None,
           round(u20 / c20 * 100, 1) if c20 else None, round(u60 / c60 * 100, 1) if c60 else None,
           TW.get(D[t]), OT.get(D[t]), VOL.get(D[t]), mr, ml]
    for ty in ("B", "T"):
        G = GS[ty]
        if t < 120 or not TWS[t] or not TWS[t - 20]:
            row += [len(G), None, None, None]
            continue
        rsl = lag = far = 0
        twr = TWS[t] / TWS[t - 20] - 1
        for x in G.values():
            rs = [x[j] / TWS[j] for j in range(t - 119, t + 1) if TWS[j]]
            if rs and rs[-1] <= min(rs) * 1.02:
                rsl += 1
            if x[t] / x[t - 20] - 1 < twr:
                lag += 1
            if x[t] <= max(x[t - 119:t + 1]) * .9:
                far += 1
        row += [len(G), rsl, lag, far]
    rows.append(row)

json.dump({"cols": cols, "rows": rows, "start": D[0], "end": D[-1],
           "note": "類股／概念股成員用目前名單往回推；成交金額、融資（mr 維持率估算、ml 融資金額億元）只含上市"},
          open(OUT, "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
print(f"完成：{OUT} 共 {len(rows)} 天（{D[0]} ～ {D[-1]}），{os.path.getsize(OUT) / 1024:.0f} KB；抓取失敗 {fail} 天")
if fail > 60:
    sys.exit("[提醒] 失敗天數偏多，可能被官方暫時擋住；一小時後再按一次 Run workflow，已抓的不會重抓")
