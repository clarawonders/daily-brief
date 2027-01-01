#!/usr/bin/env python3
"""沒漲成的事件（data/movers-miss.json，動能溫度計「找以前的例子」heat-find.js 用）。人工加事件，這支只補數字；手動跑，不在排程裡。

收錄標準（先定好再挑，不要事後改）：當時有媒體把這個族群寫成受惠，但那個月沒有成為當月主流。
  後來反而漲的也要收，不能只挑難看的。少於 4 檔的族群（貨櫃航運 3 檔）本來就不可能成為當月主流，不收。
每筆要自己寫：d 台股第一個反應的交易日、g 族群（groups.json 的名稱）、t 類型、w 發生什麼事和為什麼被當成受惠（自己的話）、s 來源網址。
程式補的 r：[當天族群, 當天加權, 當月族群, 當月加權, 當天領漲 3 檔, 後來（從當月底算起，同 theme_high.py 的 after()）]
加完跑 python scripts/miss_build.py；後來還沒滿 3 個月的，之後再跑一次會補上。族群漲幅是中位數，用現在的成分股回推。"""
import datetime, sys
import numpy as np
from theme_high import Px, jl, js, save

F = "data/movers-miss.json"


def main():
    O = jl(F)
    todo = [e for e in O["e"] if not e.get("r") or not e["r"][5] or e["r"][5][2] is None]
    if not todo:
        return print("沒有要補的")
    D, C = [], {}
    def add(ds, c, keep):
        n = len(D)
        D.extend(ds[i] for i in keep)
        for k, v in c.items():
            C.setdefault(k, [None] * n).extend(v[i] for i in keep)
        for k in C:
            C[k] += [None] * (len(D) - len(C[k]))
    for y in range(min(int(e["d"][:4]) for e in todo) - 1, 2100):
        z = jl(f"data/hist/px-{y}.json.gz")
        if z:
            add(z["dates"], z["c"], range(len(z["dates"])))
        elif D:
            break
    A = jl("data/prices.json")
    add(A["dates"], A["c"], [i for i, d in enumerate(A["dates"]) if not D or d > D[-1]])
    P = Px(D, C)
    tx = {d: v[0] for d, v in jl("data/hist/index.json").items()}
    tx.update({d: v for d, v in jl("data/index.json")["t"].items() if v})
    th = jl("groups.json")["themes"]
    nm = {c: z[4] for c, z in js("revenue-trade.js").get("v", {}).items() if len(z) > 4 and z[4]}
    main_ = {m["m"]: {g[0] for g in m["g"]} for f in ("data/movers-hist.json", "data/movers.json") for m in jl(f)["m"]}
    me = {d[:7]: k for k, d in enumerate(P.D)}
    ms = sorted(me)
    last = len(ms) - (str(datetime.date.today())[:7] <= ms[-1])      # 還在走的那個月不算
    for e in todo:
        L, t, ym = [c for c in th[e["g"]] if c in P.ci], P.D.index(e["d"]), e["d"][:7]
        if e["g"] in main_.get(ym, ()) or len(L) < 4:
            sys.exit(f"[錯誤] {e['d']} {e['g']}：那個月是當月主流，或不到 4 檔，不符合收錄標準")
        up = lambda c, a, b: 100 * float(P.a[P.ci[c], b] / P.a[P.ci[c], a] - 1)
        def f(a, b):
            q = [x for x in (up(c, a, b) for c in L) if x == x]
            return [round(float(np.median(q)), 1), round((tx[P.D[b]] / tx[P.D[a]] - 1) * 100, 1)]
        k = ms.index(ym)
        top = sorted(((up(c, t - 1, t), c) for c in L if up(c, t - 1, t) == up(c, t - 1, t)), reverse=True)[:3]
        af = [x for h in (1, 3) for x in (f(me[ym], me[ms[k + h]]) if k + h < last else [None, None])]
        e["r"] = f(t - 1, t) + f(me[ms[k - 1]], me[ym]) + [[[c, nm.get(c, c), round(r)] for r, c in top], af]
        print(e["d"], e["g"], e["r"])
    O["e"].sort(key=lambda e: e["d"])
    save(F, O, "e")


if __name__ == "__main__":
    main()
