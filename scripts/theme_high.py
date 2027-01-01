#!/usr/bin/env python3
"""股價創高頁的「題材」和「每月飆股」。每天收盤後跑一次（要在 pattern_day.py 之後，那一步會存當天開高低和張數）。

題材成群（data/theme-high.json）
  入選：近 5 日均成交值 ≥ 3 億，而且近 5 個交易日內收盤創一年新高。同題材 ≥ 2 檔才成群。
  d  連續成群天數；new＝近 20 天第一次成群（前 5 天內）；q＝離季線 %
每天的名單另存 data/theme-high-log.json（live 那天起是當天真的算出來的；之前的是 2027/1/1 回推）。

每月飆股（data/movers.json）
  當月漲幅前 20 名（2027-01-01 由 10 名增加；下個月表現 a、up、n 和頁面的平均仍只算前 10 名，才能和以前比），當月平均每日成交值 ≥ 1 億。單日漲跌超過 10.5% 的跳動當成分割或減資：1 拆 2、3、4… 會還原，其他不計入。
  本月選出＝當月第一次：創一年新高、★主流族群的創高股、或公布營收創 13 個月新高而且站上月線。選出後不再更改。
  最早出現＝往回找，相隔不超過 20 個交易日算同一波。
  h＝當月漲 30% 以上的檔數（日均成交值 1 億以上）。
  當月主流 g：同題材至少 4 檔，貨櫃航運 3 檔（日均成交值 5,000 萬以上），漲幅中位數 ≥ 8%、比加權多 ≥ 8 點、七成以上上漲；最多 3 個（貨櫃航運另計，見 LESS），成分股重複一半以上只留漲最多的。
  每筆 [題材, 漲幅中位數, 上漲比例, 檔數, 領漲 3 檔, 受惠原因, 來源網址, 後來, 成分股]；受惠原因、來源網址是人工補的，重算時會保留。
  後來＝從當月底算起 [1 個月後族群漲幅中位數, 同期加權, 3 個月後族群, 同期加權]，after() 每天補，還沒滿的是 null；成分股是當月算漲幅用的那幾檔，滿 3 個月就拿掉。給 heat-find.js（對照以前的事件）用。
  強度 data/strength.json（py 2027-01-01）：每月一筆，d＝每個交易日是幾號，v[k]＝當月第 k+1 個交易日收盤時，漲最多 30 檔從月初到那天的平均漲幅（%）。
    只看上個月底時近 20 日均成交值 ≥ 1 億的股票，名單月中不變；漲最多的 30 檔每天重挑。動能溫度計 heat.html（用 strength.js）和 brief2.html 的週末整理拿同一天數跟上個月、前 12 個月比。2009 年起，更早的是回推。
    r＝不歸零的版本（py 2027-01-01，動能溫度計「一整年」用）：d 日期、s 漲最多 30 檔近 20 個交易日的平均漲幅、t 贏過前 240 天裡幾 % 的日子、x 加權。
      2025/12 起每天接在後面；更早的在 data/strength-hist.json，不再變動。
    g[k]＝同一天符合「當月主流」條件的族群個數（條件同 lead()，不限 3 個，從月初算到那天；2017 年起，題材用現在的名單回推）。
  data/index-week.json 是加權 t、櫃買 o 每週最後一天的收盤，畫圖用。
  data/movers-state.json 是這個月的選出紀錄和進行中的波段，給隔天接著算。
收盤價沒有還原除權息。題材名單用當天的 groups.json。"""
import gzip, json, os, re, sys
import numpy as np

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIN5, NEAR, MINMEM, QUIET, FRESH = 3, 5, 2, 20, 5     # 億、天、檔、天、天
GAP, POOL, TOP, AVG, LIM = 20, 1, 20, 10, .105      # 名單 20 檔；下個月表現只算前 10 名
LESS = {"貨櫃航運": 3}      # 當月主流至少 4 檔，這幾個族群本來就只有 3 檔，放寬；排進前 3 名才列，而且不佔 3 個名額（py 2027-01-01）


def jl(p, d=None):
    p = f"{R}/{p}"
    if not os.path.exists(p):
        return d
    return json.load(gzip.open(p, "rt", encoding="utf8") if p.endswith(".gz") else open(p, encoding="utf8"))


def js(p, name=None):
    s = open(f"{R}/{p}", encoding="utf8").read()
    i = s.index(name) if name else 0
    return json.JSONDecoder().raw_decode(s[s.index("{", i):])[0]


