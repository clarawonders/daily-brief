#!/usr/bin/env python3
"""綜合選股：把月營收、法人籌碼、股價強弱、族群合成一張表，輸出 screener-data.js 給 screen.html。
不抓任何網路資料，只讀網站已經每天更新的檔案；請放在 daily-trade.yml 的最後（stock_chips.py 之後）。

  revenue-data.js / revenue-all.js   月營收（年增率、13 個月新高、3 個月加速）
  chips-data.js                      外資／投信買賣超、投本比（stock_chips.py 產生）
  data/prices.json                   收盤價（20 日漲跌、60 日新高、均線）
  sector-index.js                    族群成員與族群指數（族群強弱）
  sector-marks.js                    族群主流標記 ★（主流名單用，和族群指數頁同一套定義）
  data/index.json、revenue-trade.js、data/tv-history.json   加權指數、成交值

七份現成名單（LISTS）在這裡判定，網頁只負責顯示；每天把名單記在 screener-data.js 的 H，5 日、20 日後和加權比，累計在 A。
"""
import json, os, re

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def jsobj(path, start="="):
    t = open(f"{R}/{path}", encoding="utf-8").read()
    i = t.index(start) + len(start)
    return json.JSONDecoder().raw_decode(t[i:].lstrip())[0]


MIN_TV = 1.0          # 現成名單只收近 5 日平均成交值 1 億以上
NEAR = 5.0            # 「主流強勢股」：離一年高點幾 % 以內
FALL = -8.0           # 加權近 60 日從高點跌超過這個幅度，才有「抗跌」名單
LISTS = ["hi", "main", "hold", "pull", "trust", "rev", "acc"]     # 順序＝R[31] 的位元順序，要和 screen.html 一致


ACC_W = 12            # 「大戶默默收」：看最近 12 週的集保資料。同期間回測：4 週沒用、8 週略好、12 週最好
ACC_TV = 0.1          # 這份名單要找平常冷清的股票，成交值門檻放低到 0.1 億


def holders():
    """大戶默默收的原料：400 張以上大戶持股、股東人數的變化，和同一段期間外資＋投信買賣超占股本的比例。
    回傳 (代號 → [大戶增減百分點, 股東人數增減%, 法人占股本%, 大戶增加的週數比例, 單週最大增幅], 週數)"""
    try:
        T = json.load(open(f"{R}/data/tdcc.json", encoding="utf-8"))
        CH = json.load(open(f"{R}/data/chip-history.json", encoding="utf-8"))
        BQ = json.load(open(f"{R}/data/funding-bs.json", encoding="utf-8"))["q"]
        cap = {c: v[1] * 100 for c, v in BQ[max(BQ)].items() if v and v[1]}          # 發行股數，同 stock_chips.py
    except Exception as e:
        print("[提醒] 大戶默默收的資料讀取失敗：", e); return {}, 0
    ws = sorted(T)[-ACC_W:]
    if len(ws) < 2:
        return {}, len(ws)
    iso = lambda w: f"{w[:4]}-{w[4:6]}-{w[6:]}"
    ds = [d for d in CH if iso(ws[0]) < d <= iso(ws[-1])]
    out = {}
    for c in T[ws[-1]]:
        a = [T[w][c] for w in ws if c in T[w]]
        if len(a) < len(ws) or not a[0][2] or not cap.get(c):
            continue
        st = [y[1] - x[1] for x, y in zip(a, a[1:])]
        inst = sum(sum((CH[d].get(c) or [0, 0])[:2]) for d in ds) / cap[c] * 100
        out[c] = [round(a[-1][1] - a[0][1], 2), round((a[-1][2] / a[0][2] - 1) * 100, 3), round(inst, 2),
                  sum(x > 0 for x in st) / len(st), max(st)]
    return out, len(ws)


def adj(px):
    """還原：單日漲跌超過 10.6% 視為除權息、減資跳動，不計"""
    a = [1.0]
    for p, q in zip(px, px[1:]):
        k = q / p
        a.append(a[-1] * (k if abs(k - 1) < .106 else 1))
    return a


