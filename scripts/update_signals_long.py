#!/usr/bin/env python3
"""每天把最新幾天接到 data/signals-long.json（大盤轉折檢核卡用）。
算法跟 backfill_long.py 的「每日彙總」相同；資料來自 data/prices.json（近 250 日）、
data/index.json、data/margin-history.json、sector-index.js。重算最近 5 天（融資晚到也會補上）。"""
import json, os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP = f"{R}/data/signals-long.json"
if not os.path.exists(SP):
    raise SystemExit("沒有 data/signals-long.json，請先跑「補長期市場訊號資料」")
S = json.load(open(SP, encoding="utf8"))
P = json.load(open(f"{R}/data/prices.json"))
I = json.load(open(f"{R}/data/index.json"))
MH = json.load(open(f"{R}/data/margin-history.json")) if os.path.exists(f"{R}/data/margin-history.json") else {}
s = open(f"{R}/sector-index.js", encoding="utf8").read()
SI = json.loads(s[s.index("{"):s.rindex("}") + 1])

D = P["dates"]; NT = len(D); C = P["c"]
TW = [I["t"].get(d) for d in D]
GX = {"B": [], "T": []}
for k, g in SI["g"].items():
    if g["t"] in ("大類", "主題") and len(g["x"]) == len(SI["dates"]) and sum(z[0] in C for z in g["m"]) >= 3:
        GX["B" if g["t"] == "大類" else "T"].append(g["x"])
SIx = {d: i for i, d in enumerate(SI["dates"])}


def win(a, t, n):
    return [x for x in a[max(0, t - n + 1):t + 1] if x]


def margin(d):
    m = MH.get(d)
    if not m or not m.get("loan") or (m.get("cov") or 100) < 90:
        return None, None
    return round(m["mv"] / (m["loan"] * 1000) * 100, 1), round(m["loan"] / 1e5, 0)


def row(t):
    n = adv = dec = nh1 = nl1 = nh3 = nl3 = u20 = c20 = u60 = c60 = 0
    for a in C.values():
        v = a[t] if t < len(a) else None
        if not v:
            continue
        n += 1
        p = a[t - 1] if t else None
        if p:
            adv += v > p; dec += v < p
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
    d = D[t]
    mr, ml = margin(d)
    out = [d, n, adv, dec, nh1, nl1, nh3, nl3, round(u20 / c20 * 100, 1) if c20 else None,
           round(u60 / c60 * 100, 1) if c60 else None, I["t"].get(d), I["o"].get(d), None, mr, ml]
    j = SIx.get(d)
    for ty in ("B", "T"):
        G = GX[ty]
        if j is None or j < 120 or not TW[t] or t < 20 or not TW[t - 20]:
            out += [len(G), None, None, None]; continue
        tws = [I["t"].get(SI["dates"][k]) for k in range(j - 119, j + 1)]
        rsl = lag = far = 0
        twr = TW[t] / TW[t - 20] - 1
        for x in G:
            rs = [x[j - 119 + k] / tws[k] for k in range(120) if tws[k]]
            if rs and rs[-1] <= min(rs) * 1.02:
                rsl += 1
            if x[j] / x[j - 20] - 1 < twr:
                lag += 1
            if x[j] <= max(x[j - 119:j + 1]) * .9:
                far += 1
        out += [len(G), rsl, lag, far]
    return out


rows = {r[0]: r for r in S["rows"]}
keepvol = {r[0]: r[S["cols"].index("vol")] for r in S["rows"]}
for t in range(max(0, NT - 5), NT):
    r = row(t)
    if r[1] < 800:
        continue
    r[12] = keepvol.get(r[0])
    rows[r[0]] = r
S["rows"] = [rows[d] for d in sorted(rows)]
S["end"] = S["rows"][-1][0]
json.dump(S, open(SP, "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
print("signals-long 更新到", S["end"], "共", len(S["rows"]), "天")
