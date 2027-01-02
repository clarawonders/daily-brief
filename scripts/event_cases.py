#!/usr/bin/env python3
"""戰事等突發事件，台股各族群當時的漲跌（data/event-cases.json，動能溫度計「找以前的例子」heat-find.js 用）。人工加事件，這支只補數字；手動跑，不在排程裡。

為什麼要有：每月紀錄只收「當月漲成主流」的族群，戰事常常只漲幾天，搜「伊朗」會什麼都找不到。
收錄標準：軍事衝突開打或明顯升級、當時媒體寫成台股當天主因。台股漲的也要收，不能只挑跌的。
每筆自己寫：d 台股第一個反應的交易日、n 事件、k 搜尋詞（空白隔開）、s 來源網址。
程式補的 r：{tw: [當天, 5 天, 20 天 加權%], f: 固定看的戰爭題材 [[族群, 當天, 5 天, 20 天, [[代號, 名稱, 5 天%]前 3]]…], u: 5 天最強 3 個族群（同格式）, w: 5 天最弱 3 個}，都從前一個交易日收盤算起。
族群漲幅是中位數，用現在的成分股回推（groups.json）；單日跳動超過 10.8% 的股票當成除權、減資，不算。還沒滿 20 天的是 null，之後再跑一次會補。
跑法：python scripts/event_cases.py（全部重算）。data/hist 沒有的日子用 data/prices.json"""
import gzip, json, os, re
from statistics import median

F, FIX = "data/event-cases.json", ["塑化", "貨櫃航運", "散裝航運", "軍工／無人機／航太", "航空"]
J = lambda p: json.load(gzip.open(p) if p.endswith(".gz") else open(p, encoding="utf8"))


def main():
    O, G, H = J(F), J("groups.json"), J("data/hist/index.json")
    q = open("chips-data.js", encoding="utf8").read()
    N = {c: n for c, n in re.findall(r'"(\d{4})":\["([^"]+)"', q)} | G["names"]                       # 代號→名稱
    P, V, D = {}, {}, set()
    for y in range(min(int(e["d"][:4]) for e in O["e"]) - 1, 2100):
        p = f"data/hist/px-{y}.json.gz"
        if not os.path.exists(p):
            break
        z = J(p); D.update(z["dates"])
        for k, M in (("c", P), ("v", V)):
            for c, a in z[k].items():
                M.setdefault(c, {}).update({d: x for d, x in zip(z["dates"], a) if x and x > 0})
    last = max(D)
    z = J("data/prices.json")
    for c, a in z["c"].items():
        for d, x in zip(z["dates"][-len(a):], a):
            if d > last and x:
                P.setdefault(c, {})[d] = x; D.add(d)
    S = J("data/signals-long.json"); i, t = S["cols"].index("d"), S["cols"].index("tw")
    TW = {**{r[i]: r[t] for r in S["rows"]}, **{d: v[0] for d, v in H.items() if v and v[0]}}
    D = sorted(d for d in D if TW.get(d))
    rd = lambda x: None if x is None else round(x, 1)
    for e in O["e"]:
        if e["d"] not in D:
            e["r"] = None; print("還沒有資料", e["d"], e["n"]); continue
        i = D.index(e["d"]); b = D[i - 1]
        def ret(c, k):
            if i + k > len(D):
                return None
            s = [P.get(c, {}).get(x) for x in D[i - 1:i + k]]
            if not s[0] or not s[-1]:
                return None
            p = s[0]
            for q in s[1:]:
                if q:
                    if abs(q / p - 1) > .108:
                        return None
                    p = q
            return (s[-1] / s[0] - 1) * 100
        def one(g, n):
            m = [c for c in G["themes"][g] if sum(V.get(c, {}).get(x, 0) for x in D[i - 20:i]) / 20 >= .3 and ret(c, 1) is not None]
            if len(m) < n:
                return None
            md = lambda k: (lambda a: rd(median(a)) if len(a) >= n else None)([x for x in (ret(c, k) for c in m) if x is not None])
            top = sorted(((c, ret(c, min(5, len(D) - i))) for c in m), key=lambda x: -(x[1] if x[1] is not None else -99))[:3]
            return [g, md(1), md(5), md(20), [[c, N.get(c, c), rd(x)] for c, x in top if x is not None]]
        A = [x for x in (one(g, 3) for g in G["themes"]) if x and x[2] is not None]
        A.sort(key=lambda x: -x[2])
        tw = lambda k: rd((TW[D[i + k - 1]] / TW[b] - 1) * 100) if i + k <= len(D) else None
        e["r"] = {"tw": [tw(1), tw(5), tw(20)], "f": [x for x in (one(g, 2) for g in FIX) if x], "u": A[:3], "w": A[:-4:-1]}
        print(e["d"], e["n"], e["r"]["tw"], [x[:4] for x in e["r"]["f"]])
    O["e"].sort(key=lambda e: e["d"], reverse=True)
    json.dump(O, open(F, "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
