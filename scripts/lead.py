#!/usr/bin/env python3
"""龍頭啟動／波段候選（戰情室「主流」頁）。由 update_sector_index.py 呼叫（在 flow.py 之後），結果存 data/intraday/lead.json，不用另外排程。
只存「下一個交易日盤中要比的門檻」和「今天收盤的結果」，盤中由 live.html 的 LEAD() 用即時價判斷；兩邊規則要一起改。

波段候選＝族群達到主流標準的當天，三項全中：
  ① 族群指數（成員每日漲跌平均、單日截在 ±11%，累加）在 60 日均線上，而且均線比 10 日前高
  ② 至少 2 檔創一年新高（還原除權息的近似：用每日漲跌累加）
  ③ 前一天為止的近 20 日漲幅，在主題族群裡排前 10
龍頭啟動＝成員個股：過去 60 天有七成以上收在年線（240 日）下，今天收在年線上、創 60 日新高、漲 6% 以上、成交值 ≥ 前 20 日平均 2.5 倍且 ≥ 1 億。
回測（2018～2021／2022～2026，現在的名單往回推、只用收盤，盤中亮燈的效果沒測過）：
  三項全中：20 日後平均贏主題族群中位數 +5.0／+6.0 點、走成波段（贏 8 點以上）31／38%；只中 0～1 項 +1.0／+1.5 點、16／21%。
  三項全中又同一天有龍頭啟動：5 天內吐光 27／38%，沒有則 45／46%（37、68 次，樣本少；20 日漲幅沒有比較大）。
  只有龍頭啟動、族群沒全中：30 天內全中的機率 23／25%，平常 10／11%。
  大盤在季線下時（2022 年後）中兩項以上只贏 0.7 點，幾乎沒有優勢。
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from longpx import load, R

OUT = f"{R}/data/intraday/lead.json"
TOP, KEEP = 10, 10


def mean(a):
    return sum(a) / len(a) if a else None


def build(themes, day=None, tv=None):
    """themes＝{族群: [代號]}；day＝算到哪一天（測試用，預設最後一天）；tv＝{日期: {代號: 億}}（預設讀 flow-tv.json）"""
    D, C = load()
    if day:
        n = D.index(day) + 1
        D = D[:n]; C = {c: a[:n] for c, a in C.items()}
    D = D[-330:]; C = {c: a[-330:] for c, a in C.items()}
    N = len(D)
    if N < 320:
        raise ValueError(f"收盤價只有 {N} 天")
    if tv is None:
        P = json.load(open(f"{R}/data/intraday/flow-tv.json", encoding="utf8"))
        tv = {d: {c: a[j] for c, a in P["v"].items()} for j, d in enumerate(P["d"])}
    if D[-1] not in tv:
        raise ValueError(f"還沒有 {D[-1]} 的成交值")
    vd = [d for d in D if d in tv]
    themes = {k: [c for c in v if c in C] for k, v in themes.items()}
    themes = {k: v for k, v in themes.items() if len(v) >= 3}
    codes = sorted({c for v in themes.values() for c in v})
    ret, adj = {}, {}
    for c in codes:
        a, r, s, z = C[c], [None] * N, 0.0, [None] * N
        for t in range(N):
            if t and a[t] and a[t - 1]:
                x = (a[t] / a[t - 1] - 1) * 100
                if abs(x) <= 11:
                    r[t] = x; s += x
            if a[t]:
                z[t] = s
        ret[c], adj[c] = r, z
    gi = {}
    for k, v in themes.items():
        s, o = 0.0, []
        for t in range(N):
            w = [ret[c][t] for c in v if ret[c][t] is not None]
            if len(w) >= 3:
                s += sum(w) / len(w)
            o.append(s)
        gi[k] = o

    def rank(t):                                    # t 這天收盤為止的近 20 日漲幅名次
        o = sorted(themes, key=lambda k: -(gi[k][t] - gi[k][t - 20]))
        return {k: i + 1 for i, k in enumerate(o)}

    def is_hi(c, t):
        w = [x for x in adj[c][t - 249:t + 1] if x is not None]
        return adj[c][t] is not None and len(w) >= 200 and adj[c][t] >= max(w) - 1e-9

    ma = {}
    def ma240(c, t):
        if (c, t) not in ma:
            w = [x for x in C[c][t - 239:t + 1] if x]
            ma[c, t] = mean(w) if len(w) >= 216 else None
        return ma[c, t]

    def under(c, t):                                # t 之前（不含 t）60 天，收在年線下的比例
        return sum(1 for u in range(t - 60, t) if C[c][u] and ma240(c, u) and C[c][u] < ma240(c, u)) / 60

    def avg20(c, t):                                # t 之前（不含 t）20 天平均成交值
        i = vd.index(D[t]) if t < N else len(vd)
        w = vd[max(0, i - 20):i]
        return sum(tv[d].get(c) or 0 for d in w) / len(w) if len(w) >= 15 else None

    def fired(c, t):
        p, m = C[c][t], ma240(c, t)
        if not p or not m or p <= m or (ret[c][t] or 0) < 6 or D[t] not in tv:
            return False
        v, a = tv[D[t]].get(c) or 0, avg20(c, t)
        h = [x for x in C[c][t - 60:t] if x]
        return v >= 1 and a is not None and v >= 2.5 * a and bool(h) and p > max(h) and under(c, t) >= .7

    T = N - 1
    r0, r1 = rank(T - 1), rank(T)
    g = {}
    for k, v in themes.items():
        s = gi[k]; m0, m1 = mean(s[T - 59:T + 1]), mean(s[T - 69:T - 9])
        g[k] = {"s": round(sum(s[T - 58:T + 1]) - 59 * s[T], 2),        # 前 59 天合計，以今天收盤為 0
                "m": round(mean(s[T - 68:T - 8]) - s[T], 3),            # 下一個交易日要比的「10 日前均線」
                "k": r1[k],
                "c": [int(s[T] > m0 and m0 > m1), sum(is_hi(c, T) for c in v), r0[k]]}
    x = {}
    for c in codes:
        p = C[c][T]
        if not p:
            continue
        w = [z for z in adj[c][T - 248:T + 1] if z is not None]
        hi = round(p * (1 + (max(w) - adj[c][T]) / 100), 2) if len(w) >= 200 else None
        q = [z for z in C[c][T - 238:T + 1] if z]; h = [z for z in C[c][T - 59:T + 1] if z]; a = avg20(c, N)
        ld = [round(mean(q), 2), max(h), round(a, 2)] if len(q) >= 216 and a is not None and under(c, N) >= .7 else None
        x[c] = [hi] + (ld or [])
    rc = {}
    for t in range(T, T - KEEP, -1):
        for k, v in themes.items():
            for c in v:
                if fired(c, t) and c not in [z[0] for z in rc.get(k, [])]:
                    rc.setdefault(k, []).append([c, D[t]])
    return {"d": D[T], "top": TOP, "g": g, "x": x, "r": rc}


def save(themes):
    j = build(themes)
    json.dump(j, open(OUT, "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
    return j


if __name__ == "__main__":
    j = save(json.load(open(f"{R}/groups.json", encoding="utf8"))["themes"])
    ok = [k for k, v in j["g"].items() if v["c"][0] and v["c"][1] >= 2 and v["c"][2] <= TOP]
    print(j["d"], "三項全中（還要看當天有沒有達到主流標準）：", ok)
    print("近 10 日龍頭啟動：", j["r"])