def save(p, o, lines=None):
    """lines：這個鍵底下一筆一行，每天只動到幾行"""
    f = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    if lines:
        v = o[lines]
        body = ",\n".join(f"{f(k)}:{f(x)}" for k, x in v.items()) if isinstance(v, dict) else ",\n".join(map(f, v))
        b = "{}" if isinstance(v, dict) else "[]"
        s = "{" + ",".join(f"{f(k)}:" + (b[0] + "\n" + body + "\n" + b[1] if k == lines else f(x)) for k, x in o.items()) + "}\n"
    else:
        s = f(o) + "\n"
    t = f"{R}/{p}.tmp"
    open(t, "w", encoding="utf8").write(s)
    os.replace(t, f"{R}/{p}")


class Px:
    """收盤價矩陣：cl 原始、a 扣掉分割跳動（一整列一檔股票）"""
    def __init__(s, dates, c, fix=None):
        s.D = list(dates)
        s.codes = sorted(k for k in c if re.fullmatch(r"[1-9]\d{3}", k))
        s.ci = {k: i for i, k in enumerate(s.codes)}
        s.cl = np.array([[np.nan if x is None else x for x in c[k]] for k in s.codes], float)
        n, N = s.cl.shape
        f = s.cl.copy()                                   # 沒成交的日子沿用前價，最多 10 天
        for k in range(1, N):
            m = np.isnan(f[:, k])
            f[m, k] = f[m, k - 1]
        age = np.zeros(n)
        for k in range(N):
            age = np.where(np.isnan(s.cl[:, k]), age + 1, 0)
            f[age > 10, k] = np.nan
        with np.errstate(all="ignore"):
            r = f[:, 1:] / f[:, :-1] - 1
        first = np.where((~np.isnan(s.cl)).any(1), np.argmax(~np.isnan(s.cl), axis=1), N)     # 新上市前 5 天沒有漲跌幅限制，不能當成分割
        ipo = (first[:, None] > 0) & (np.arange(1, N)[None, :] <= first[:, None] + 5)
        r[np.isnan(r)] = 0
        for i, k in zip(*np.where((np.abs(r) > LIM) & ~ipo)):     # 分割：認得出 1 拆 k 就還原那天的漲跌；認不出來（減資等）當天算 0
            q = [(1 + r[i, k]) * m - 1 for m in (2, 3, 4, 5, 10, 20)]
            r[i, k] = min(q, key=abs) if min(map(abs, q)) <= LIM else 0
        s.a = np.hstack([np.ones((n, 1)), np.cumprod(1 + r, axis=1)])
        s.a[np.isnan(f)] = np.nan

    def ma(s, t, w):
        x = s.a[:, max(0, t - w + 1):t + 1]
        ok = (~np.isnan(x)).sum(1) >= w * .9
        return np.where(ok, np.nansum(x, 1) / np.maximum(1, (~np.isnan(x)).sum(1)), np.nan)

    def high(s, t, w=250, need=200):
        x = s.a[:, max(0, t - w + 1):t + 1]
        ok = (~np.isnan(x)).sum(1) >= need
        mx = np.where(np.isnan(x), -1, x).max(1)
        return ok & ~np.isnan(s.cl[:, t]) & (s.a[:, t] >= mx * .99999)


def v5(P, t, tv):
    """tv(日期) → {代號: 億}；近 5 日均成交值，至少 3 天有資料"""
    M = np.full((len(P.codes), 5), np.nan)
    for k, d in enumerate(P.D[t - 4:t + 1]):
        for c, x in (tv(d) or {}).items():
            if c in P.ci and x:
                M[P.ci[c], k] = x
    n = (~np.isnan(M)).sum(1)
    return np.where(n >= 3, np.nansum(M, 1) / np.maximum(1, n), 0)


# ───────────── 題材成群 ─────────────
def picks(P, t, tv):
    v = v5(P, t, tv)
    h = np.zeros(len(P.codes), bool)
    for k in range(t - NEAR + 1, t + 1):
        h |= P.high(k)
    return v, h & (v >= MIN5) & ~np.isnan(P.a[:, t])


def groups(P, t, tv, themes):
    v, ok = picks(P, t, tv)
    S = sorted((c for c in P.codes if ok[P.ci[c]]), key=lambda c: -v[P.ci[c]])
    s = set(S)
    G = {g: [c for c in sorted(set(l) & s, key=lambda c: -v[P.ci[c]])] for g, l in themes.items()}
    return v, S, {g: l for g, l in G.items() if len(l) >= MINMEM}


