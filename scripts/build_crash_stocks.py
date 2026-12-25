#!/usr/bin/env python3
"""個股在歷次重挫的表現＋長期週線，給個股總覽 chips.html 用。輸出 crash/<代號前兩碼>.json 和 crash/meta.json。
不必每天跑：網頁會自己接上 chips/ 的最新收盤。新的重挫走完、或每年一次，再手動跑：
    python scripts/build_crash_data.py && python scripts/build_crash_stocks.py
・收盤來自 data/hist/px-*.json.gz，沒有還原一般除權息；單日漲跌超過 10.5% 視為除權／減資／分割，不計。
・報酬＝起跌日收盤到大盤最低點那天收盤。贏過幾 %＝和當時所有有價格的四碼股票（含後來下市的）比。
・週線＝每週最後一個交易日，另加每段的起跌日、最低日；價格取對數後用兩個字元存。
"""
import bisect, datetime as dt, gzip, json, math, os, sys
from glob import glob
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, R + "/scripts")
import build_crash_data as B            # 事件定義只有一份

A = "".join(chr(i) for i in range(35, 127) if chr(i) != "\\")   # 91 個字元，避開引號和反斜線
K = len(A)
days, px = [], {}
for f in sorted(glob(R + "/data/hist/px-*.json.gz")):
    o = json.load(gzip.open(f))
    if o["dates"][0] < B.days[0]:
        continue
    n = len(days)
    days += o["dates"]
    for c, v in o["c"].items():
        if len(c) == 4 and c[0] != "0":
            px.setdefault(c, []).append((n, v))
N = len(days)
assert days == sorted(set(days))
ev = [(B.days[a], B.days[b]) for a, b in B.waves([B.ix[d] for d in B.days])]
ev = [e for e in ev if e[0] >= days[0] and e[1] <= days[-1]]
wk = {}
for i, d in enumerate(days):
    wk[dt.date.fromisoformat(d).isocalendar()[:2]] = i
smp = sorted(set(wk.values()) | {days.index(d) for e in ev for d in e})
adj, ret = {}, {}
for c, parts in px.items():
    s = [None] * N
    for n, v in parts:
        s[n:n + len(v)] = v
    out, f, last, jumps = [None] * N, 1.0, None, 0
    for i in range(N - 1, -1, -1):       # 由新往舊，最新價保持原樣
        if not s[i]:
            continue
        if last and abs(last / s[i] - 1) > .105:
            f *= last / s[i]; jumps += 1
        last = s[i]; out[i] = s[i] * f
    adj[c] = out
def at(o, i):
    for k in range(i, max(-1, i - 6), -1):   # 當天停牌就往前找 5 天
        if o[k]: return o[k]
E2 = []
for h, l in ev:
    i, j = days.index(h), days.index(l)
    r = {c: (at(o, j) / at(o, i) - 1) * 100 for c, o in adj.items() if at(o, i) and at(o, j)}
    v = sorted(r.values())
    E2.append({c: [round(x, 1), round(bisect.bisect_left(v, x) / len(v) * 100)] for c, x in r.items()})
    print(h, l, len(r), "檔，中位數", round(v[len(v) // 2], 1))
now = {c for f in glob(R + "/chips/??.json") for c in json.load(open(f))["s"]}
os.makedirs(R + "/crash", exist_ok=True)
sh = {}
for c in sorted(now & set(adj)):
    o = adj[c]; p = [at(o, i) if i else o[i] for i in smp]
    k0 = next((k for k, x in enumerate(p) if x), None)
    if k0 is None: continue
    q = p[k0:]; last = q[0]
    for k, x in enumerate(q):
        last = q[k] = x or last
    m = min(q); st = max(.001, math.log(max(q) / m) / (K * K - 2)); w = ""
    for x in q:
        z = round(math.log(x / m) / st); w += A[z // K] + A[z % K]
    sh.setdefault(c[:2], {})[c] = [[e.get(c) for e in E2], k0, round(m, 4), round(st, 8), w]
tot = 0
for k, v in sh.items():
    s = json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    open(f"{R}/crash/{k}.json", "w", encoding="utf-8").write(s); tot += len(s)
json.dump({"ev": ev, "d": [days[i] for i in smp]}, open(R + "/crash/meta.json", "w"), separators=(",", ":"))
print(len(sh), "檔案", tot // 1024, "KB；", sum(map(len, sh.values())), "檔股票；", len(smp), "點；", days[-1])
