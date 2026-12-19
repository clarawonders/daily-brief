#!/usr/bin/env python3
"""候選族群（戰情室「主流」頁的燈號）。由 update_sector_index.py 呼叫，結果放進 live-meta.js 的 LM.cand，不用另外排程。

① 候選（每天收盤後算，只用收盤價）：概念股（主題）裡，近 20 日「贏全市場中位數」的累積幅度排前 6，
   而且最近 5 個交易日有 4 天以上排在前 8。
   加權轉多頭後（季線上、季線往上，連 3 天）自動改用多頭算法：近 60 日最強的前 3 名，見 regimes()／lead()。
② 點火（盤中，live.html 算）：候選族群平均贏全市場中位數 3% 以上，而且 8 成以上成員贏中位數。
③ 近 10 日收盤點火過的日期（含大盤跌 1% 以上仍點火的日子）：反覆點火的排前面。
   回測 2022–2026：候選族群反覆點火（10 日內第 2 次以上）之後 10 日平均贏同期其他族群約 2.4%，第一次點火只有約 0.7%。
站上年線比例只是標籤，不當門檻。催化劑寫在 data/catalysts.json（人工維護，只放查得到出處的）。
"""
import json, os, re
from statistics import median

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOP, NEAR, WIN, KEEP = 6, 8, 20, 25
SKIP = {"散裝／航空"}


def regimes(tw):
    """每天的多空：加權在季線上、而且季線比 10 日前高＝多頭；連續 3 天符合（或不符合）才切換，避免在季線附近來回跳。"""
    out, now, run = [], None, 0
    for t in range(len(tw)):
        if t < 69 or not all(tw[t - 69:t + 1]):
            out.append(False)
            continue
        m = sum(tw[t - 59:t + 1]) / 60
        b = tw[t] > m > sum(tw[t - 69:t - 9]) / 60
        if now is None:
            now = b
        run = run + 1 if b != now else 0
        if run >= 3:
            now, run = b, 0
        out.append(now)
    return out


def waves(tw, t):
    """只用 t 日以前的加權收盤：回傳 (起跌日, 最近低點, 前低或 None)；近 10 日沒有新的波段低點、或跌幅不到 8% 就回 None"""
    if t < 110:
        return None
    lo = min(range(t - 9, t + 1), key=lambda u: tw[u])
    if tw[lo] > min(tw[lo - 5:lo + 1]):
        return None
    h = max(range(lo - 40, lo), key=lambda u: tw[u])
    a = cl = h
    for u in range(h, lo + 1):          # 中間反彈過 8% 以上，就從反彈後的高點重新起算
        if tw[u] < tw[cl]:
            cl = u
        if tw[u] / tw[cl] - 1 >= .08:
            a = cl = max(range(cl, lo + 1), key=lambda q: tw[q])
    if tw[lo] / tw[a] - 1 > -.08:
        return None
    p = min(range(max(0, lo - 60), a), key=lambda u: tw[u], default=None)
    if p is not None and (abs(tw[lo] / tw[p] - 1) > .06 or lo - p < 8):
        p = None
    return a, lo, p