def page(P, t, tv, themes, log, tx):
    v, S, G = groups(P, t, tv, themes)
    D = sorted(d for d in log if d < P.D[t])
    m60, now, out = P.ma(t, 60), P.a[:, t], []
    def row(c):
        i = P.ci[c]
        x = P.a[i, t - 59:t + 1] / now[i]
        return [c, round(float(v[i]), 1), None if np.isnan(m60[i]) else round(100 * (now[i] / m60[i] - 1)),
                [None if np.isnan(z) else round(float(z), 3) for z in x[::2 if len(x) % 2 else 1]]]
    for g, l in G.items():
        d = 1
        while d <= len(D) and g in log[D[-d]]["g"]:
            d += 1
        prev = D[max(0, len(D) - (d - 1) - QUIET):len(D) - (d - 1)]
        new = d <= FRESH and len(prev) >= QUIET and not any(g in log[x]["g"] for x in prev)
        out.append(dict(g=g, d=d, new=int(new), tv=round(float(sum(v[P.ci[c]] for c in l))), s=[row(c) for c in l]))
    out.sort(key=lambda x: (-x["new"], -len(x["s"]), -x["tv"]))
    inn = {c for l in G.values() for c in l}
    k = sorted(d for d in tx if d <= P.D[t] and tx[d])[-60:]
    o = dict(d=P.D[t], n=len(S), G=out, solo=[row(c)[:3] for c in S if c not in inn])
    if k and k[-1] == P.D[t] and len(k) == 60:
        o.update(ix=round(tx[k[-1]]), ixm=round(sum(tx[d] for d in k) / 60))
    return o, dict(s=" ".join(S), g={g: " ".join(l) for g, l in G.items()})


# ───────────── 每月飆股 ─────────────
md = lambda d: d[5:].replace("-", "/")


def step(P, t, st, tv, ohl, main, rev):
    """收盤後走一天：更新波段 f、這個月的選出 p。ohl(日期)→{代號:(開,高,低)}；main(日期)→★主流創高股；rev(日期,已看過)→剛公布營收創高的代號"""
    d, ym = P.D[t], P.D[t][:7]
    if st.get("m") != ym:
        st.update(m=ym, p={}, rv=[])
    # 昨天選出的，補上今天的開盤（隔天開盤）
    O = ohl(d) or {}
    for c, z in st["p"].items():
        if z["o"] is None and z["d"] < d and c in O and c in P.ci and not np.isnan(P.cl[P.ci[c], t]):
            i, (o, h, l) = P.ci[c], O[c]
            if o:
                pr = P.a[i, t] / P.a[i, t - 1] - 1
                z["o"], z["od"] = o, d
                z["k"] = int(h == l and pr > .085)
    H, M20, v = P.high(t), P.ma(t, 20), v5(P, t, tv)
    new = [c for c in rev(d, set(st["rv"])) if c in P.ci]
    st["rv"] += new
    R_ = {c for c in new if P.a[P.ci[c], t] > M20[P.ci[c]]}
    ms = main(d)
    f, old = st.setdefault("f", {}), P.D[max(0, t - GAP)]
    for c in list(f):
        if f[c][2] < old:
            del f[c]
    for c in P.codes:
        i = P.ci[c]
        if np.isnan(P.cl[i, t]):
            continue
        w = [n for n, ok in (("創一年高", H[i]), ("主流族群", c in ms), ("營收創高", c in R_)) if ok]
        if not w:
            continue
        px = float(P.cl[i, t])
        if c not in f:
            f[c] = [d, px, d]
        f[c][2] = d
        if c not in st["p"]:
            st["p"][c] = dict(d=d, w="＋".join(w), px=px, f=None if f[c][0] == d else f[c][:2], s=int(v[i] < MIN5), o=None, od=None, k=0)
    return st


