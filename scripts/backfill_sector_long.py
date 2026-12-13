#!/usr/bin/env python3
"""長期族群指數（給族群指數頁的「自訂區間」拖曳軸看 1 年以前）。手動跑一次即可，之後每天由
update_sector_index.py 自動接上新資料。

做法：
  1. 用證交所每月加權指數取得交易日曆，再逐日抓上市、上櫃全部收盤價。
     收盤價只放在 GitHub Actions 快取（.cache/long，跟「補長期市場訊號資料」共用），不進倉庫。
     data/prices.json 已有的日子直接沿用；中途中斷，重跑會從快取接續。
  2. 每個族群用跟 update_sector_index.py 相同的算法（成員當日報酬平均、單檔限 ±11%，連乘），
     輸出 sector-long.js（只有每個族群每天一個數字，不存個股價）。

成員用目前 sector-index.js 的名單往回推：下市的股票不在名單內（結果稍微偏樂觀），
還沒上市的股票等上市後才加入計算。
用法：python scripts/backfill_sector_long.py           （預設從 2023-01 起）
      LONG_START=2022-01 python scripts/backfill_sector_long.py
"""
import json, os, sys, time, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from update_trade import twse_day, tpex_day
from update_index import twse_month, tpex_month

START = os.environ.get("LONG_START", "2023-01")
CACHE = ".cache/long"
OUT = "sector-long.js"
SLEEP = float(os.environ.get("LONG_SLEEP", "3"))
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


# ── 1. 交易日曆＋加權指數（每月一次請求，跟長期訊號共用快取）──
MP = f"{CACHE}/monthly.json"
MON = json.load(open(MP)) if os.path.exists(MP) else {}
today = dt.date.today()
prev = today.replace(day=1) - dt.timedelta(days=1)
for y, m in months(START):
    k = f"{y:04d}-{m:02d}"
    cur = (y, m) in ((today.year, today.month), (prev.year, prev.month))
    if k in MON and MON[k].get("t") and not cur:
        continue
    old = MON.get(k, {})
    MON[k] = {"t": retry(twse_month, y, m), "o": old.get("o") or retry(tpex_month, y, m), "v": old.get("v", {})}
    print(f"指數 {k}：加權 {len(MON[k]['t'])} 天")
    json.dump(MON, open(MP, "w"))
    time.sleep(SLEEP)
TW = {}
for v in MON.values():
    TW.update(v.get("t") or {})
DAYS = sorted(d for d in TW if d >= START)
print(f"交易日 {len(DAYS)} 天：{DAYS[0]} ～ {DAYS[-1]}")

# ── 2. 個股收盤價（每月一個快取檔）──
P = json.load(open("data/prices.json")) if os.path.exists("data/prices.json") else {"dates": [], "c": {}}
PI = {d: i for i, d in enumerate(P["dates"])}
CC = {}


def cget(d):
    f = f"{CACHE}/px-{d[:7]}.json"
    if f not in CC:
        CC[f] = json.load(open(f)) if os.path.exists(f) else {}
    return CC[f]


def flush():
    for f, v in CC.items():
        json.dump(v, open(f, "w"), separators=(",", ":"))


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
print(f"要抓 {len(todo)} 天收盤價（約 {len(todo) * (SLEEP * 2 + 1) / 60:.0f} 分鐘）")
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
        flush()
    if n % 10 == 0 or n == len(todo):
        bar(n, len(todo), T0, f"{d}・失敗 {fail}")
flush()

# ── 3. 族群指數 ──
D = [d for d in DAYS if len(cget(d).get(d, {})) > 800]
NT = len(D)
PX = [cget(d)[d] for d in D]
s = open("sector-index.js", encoding="utf8").read()
SI = json.loads(s[s.index("{"):s.rindex("}") + 1])


def series(codes):
    out, lv = [100.0], 100.0
    for t in range(1, NT):
        rs = []
        for c in codes:
            a, b = PX[t - 1].get(c), PX[t].get(c)
            if a and b and a > 0:
                rs.append(max(-0.11, min(0.11, b / a - 1)))
        lv *= 1 + (sum(rs) / len(rs) if rs else 0)
        out.append(round(lv, 2))
    return out


g = {k: series([z[0] for z in v["m"]]) for k, v in SI["g"].items() if v.get("t") in ("大類", "產業", "主題")}
tw, last = [], None
for d in D:
    last = TW.get(d) or last
    tw.append(last)
base = next(v for v in tw if v)
tw = [round((v or base) / base * 100, 2) for v in tw]
open(OUT, "w", encoding="utf8").write("window.SIL=" + json.dumps({"dates": D, "tw": tw, "g": g}, ensure_ascii=False, separators=(",", ":")) + ";\n")
print(f"完成：{OUT} 共 {NT} 天（{D[0]} ～ {D[-1]}）、{len(g)} 個族群，{os.path.getsize(OUT) / 1024:.0f} KB；抓取失敗 {fail} 天")
if fail > 60:
    sys.exit("失敗天數太多，請晚點重跑（會接續）")