BASE_N = 240          # 基期看近 240 個交易日，和型態篩選（pattern.html 的 loUp）同一段


def rally(raw, days):
    """近一年的漲勢區間（還原收盤）：[比最低點高 %, 最低點日期 月日, 最低點之後最高漲到 %, 一年高點比最低點高 %]。
    這段期間才掛牌的，前 5 個交易日沒有漲跌幅限制，不算。給 holders.html 標基期用"""
    v = [(d, p) for d, p in zip(days, raw) if p]
    if not any(raw[:6]):
        v = v[5:]
    if len(v) < 20:
        return None
    a = adj([p for _, p in v])[-BASE_N:]
    lo = min(a); i = max(k for k, x in enumerate(a) if x == lo)
    return [round((x / lo - 1) * 100) for x in (a[-1],)] + [int(v[len(v) - len(a) + i][0][5:].replace("-", ""))] + [
        round((max(a[i:]) / lo - 1) * 100), round((max(a) / lo - 1) * 100)]


def market_fall(days, idx):
    """加權近 60 日：高點 → 其後最低點的跌幅與日期"""
    w = [(d, idx[d]) for d in days if idx.get(d)][-60:]
    best = (0.0, None, None); hi = w[0]
    for x in w:
        if x[1] > hi[1]:
            hi = x
        k = (x[1] / hi[1] - 1) * 100
        if k < best[0]:
            best = (k, hi[0], x[0])
    return best


def track(old, day, lists, PX, idx):
    """名單成績：滿 5 日、20 日就和加權比，加進累計；滿 20 日的明細刪掉"""
    H, A = old.get("H") or {}, old.get("A") or {}
    H[day] = {**lists, **{k: v for k, v in (H.get(day) or {}).items() if k.startswith("_")}}
    ds = sorted(idx)
    for d in sorted(H):
        if d not in ds:
            continue
        for n in (5, 20):
            i = ds.index(d) + n
            if i >= len(ds) or f"_{n}" in H[d]:
                continue
            e = ds[i]; m = (idx[e] / idx[d] - 1) * 100
            for k in LISTS:
                v = [(PX[c][e] / PX[c][d] - 1) * 100 - m for c in H[d].get(k) or [] if c in PX and PX[c].get(d) and PX[c].get(e)]
                if v:
                    a = A.setdefault(k, {}).setdefault(str(n), [0, 0.0, 0, 0])   # 天數、平均差累加、贏的檔次、總檔次
                    a[0] += 1; a[1] = round(a[1] + sum(v) / len(v), 3); a[2] += sum(x > 0 for x in v); a[3] += len(v)
            H[d][f"_{n}"] = 1
        if "_20" in H[d]:
            del H[d]
    return H, A