def month(P, t, st, avg, nm, th, note=None):
    """這個月到第 t 天的漲幅前 TOP 名"""
    ym = P.D[t][:7]
    s = max(k for k in range(t) if P.D[k][:7] < ym)
    with np.errstate(all="ignore"):
        g = P.a[:, t] / P.a[:, s] - 1
    L = [c for c in P.codes if c in nm and not np.isnan(P.cl[P.ci[c], s]) and not np.isnan(g[P.ci[c]]) and avg.get(c, 0) >= POOL]
    L = sorted(L, key=lambda c: -g[P.ci[c]])[:TOP]
    out = []
    for c in L:
        i, z, p = P.ci[c], st["p"].get(c), None
        if z:
            r = None
            if z["o"]:
                j = P.D.index(z["od"])
                r = round(100 * (P.cl[i, j] / z["o"] * P.a[i, t] / P.a[i, j] - 1))
            p = [md(z["d"]), z["w"], z["px"], r, z["k"], [md(z["f"][0]) if z["f"][0][:4] == ym[:4] else z["f"][0][2:].replace("-", "/"), z["f"][1]] if z["f"] else None, z["s"]]
        T = th.get(c, [])
        out.append([c, nm[c][0], round(100 * float(g[i]), 1), T[0] if T else nm[c][1], (note or {}).get(c) or "、".join(T[1:]), p])
    return out


def lead(P, t, s, avg, nm, themes, ix, old, cap=3):
    R_ = []
    for g, l in themes.items():
        z = [(100 * float(P.a[P.ci[c], t] / P.a[P.ci[c], s] - 1), c) for c in set(l) if c in P.ci and avg.get(c, 0) >= .5]
        z = sorted((x for x in z if x[0] == x[0]), reverse=True)
        if len(z) >= LESS.get(g, 4):
            R_.append((float(np.median([r for r, _ in z])), 100 * sum(r > 0 for r, _ in z) / len(z), g, z))
    R_.sort(reverse=True)
    out, S = [], []
    for med, up, g, z in R_:
        q = {c for _, c in z}
        if med >= 8 and med - (ix or 0) >= 8 and up >= 70 and not any(len(q & x) >= .5 * min(len(q), len(x)) for x in S):
            w = old.get(g, ["", ""])
            out.append([g, round(med, 1), round(up), len(z), [[c, nm.get(c, (c,))[0], round(r)] for r, c in z[:3]], w[0], w[1], None, " ".join(c for _, c in z)])
            S.append(q)
        if sum(x[0] not in LESS for x in out) == cap:
            break
    return out


def after(P, T, M, tx):
    """當月主流後來怎麼了：月底之後 1、3 個月，族群漲幅中位數和同期加權。那個月走完才填，填了就不再改"""
    me = {}
    for k, d in enumerate(P.D[:T + 1]):
        me[d[:7]] = k
    ms = sorted(me)
    for m in M:
        if m["m"] not in me:
            continue
        k, a = ms.index(m["m"]), me[m["m"]]
        for g in m["g"]:
            if len(g) < 9:
                continue
            o = g[7] or [None] * 4
            for j, h in ((0, 1), (2, 3)):
                if o[j] is not None or k + h >= len(ms) - 1:      # 最後一個月還在走，不算
                    continue
                b = me[ms[k + h]]
                q = [100 * float(P.a[P.ci[c], b] / P.a[P.ci[c], a] - 1) for c in g[8].split() if c in P.ci]
                q = [x for x in q if x == x]
                if q and tx.get(P.D[a]) and tx.get(P.D[b]):
                    o[j], o[j + 1] = round(float(np.median(q)), 1), round((tx[P.D[b]] / tx[P.D[a]] - 1) * 100, 1)
            g[7] = o if o[0] is not None else None
            if o[2] is not None:
                del g[8]


def strength(P, t, vol, themes=None, tx=None):
    """當月強度和主流族群個數：把這個月每一天都重算一次，漏跑也會自己補上"""
    ym, N = P.D[t][:7], 30
    s = max(k for k in range(t) if P.D[k][:7] < ym)
    ks = [(k, P.D.index(d)) for k, d in enumerate(vol["dates"]) if d in P.D and d <= P.D[s]][-20:]
    if len(ks) < 15:
        return None
    U = np.zeros(len(P.codes), bool)
    for c, a in vol["v"].items():
        if c in P.ci:
            i = P.ci[c]
            U[i] = sum((a[k] or 0) * (0 if np.isnan(P.cl[i, j]) else P.cl[i, j]) for k, j in ks) / 1e5 / len(ks) >= POOL
    o = []
    for k in range(s + 1, t + 1):
        with np.errstate(all="ignore"):
            r = P.a[U, k] / P.a[U, s] - 1
        r = np.sort(r[~np.isnan(r)])[-N:]
        o.append(round(float(r.mean()) * 100, 1) if len(r) == N else None)
    r = dict(m=ym, d=[int(x[8:]) for x in P.D[s + 1:t + 1]], v=o)
    if themes and tx:
        M = [(P.ci[c], a) for c, a in vol["v"].items() if c in P.ci]
        kd = {d: k for k, d in enumerate(vol["dates"])}
        tot, n, g = {}, 0, []
        for j in range(s + 1, t + 1):
            k = kd.get(P.D[j])
            if k is not None:
                n += 1
                for i, a in M:
                    tot[P.codes[i]] = tot.get(P.codes[i], 0) + (a[k] or 0) * (0 if np.isnan(P.cl[i, j]) else P.cl[i, j]) / 1e5
            x0, x1 = tx.get(P.D[s]), tx.get(P.D[j])
            g.append(len(lead(P, j, s, {c: v / n for c, v in tot.items()}, {}, themes, (x1 / x0 - 1) * 100, {}, 99)) if n and x0 and x1 else None)
        r["g"] = g
    return r