def resist(dates, C, themes, tw, names, tv):
    """抗跌股：整段殺盤（h→b）和最後一波（a→b）都跌得比加權少（容許差 1 個百分點）、
    近 5 日均成交值 1 億以上，而且（每天收盤重算）：
    ok＝1 收在季線／半年線／年線至少一條之上（容許差 2%）；
    ok＝2 還在長均線下，但離最近的長均線 8% 以內、離兩腳之間的短期前高 12% 以內、比第一隻腳墊高且贏加權 20 個百分點以上（例：12/15 的智邦）。
    off＝1：比第一隻腳（f 前後 3 天自己的最低收盤）墊高，贏加權 10 個百分點以上；off＝0 是防禦型（跌得少、也沒什麼漲）。
    波段日期先看 data/waves.json，沒寫才自動抓。過去沒有穩定贏過市場，只用來縮小範圍，不是訊號。"""
    out, seen = {}, None
    ix = {d: i for i, d in enumerate(dates)}
    try:
        MAN = json.load(open(f"{R}/data/waves.json", encoding="utf8"))
    except Exception as e:
        print("waves.json 讀取失敗，用自動波段：", e)
        MAN = {}
    where = {}
    for k, v in themes.items():
        if k not in SKIP:
            for c in v:
                where.setdefault(c, []).append(k)
    for t in range(max(110, len(dates) - KEEP), len(dates)):
        w = waves(tw, t)
        if not w and seen and t - seen[1] <= 25:      # 低點過後 25 個交易日內沿用
            w = seen
        if w == seen and (not w or t < len(dates) - 5):      # 長均線每天重算，只留最近 5 天
            continue
        seen = w
        if not w:
            out[dates[t]] = None
            continue
        a, b, p = w
        h = max(range(max(0, b - 60), b), key=lambda u: tw[u])
        m = MAN.get(dates[b])
        if m and all(m.get(q) in ix for q in "hfa") and ix[m["h"]] < ix[m["f"]] < ix[m["a"]] < b:
            h, p, a = ix[m["h"]], ix[m["f"]], ix[m["a"]]
        pct = lambda S, x, y: (S[y] / S[x] - 1) * 100 if S and S[x] and S[y] else None
        wh, wa = pct(tw, h, b), pct(tw, a, b)
        leg = range(max(0, p - 3), min(b, p + 4)) if p is not None else None
        wf = (tw[b] / min(tw[u] for u in leg) - 1) * 100 if leg else None

        def look(c):
            S = C.get(c)
            x, y = pct(S, h, b), pct(S, a, b)
            if x is None or y is None:
                return None
            ok, dev = 0, []
            for n in (60, 120, 240):
                q = [v for v in S[max(0, t - n + 1):t + 1] if v]
                if len(q) >= n * .9 and S[t]:
                    dev.append(S[t] / (sum(q) / len(q)) - 1)
            if dev and max(dev) >= -.02:
                ok = 1
            off = 1
            if leg:
                q = [S[u] for u in leg if S[u]]
                up = (S[b] / min(q) - 1) * 100 - wf if q else -99
                off = int(up >= 10)
                hi = [S[u] for u in range(p, b) if S[u]]
                if not ok and dev and hi and max(dev) >= -.08 and S[t] / max(hi) - 1 >= -.12 and up >= 20:
                    ok = 2
            return x, y, x - wh > -1 and y - wa > -1, ok, off, pct(S, b, t)
        L = {c: look(c) for c in C if re.fullmatch(r"[1-9]\d{3}", c)}
        gs = {}
        for k, v in themes.items():
            X = [L[c] for c in v if L.get(c)] if k not in SKIP else []
            if len(X) >= 3:
                gs[k] = [round(sum(q[1] for q in X) / len(X), 1), round(sum(q[0] for q in X) / len(X), 1),
                         round(sum(bool(q[2] and q[3] and q[4]) for q in X) / len(X) * 100)]
        days = [d for d in sorted(tv) if d <= dates[b]][-5:] or sorted(tv)[:5]
        st = [[c, names.get(c, c), round(q[1], 1), round(q[0], 1), where.get(c, []), q[3], q[4], None if q[5] is None else round(q[5], 1)] for c, q in L.items()
              if q and q[2] and sum(tv[d].get(c, 0) for d in days) / len(days) >= 1]
        st.sort(key=lambda z: -z[3])
        out[dates[t]] = {"h": dates[h], "f": dates[p] if p is not None else None, "a": dates[a], "b": dates[b],
                         "wt": round(pct(tw, b, t), 1), "wh": round(wh, 1), "wa": round(wa, 1), "g": gs, "s": st}
    return out


def bears(dates, C, themes):
    """空頭族群：等權指數在季線下，而且季線比 10 日前低。只當標籤，不剔除。"""
    N, out = len(dates), {}
    T0 = max(1, N - KEEP - 75)
    for k, v in themes.items():
        if k in SKIP or len(v) < 3:
            continue
        x = [1.0] * N
        for t in range(T0, N):
            r = [max(-.11, min(.11, C[c][t] / C[c][t - 1] - 1)) for c in v if c in C and C[c][t] and C[c][t - 1]]
            x[t] = x[t - 1] * (1 + (sum(r) / len(r) if r else 0))
        for t in range(N - KEEP, N):
            m = sum(x[t - 59:t + 1]) / 60
            if x[t] < m < sum(x[t - 69:t - 9]) / 60:
                out.setdefault(dates[t], []).append(k)
    return out