def main():
    D = jsobj("revenue-data.js", "const D=")
    META = jsobj("revenue-data.js", "const META=")
    rev = {r["c"]: r for r in D["all"]}
    try:
        for r in jsobj("revenue-all.js"):
            rev.setdefault(r["c"], r)
    except Exception as e:
        print("[提醒] revenue-all.js 讀取失敗：", e)
    CK = jsobj("chips-data.js")
    S = CK["S"]
    P = json.load(open(f"{R}/data/prices.json", encoding="utf-8"))
    SI = jsobj("sector-index.js")
    tw = SI["tw"]

    # 族群強弱：近 20 日族群指數相對加權（百分點），同類型內排名百分位（1＝最強）
    G, mem = {}, {}
    def rel20(x):
        if len(x) < 21 or len(tw) < 21 or not x[-21] or not tw[-21]:
            return None
        return (x[-1] / x[-21] - 1) * 100 - (tw[-1] / tw[-21] - 1) * 100
    by_t = {}
    for k, g in SI["g"].items():
        if g.get("t") not in ("大類", "主題"):
            continue
        e = rel20(g.get("x") or [])
        if e is None:
            continue
        by_t.setdefault(g["t"], []).append((k, e))
        for m in g.get("m") or []:
            mem.setdefault(m[0], []).append(k)
    for t, arr in by_t.items():
        arr.sort(key=lambda z: -z[1])
        for i, (k, e) in enumerate(arr):
            G[k] = [t, round(e, 1), round(1 - i / max(1, len(arr) - 1), 2) if len(arr) > 1 else 1]

    # 現成名單用的資料
    MK = jsobj("sector-marks.js")
    star = {}                                          # 概念族群 → (近 5 日有★, 近 60 日有★)
    for k, g in SI["g"].items():
        if g.get("t") == "主題" and k in MK["g"]:
            m = MK["g"][k]
            star[k] = (any(x in "23" for x in m[-5:]), any(x in "23" for x in m[-60:]))
    idx = json.load(open(f"{R}/data/index.json", encoding="utf-8"))["t"]
    days = P["dates"]
    fall, d0, d1 = market_fall(days, idx)
    TR = jsobj("revenue-trade.js")
    try:
        TV = json.load(open(f"{R}/data/tv-history.json", encoding="utf-8"))
    except Exception:
        TV = {}
    TV[TR["d"]] = {c: v[0] for c, v in TR["v"].items() if v and v[0]}
    tvd = sorted(TV)[-5:]
    PX, lists = {}, {k: [] for k in LISTS}
    HD, nw = holders(); loose = 0

    out = {}
    for c, s in S.items():
        if c.startswith("0"):
            continue                                   # ETF 不列入選股
        px = [v for v in P["c"].get(c, []) if v]
        if len(px) < 61:
            continue
        cl = px[-1]
        r20 = round((cl / px[-21] - 1) * 100, 1)
        hi60 = int(cl >= max(px[-60:]))
        ma20, ma60 = sum(px[-20:]) / 20, sum(px[-60:]) / 60
        rv = rev.get(c)
        yoy = yp = None
        rh = mo = st = turn = 0
        if rv:
            ys = [v for v in rv.get("y") or []]
            if rv.get("u"):
                ys = ys[:-1]                           # 最新月還沒公布
            if ys:
                yoy = ys[-1]
                yp = ys[-2] if len(ys) > 1 else None
            rh = int(bool(rv.get("hi")) and not rv.get("u"))
            mo = {"acc": 1, "dec": -1}.get(rv.get("mo"), 0)
            st = rv.get("s") or 0
            turn = int(yoy is not None and yp is not None and yp <= 0 < yoy)
        gs = mem.get(c, [])
        big = next((k for k in gs if G.get(k, [""])[0] == "大類"), "")
        th = sorted((k for k in gs if G.get(k, [""])[0] == "主題"), key=lambda k: -G[k][2])[:3]
        gbest = max([G[k][2] for k in gs if k in G] or [0])
        gworst = min([G[k][2] for k in gs if k in G] or [1])
        y1 = px[-250:]
        hi250, lo250, lo60 = int(cl >= max(y1)), int(cl <= min(y1)), int(cl <= min(px[-60:]))
        ma240 = sum(px[-240:]) / len(px[-240:])
        # 現成名單
        dd = [d for d, v in zip(days, P["c"][c]) if v]
        a = adj(px); z = PX[c] = dict(zip(dd, a))
        m20, m60 = sum(a[-20:]) / 20, sum(a[-60:]) / 60
        m60p = sum(a[-65:-5]) / len(a[-65:-5])
        dist = (a[-1] / m60 - 1) * 100
        tv = sum(TV[d].get(c, 0) for d in tvd) / len(tvd)
        mt = [k for k in gs if star.get(k, (0, 0))[0]]
        rs = (z[d1] / z[d0] - 1) * 100 if d0 and z.get(d0) and z.get(d1) else None
        f5, t5, ts = s[4] or 0, s[7] or 0, s[10] or 0
        # 上市未滿一年的用原始價：掛牌初期沒有漲跌幅限制，還原會失真
        top = (a[-1] / max(a[-250:]) if len(px) >= 250 else cl / max(px)) * 100 - 100      # 離一年高點 %
        flag = {"hi": bool(mt) and top >= -NEAR, "main": bool(mt),
                "hold": fall <= FALL and rs is not None and rs >= fall / 4 and dist > 0,
                "pull": any(star.get(k, (0, 0))[1] for k in gs) and 0 <= dist <= 5 and m60 > m60p,
                "trust": ts >= 3 and a[-1] > m20, "rev": bool(rh) and f5 + t5 > 0 and a[-1] > m20}
        # 大戶默默收：大戶增、股東人數減、不是法人買的、股價還沒大漲；單週跳超過 5 個百分點多半是私募、轉讓，不算
        h = HD.get(c)
        base = bool(h) and h[1] < 0 and h[2] <= h[0] / 3 and h[4] <= 5 and r20 <= 10 and dist <= 15
        flag["acc"] = base and h[0] >= max(.3, .15 * (nw - 1)) and h[3] >= .7              # 默默收・嚴格（留紀錄、算成績）
        if base and h[0] >= 1.1 and h[3] >= .6 and tv >= ACC_TV:
            loose += 1                                 # 默默收（一般），條件要和 holders.html 的 PS[0] 一致
        bits = 0
        for i, k in enumerate(LISTS):
            if tv >= (ACC_TV if k == "acc" else MIN_TV) and flag[k]:
                bits |= 1 << i; lists[k].append((-tv, c))
        # R：[名稱, 收盤, 20日%, 60日新高, 站上20日線, 站上60日線, 營收年增%, 前月年增%, 營收13月新高, 3個月動能(1加速/-1減速),
        #     年增連續月數, 年增轉正, 大類族群, [概念族群], 所屬族群最強百分位, 外資1日億, 投信1日億, 外資5日億, 投信5日億, 投本比20日%, 外資連續, 投信連續, 外本比20日%, 近 21 日走勢（相對起點 %，畫迷你線用）,
        #     一年新高, 一年新低, 60日新低, 站上年線, 融資5日%, 千張大戶週增減(百分點), 所屬族群最弱百分位,
        #     現成名單位元, 距季線%, 5日均成交值億, 大盤回檔期間個股漲跌%, 主流概念族群, 離一年高點%,
        #     400 張以上大戶增減(百分點), 股東人數增減%, 同期外資＋投信占股本%（後三項看近 AW 週）, 近一年漲勢區間 rally()]
        out[c] = [s[0], cl, r20, hi60, int(cl > ma20), int(cl > ma60), yoy, yp, rh, mo, st, turn, big, th, gbest,
                  s[3], s[6], s[4], s[7], s[19] if len(s) > 19 else None, s[9], s[10], s[17] if len(s) > 17 else None,
                  [round((v / px[-21] - 1) * 100) for v in px[-21:]],
                  hi250, lo250, lo60, int(cl > ma240), s[11] if len(s) > 11 else None, s[14] if len(s) > 14 else None, gworst,
                  bits, round(dist, 1), round(tv, 3 if tv < 1 else 1), None if rs is None else round(rs, 1), mt, round(top, 1) + 0.0] + (h[:3] if h else [None] * 3) + [rally(P["c"][c], days)]
    used = {k for r in out.values() for k in ([r[12]] + r[13]) if k}
    try:
        old = jsobj("screener-data.js")
    except Exception:
        old = {}
    H, A = track(old, days[-1], {k: [c for _, c in sorted(v)[:60]] for k, v in lists.items()}, PX, {d: idx[d] for d in days if idx.get(d)})
    print("現成名單：" + "、".join(f"{k} {len(v)}" for k, v in lists.items()))
    res = {"AW": nw, "AC": [loose, len(lists["acc"])], "fall": [round(fall, 1), d0, d1], "H": H, "A": A, "d": CK.get("d"), "rm": META.get("lbl"), "G": {k: G[k] for k in used if k in G}, "R": out,
           "L": CK.get("L", {})}
    open(f"{R}/screener-data.js", "w", encoding="utf-8").write(
        "window.SC=" + json.dumps(res, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print(f"綜合選股：{len(out)} 檔；營收 {META.get('lbl')}；籌碼 {CK.get('d')}；族群 {len(res['G'])} 個")


if __name__ == "__main__":
    main()