def roll(P, T, vol, tx, r):
    """接上還沒算的日子（平常只有今天）。股票池：20 天前那時，近 20 日均成交值 1 億以上"""
    kd = {d: k for k, d in enumerate(vol["dates"])}
    for t in range(max(40, T - 5), T + 1):
        D = P.D[t]
        if D <= r["d"][-1] or not tx.get(D):
            continue
        s = t - 20
        ks = [(kd[P.D[j]], j) for j in range(s - 19, s + 1) if P.D[j] in kd]
        if len(ks) < 15:
            print(f"[提醒] 近 20 日強度：{D} 的成交量不夠算，跳過"); continue
        U = np.zeros(len(P.codes), bool)
        for c, a in vol["v"].items():
            if c in P.ci:
                i = P.ci[c]
                U[i] = sum((a[k] or 0) * (0 if np.isnan(P.cl[i, j]) else P.cl[i, j]) for k, j in ks) / 1e5 / len(ks) >= POOL
        with np.errstate(all="ignore"):
            q = P.a[U, t] / P.a[U, s] - 1
        q = np.sort(q[~np.isnan(q)])[-30:]
        if len(q) < 30:
            continue
        v, b = round(float(q.mean()) * 100, 1), r["s"][-240:]
        r["d"].append(D); r["s"].append(v); r["x"].append(round(tx[D]))
        r["t"].append(round(100 * sum(z < v for z in b) / len(b)))
    return r


def week(tx, ox):
    """補上每週最後一天的加權、櫃買"""
    W = jl("data/index-week.json", {"d": [], "t": [], "o": []})
    import datetime
    k = lambda d: datetime.date.fromisoformat(d).isocalendar()[:2]
    for d in sorted(tx):
        if not tx[d] or (W["d"] and d <= W["d"][-1]):
            continue
        if W["d"] and k(d) == k(W["d"][-1]):
            for a in "dto":
                W[a].pop()
        W["d"].append(d); W["t"].append(round(tx[d])); W["o"].append(round(ox[d], 1) if ox.get(d) else None)
    save("data/index-week.json", W)


