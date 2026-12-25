#!/usr/bin/env python3
"""歷次重挫：把 data/crash-notes.json（人工整理的脈絡）＋加權歷史收盤＋融資餘額，合成 crash-data.js。
不必每天跑：網頁會自己接上 market-chips.js 的最新收盤。改過脈絡，或每年一次，再手動跑：
    python scripts/build_crash_data.py
"""
import gzip, json, os
from datetime import date

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J = lambda p: json.load(open(f"{R}/{p}", encoding="utf-8"))
DIG = "0123456789abcdefghijklmnopqrstuvwxyz"

ix = {d: v[0] for d, v in J("data/hist/index.json").items() if v[0]}
ix.update({d: v for d, v in J("data/market-chips.json")["idx"].items() if v})
days = sorted(ix)
gap = [(date.fromisoformat(b) - date.fromisoformat(a)).days for a, b in zip(days, days[1:])]
assert max(gap) < 36, f"收盤有缺口：{max(gap)} 天"

# 上市融資餘額（億元）：只用來算每段從起跌日到最低點增減多少，輸出不含每日數字
loan = {}
for y in range(2011, 2024):
    p = f"{R}/data/hist/mg-{y}.json.gz"
    if os.path.exists(p):
        o = json.load(gzip.open(p))
        loan.update({d: v for d, v in zip(o["dates"], o["loan"]) if v})
s = open(f"{R}/margin-data.js", encoding="utf-8").read()
loan.update({x["d"]: x["loan"] for x in json.loads(s[s.index("{"):s.rindex("}") + 1])["days"] if x.get("loan")})


def waves(c, th=0.15):
    """收盤自高點跌 th 以上算一段；自低點漲回 th 或創新高才結束。和 crash.js 的 waves() 相同，改一邊要一起改。"""
    out, hi, lo, dn = [], 0, 0, False
    for i, v in enumerate(c):
        if not dn:
            if v >= c[hi]: hi = i
            elif v <= c[hi] * (1 - th): dn, lo = True, i
        else:
            if v < c[lo]: lo = i
            elif v >= c[lo] * (1 + th) or v >= c[hi]:
                out.append((hi, lo)); hi = max(range(lo, i + 1), key=lambda k: c[k]); dn = False
    if dn: out.append((hi, lo))
    return out


notes = {k: v for k, v in J("data/crash-notes.json").items() if k[0] != "_"}
mg = {}
for a, b in waves([ix[d] for d in days]):
    a, b = days[a], days[b]
    if a in loan and b in loan: mg[a] = [b, round((loan[b] / loan[a] - 1) * 100, 1)]
    print(a, b, "有脈絡" if a in notes else "★ 沒有脈絡，請補 data/crash-notes.json", mg.get(a))
for k in notes:
    if k not in {days[a] for a, _ in waves([ix[d] for d in days])}: print("★ 脈絡對不到任何一段：", k)

out = {"d0": days[0], "g": "".join(DIG[x] for x in gap), "c": [round(ix[d], 2) for d in days], "mg": mg, "notes": notes}
with open(f"{R}/crash-data.js", "w", encoding="utf-8") as f:
    f.write("/* 歷次重挫：由 scripts/build_crash_data.py 產生，不要手改；脈絡改 data/crash-notes.json */\nwindow.CRD=" + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n")
print(os.path.getsize(f"{R}/crash-data.js") // 1024, "KB,", len(days), "天", days[-1])