def compute(dates, C, themes, tw=None, names=None):
    """themes = {族群: [代號]}；回傳 {"d": {日期: [[族群, 名次, 站上年線%, 連續入選天數, 近10日點火日, 其中大盤跌1%以上的日子]]}, "cat": {...}}"""
    N = len(dates)
    T0 = max(1, N - KEEP - 70)

    def r(c, t):
        a, b = C[c][t - 1], C[c][t]
        return b / a - 1 if a and b and -.7 < b / a - 1 < 3 else None

    ks = [k for k in themes if k not in SKIP]
    ex = {k: {} for k in ks}
    fire = {k: {} for k in ks}      # 收盤點火：平均贏中位數 3%、8 成成員贏
    for t in range(T0, N):
        al = [x for x in (r(c, t) for c in C) if x is not None]
        if len(al) < 800:
            continue
        m = median(al)
        for k in ks:
            xs = [max(-.11, min(.11, x)) for x in (r(c, t) for c in themes[k] if c in C) if x is not None]
            if len(xs) >= 3:
                ex[k][t] = sum(xs) / len(xs) - m
                if ex[k][t] >= .03 and sum(x > m for x in xs) / len(xs) >= .8:
                    fire[k][t] = bool(tw and tw[t] and tw[t - 1] and tw[t] / tw[t - 1] - 1 <= -.01)
    rank = {}
    for t in range(T0 + WIN - 1, N):
        s = sorted((k for k in ks if t in ex[k]), key=lambda k: -sum(ex[k].get(u, 0) for u in range(t - WIN + 1, t + 1)))
        rank[t] = {k: i + 1 for i, k in enumerate(s)}

    def year(k, t):
        v = []
        for c in themes[k]:
            w = [x for x in C.get(c, [])[max(0, t - 239):t + 1] if x]
            if len(w) >= 200 and C[c][t]:
                v.append(C[c][t] > sum(w) / len(w))
        return round(sum(v) / len(v) * 100) if len(v) >= 3 else None

    out, run = {}, {}
    bull = regimes(tw) if tw and len(tw) == N else [False] * N

    def lead(t):
        """多頭算法：近 60 日贏全市場中位數的累積幅度最大的前 3 個。
        （試過再除以波動，成績差不多，但會選到金控、鋼鐵這種波動小的族群，所以不用。）
        回測 2022–2026 多頭：20 日後平均比全部族群多約 3.9%，勝率約 66%；空頭時沒有用。"""
        v = []
        for k in ks:
            x = [ex[k][u] for u in range(t - 59, t + 1) if u in ex[k]]
            if len(x) >= 50 and sum(x) > 0:
                v.append((sum(x), k))
        return sorted(v, reverse=True)[:3]
    mode = {}
    for t in range(max(T0 + WIN + 3, N - KEEP), N):
        if bull[t]:
            L = lead(t)
            if L:
                mode[dates[t]] = 1
                row = []
                for i, (s, k) in enumerate(L):
                    f = [u for u in range(t - 9, t + 1) if u in fire[k]]
                    row.append([k, i + 1, year(k, t), 0, [dates[u] for u in f], [dates[u] for u in f if fire[k][u]], round(s * 100)])
                out[dates[t]] = row
                run = {}
                continue
        hit = [k for k, i in rank[t].items() if i <= TOP and sum(rank[u].get(k, 99) <= NEAR for u in range(t - 4, t + 1)) >= 4]
        run = {k: run.get(k, 0) + 1 for k in hit}
        row = []
        for k in hit:
            f = [u for u in range(t - 9, t + 1) if u in fire[k]]
            row.append([k, rank[t][k], year(k, t), run[k], [dates[u] for u in f], [dates[u] for u in f if fire[k][u]]])
        out[dates[t]] = sorted(row, key=lambda z: (-len(z[4]), z[1]))
    try:
        cat = {k: v for k, v in json.load(open(f"{R}/data/catalysts.json", encoding="utf8")).items() if not k.startswith("_")}
    except Exception as e:
        print("催化劑讀取失敗：", e)
        cat = {}
    R0 = {"d": {d: out[d] for d in sorted(out)[-KEEP:]}, "cat": cat, "bull": sorted(mode)}
    try:
        R0["bear"] = bears(dates, C, themes)
        if tw and all(tw[-170:]):
            R0["rs"] = resist(dates, C, themes, tw, names or {}, json.load(open(f"{R}/data/tv-history.json", encoding="utf8")))
    except Exception as e:
        print("抗跌／空頭標籤略過：", e)
    return R0