def main():
    A, tvh, themes = jl("data/prices.json"), jl("data/tv-history.json", {}), jl("groups.json")["themes"]
    P = Px(A["dates"], A["c"])
    T = len(P.D) - 1
    IX = jl("data/index.json", {})
    tx, ox = IX.get("t", {}), IX.get("o", {})
    nm = {}
    for x in jl("data/history.json", {}).values():
        for c, z in x.items():
            nm[c] = (z[0], z[1])
    for c, z in js("revenue-trade.js").get("v", {}).items():
        nm[c] = (z[4] or nm.get(c, (c,))[0], (z[6] if len(z) > 6 else "") or nm.get(c, ("", "其他"))[1])
    th = {}
    for g, l in themes.items():
        for c in l:
            th.setdefault(c, []).append(g)
    tv = lambda d: tvh.get(d)

    # 題材成群：補上還沒存的日子（平常只有今天）
    log = jl("data/theme-high-log.json", {"live": P.D[T], "d": {}})
    last = max(log["d"], default="")
    todo = [t for t in range(max(NEAR, T - 8), T + 1) if P.D[t] > last or t == T]
    for t in todo:
        o, r = page(P, t, tv, themes, log["d"], tx)
        log["d"][P.D[t]] = r
    save("data/theme-high-log.json", log, "d")
    save("data/theme-high.json", o)
    print(f"題材成群：{o['d']} 入選 {o['n']} 檔，{len(o['G'])} 個族群，新族群 {[g['g'] for g in o['G'] if g['new']]}")

    # 每月飆股
    st, mv = jl("data/movers-state.json"), jl("data/movers.json", {"m": []})
    if not st:
        sys.exit("[錯誤] 找不到 data/movers-state.json")
    K = js("sector-marks.js")
    ix = {d: str(k) for k, d in enumerate(K["dates"])}
    def ms(d):
        k = ix.get(d)
        return set() if k is None else {c for g, h in K["h"].items() if k in h and K["g"][g][int(k)] in "23" for c in h[k].split()}
    try:
        RD = js("revenue-data.js", "const D=")["all"]
    except (OSError, ValueError):
        RD = []
    rev = lambda d, seen: [r["c"] for r in RD if r.get("hi") and (r.get("nw") or "")[:7] == d[:7] and r["nw"] <= d and r["c"] not in seen]
    def ohl(d):
        z = jl(f"data/ohl/day/{d}.json.gz")
        if not z:
            return None
        v = z["v"] if isinstance(z["v"], list) else json.loads(z["v"])
        return {c: x for c, x in zip(z["c"].split(","), v) if x}
    vol = jl("data/ohl/day/vol.json", {"dates": [], "v": {}})
    for t in range(1, T + 1):
        if P.D[t] <= st["at"]:
            continue
        step(P, t, st, tv, ohl, ms, rev)
        st["at"] = P.D[t]
        ym = P.D[t][:7]
        ks = [(k, P.D.index(d)) for k, d in enumerate(vol["dates"]) if d[:7] == ym and d <= P.D[t] and d in P.D]
        avg = {}
        if ks:
            for c, a in vol["v"].items():
                if c in P.ci:
                    q = [(a[k] or 0) * (0 if np.isnan(P.cl[P.ci[c], j]) else P.cl[P.ci[c], j]) / 1e5 for k, j in ks]
                    avg[c] = sum(q) / len(q)
        s = max(k for k in range(t) if P.D[k][:7] < ym)
        old = mv["m"].pop() if mv["m"] and mv["m"][-1]["m"] == ym else {}
        i = [r for r in month(P, t, st, avg, nm, th)]
        x = round((tx[P.D[t]] / tx[P.D[s]] - 1) * 100, 1) if tx.get(P.D[t]) and tx.get(P.D[s]) else old.get("ix")
        # 上個月的前 10 名，這個月到目前的平均
        if mv["m"]:
            p = mv["m"][-1]
            g = [P.a[P.ci[r[0]], t] / P.a[P.ci[r[0]], s] - 1 for r in p["i"][:AVG] if r[0] in P.ci]
            g = [float(z) for z in g if not np.isnan(z)]
            if g:
                p["a"], p["up"], p["n"] = round(100 * sum(g) / len(g), 1), sum(z > 0 for z in g), len(g)
        y = round((ox[P.D[t]] / ox[P.D[s]] - 1) * 100, 1) if ox.get(P.D[t]) and ox.get(P.D[s]) else old.get("ox")
        g = lead(P, t, s, avg, nm, themes, x, {q[0]: q[5:7] for q in old.get("g", [])})
        with np.errstate(all="ignore"):
            r = P.a[:, t] / P.a[:, s] - 1
        h = sum(1 for c, v in avg.items() if v >= POOL and r[P.ci[c]] >= .3)      # 漲 30% 以上的檔數
        mv["m"].append(dict(m=ym, e=P.D[t], ix=x, ox=y, a=None, up=None, n=None, h=h, g=g, i=i))
        print(f"每月飆股：{P.D[t]}，" + "、".join(f"{r[1]} {r[2]}%" for r in i[:3]))
    after(P, T, mv["m"][-5:], tx)
    save("data/movers-state.json", dict(at=st["at"], m=st["m"], rv=st["rv"], f=st["f"], p=st["p"]), "p")
    save("data/movers.json", mv, "m")
    week(tx, ox)
    sg, z = jl("data/strength.json"), strength(P, T, vol, themes, tx)
    if sg and z:
        sg["m"] = [x for x in sg["m"] if x["m"] != z["m"]] + [z]
        if sg.get("r"):
            try:
                sg["r"] = roll(P, T, vol, tx, sg["r"])
            except Exception as e:                         # 這段失敗不影響原本的月版
                print("[提醒] 近 20 日強度沒算出來：", type(e).__name__, e)
        save("data/strength.json", sg, "m")
        print(f"強度：{z['m']} 第 {len(z['v'])} 天 {z['v'][-1]}%")


if __name__ == "__main__":
    main()
