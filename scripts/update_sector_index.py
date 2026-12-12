#!/usr/bin/env python3
"""族群指數：把每個族群的成員股做成等權重指數（起點 100），輸出 sector-index.js。
資料來源：data/prices.json（收盤價）、data/index.json（加權、櫃買）、revenue-data.js（證交所產業別）、groups.json（自訂主題族群）。
算法：每天取成員「當日報酬」的平均（單檔報酬限制在 ±11% 以內，避免除息缺口與極端值扭曲），再連乘成指數。價格未還原權值，除息日會有輕微低估。"""
import json, re, sys, os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = json.load(open(f"{R}/data/prices.json", encoding="utf8"))
IX = json.load(open(f"{R}/data/index.json", encoding="utf8"))
G = json.load(open(f"{R}/groups.json", encoding="utf8"))
s = open(f"{R}/revenue-data.js", encoding="utf8").read()
D, _ = json.JSONDecoder().raw_decode(s[s.index("const D=") + 8:])
dates, C = P["dates"], P["c"]
name = {x["c"]: x["n"] for x in D["all"]}
name.update(G.get("names", {}))
ind = {}
for x in D["all"]:
    k = x["i"].split("（")[0]
    ind.setdefault(k, []).append(x["c"])
MIN_N = 5
groups = {}
for k, v in ind.items():
    if len(v) >= MIN_N and k != "其他":
        groups[k] = {"t": "產業", "codes": v}
for k, v in G["themes"].items():
    v = [c for c in v if c in C]
    if len(v) >= 2:
        groups[k] = {"t": "主題", "codes": v}
def series(codes):
    out, lv = [100.0], 100.0
    for i in range(1, len(dates)):
        rs = []
        for c in codes:
            a, b = C[c][i - 1], C[c][i]
            if a and b and a > 0:
                r = b / a - 1
                rs.append(max(-0.11, min(0.11, r)))
        lv *= 1 + (sum(rs) / len(rs) if rs else 0)
        out.append(round(lv, 2))
    return out
def tw():
    t = IX["t"]; base = None; out = []
    for d in dates:
        v = t.get(d)
        if v is None: v = out[-1][1] if out else None
        out.append((d, v))
    base = next(v for _, v in out if v)
    return [round((v or base) / base * 100, 2) for _, v in out]
res = {"dates": dates, "tw": tw(), "g": {}}
for k, g in groups.items():
    res["g"][k] = {"t": g["t"], "n": len(g["codes"]), "x": series(g["codes"]),
                   "m": [[c, name.get(c, c)] for c in g["codes"]][:60]}
open(f"{R}/sector-index.js", "w", encoding="utf8").write("window.SI=" + json.dumps(res, ensure_ascii=False, separators=(",", ":")) + ";\n")
print("族群", len(res["g"]), "天數", len(dates), "最新", dates[-1])
