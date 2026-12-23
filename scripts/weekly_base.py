#!/usr/bin/env python3
"""週線大底：長期打底、上方均線壓力小的股票，依「離季線多遠」分成三類。
由 top100.py 呼叫，結果跟型態篩選名單一起加密（不會出現在公開檔案）。只用標準函式庫。
  b 買點區：離季線（60 日線）-2%～+4%
  w 等拉回：高於季線 4%～10%
  f 已拉開：高於季線 10% 以上（不追）
單獨測試：python scripts/weekly_base.py"""
import datetime as dt, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MINPRICE, MINVAL = 30, 1          # 股價（元）、成交值（億）下限
BASE_MIN = 26                     # 底至少幾週
STOP = 0.05                       # 停損
SHOW = 104                        # 走勢圖週數


def adjust(L):
    """把除權、減資、分割造成的跳空接起來（單日變動超過 10.5% 視為非交易因素），以最新價為準。"""
    n = len(L); A = L[:]; miss = 0; last = None
    for i in range(n):                       # 停牌最多往後補 5 天
        if A[i]: last, miss = A[i], 0
        elif last and miss < 5: A[i] = last; miss += 1
    out = [None] * n; f = 1.0; nxt = None
    for i in range(n - 1, -1, -1):
        if not A[i]: continue
        if nxt is not None:
            r = nxt / A[i]
            if abs(r - 1) > 0.105: f *= r
        out[i] = A[i] * f; nxt = A[i]
    return out


def week_ends(D):
    """每週最後一個交易日的位置"""
    k = [dt.date.fromisoformat(d).isocalendar()[:2] for d in D]
    return [i for i in range(len(D)) if i == len(D) - 1 or k[i] != k[i + 1]]


def mean(a, need):
    v = [x for x in a if x]
    return sum(v) / len(v) if len(v) >= need else None


def analyse(L, we):
    """L＝還原後每日收盤，we＝週末位置。符合週線大底就回傳特徵，否則 None。"""
    W = [L[i] for i in we]; z = W[-1]
    if not z or len(W) < 64: return None
    ma = lambda n, off=0: mean(W[len(W) - n - off:len(W) - off], int(n * .9))
    m5, m20, m60, m60b, q = ma(5), ma(20), ma(60), ma(60, 4), mean(L[-60:], 54)
    if None in (m5, m20, m60, m60b, q) or not W[-27] or not W[-2]: return None
    hi = max(x for x in W[-104:] if x); pre = [x for x in W[-27:-1] if x]
    if len(pre) < 24: return None
    p = lambda a, b: (a / b - 1) * 100
    dd, r26, rg, s60, b60, b20 = p(z, hi), p(z, W[-27]), p(max(pre), min(pre)), p(m60, m60b), p(z, m60), p(z, m20)
    if not (-38 <= dd <= -4 and abs(r26) <= 45 and rg <= 70 and s60 >= -3 and b60 >= -2 and b20 >= -3): return None
    bl = ok = 0                              # 底的長度：往回數，85% 以上的週收盤在現價 -25%～+35% 之內
    for k, x in enumerate(reversed(W[:-1]), 1):
        if not x: break
        ok += -.25 <= x / z - 1 <= .35
        if ok / k >= .85: bl = k
    if bl < BASE_MIN: return None
    bq, wk = p(z, q), p(z, W[-2])
    if bq < -2: return None
    return dict(z=round(z, 2), bl=bl, bq=round(bq, 1), b60=round(b60, 1), s60=round(s60, 1), dd=round(dd, 1), rg=round(rg), wk=round(wk, 1), q=round(q, 2),
                st=round(z * (1 - STOP), 2), up=int(z > m5 and z > m20 and wk >= 0), g="b" if bq <= 4 else "w" if bq <= 10 else "f")


def habit(L, t, k, win):
    """t 這天之前的 win 天，有沒有守住 k 日線：收在線下不超過 2 天、沒有連續 2 天，而且靠近（3% 內）後彈開（5% 以上）至少 2 次"""
    if t - win - k < 0: return False
    below = run = hits = 0; near = False
    for i in range(t - win, t):
        m = mean(L[i - k + 1:i + 1], int(k * .9))
        if not L[i] or not m: return False
        g = L[i] / m - 1
        if g < 0:
            below += 1; run += 1
            if run > 1 or below > 2: return False
        else: run = 0
        if g <= .03: near = True
        elif g >= .05 and near: hits += 1; near = False
    return hits >= 2


def ride(L, t, k, win=12):
    """急漲模式：t 前一天的 20 日漲幅 30% 以上，而且近 12 天沿著 k 日線走（收在線下不超過 2 天、沒有連續 2 天）"""
    if t < 40 or not L[t - 1] or not L[t - 21] or L[t - 1] / L[t - 21] < 1.3: return False
    run = below = 0
    for i in range(t - win, t):
        m = mean(L[i - k + 1:i + 1], k - 1)
        if not L[i] or not m: return False
        run = run + 1 if L[i] < m else 0; below += L[i] < m
        if run > 1 or below > 2: return False
    return True


def habit_line(L):
    """慣性線：急漲的先看 5／10 日線，其他先看月線（近 30 天），再看季線（近 60 天）。
    回傳 [5|10|20|60, 狀態, 天數, 均線價, 離線%]；狀態 0＝守著（天數＝守了幾天）、1＝今天剛跌破、2＝跌破後隔天沒站回（天數＝跌破幾天）。沒有明顯慣性線回傳 None。"""
    n = len(L)
    if not L[-1]: return None
    best = None
    for k, win in ((5, 0), (10, 0), (20, 30), (60, 60)):
        if k >= 20 and best: return best               # 急漲模式已有結果（10 日線剛跌破）
        test = (lambda t: ride(L, t, k)) if not win else (lambda t: habit(L, t, k, win))
        ma = lambda i: mean(L[i - k + 1:i + 1], int(k * .9)) if i >= k - 1 else None
        m = ma(n - 1)
        if not m: continue
        off = round((L[-1] / m - 1) * 100, 1)
        if L[-1] < m:                                  # 目前在線下：找這次是哪天跌破的
            u = n - 1
            while u > 0 and L[u - 1] and ma(u - 1) and L[u - 1] < ma(u - 1): u -= 1
            if n - u <= 10 and test(u):
                best = [k, 1 if u == n - 1 else 2, n - u, round(m, 2), off]
                if win: return best
        elif test(n):                      # 守著：往回數到上一次連續 2 天收在線下為止
            d = i = 0; run = 0
            for i in range(n - 1, k, -1):
                mi = ma(i)
                if not L[i] or not mi: break
                run = run + 1 if L[i] < mi else 0
                if run == 2: d -= 1; break
                d += 1
            return [k, 0, d, round(m, 2), off]
    return best


NAMES = {20: "月線", 60: "季線", 120: "半年線", 240: "年線"}


def touches(L, M, side, band):
    """靠近均線之後守住幾次、穿過幾次。side 1＝從上方回測（支撐）、-1＝從下方挑戰（壓力）。"""
    H = B = i = 0; st = away = False; n = len(L)
    g = [((a / m - 1) * side if a and m else None) for a, m in zip(L, M)]
    while i < n:
        x = g[i]
        if x is None: st = away = False; i += 1; continue
        if not st:
            if x >= 2 * band: away = True
            elif x <= .6 * band and away and x > -3 * band: st, away = True, False
        if st:
            if x >= 2 * band: H += 1; st, away = False, True
            elif x < -.6 * band and i + 1 < n and g[i + 1] is not None and g[i + 1] < -.6 * band: B += 1; st = False; i += 1
        i += 1
    return H, B


def sup_res(L):
    """最近的支撐和壓力：從月／季／半年／年線和水平轉折價位裡，挑 15% 以內、過去一年最常擋住股價的一條（均線優先）。
    回傳 [支撐, 壓力]，每個是 [名稱, 價位, 離現價%, 守住次數, 總次數]，沒有明顯的就是 None。"""
    z = L[-1]; R = [a / b - 1 for a, b in zip(L[-60:], L[-61:-1]) if a and b]
    if not z or len(R) < 40: return [None, None]
    av = sum(R) / len(R); band = max(.015, 1.5 * (sum((r - av) ** 2 for r in R) / len(R)) ** .5)
    C = []
    for k, nm in NAMES.items():
        M = [mean(L[max(0, i - k + 1):i + 1], int(k * .9)) for i in range(max(0, len(L) - 250), len(L))]
        if not M[-1]: continue
        side = 1 if z >= M[-1] else -1; h, b = touches(L[-len(M):], M, side, band)
        if h >= 2 and h >= b: C.append((side, nm, M[-1], h, h + b))
    Y = L[-250:]; pt = sorted(Y[i] for i in range(5, len(Y) - 5) if all(Y[i - 5:i + 6]) and Y[i] in (max(Y[i - 5:i + 6]), min(Y[i - 5:i + 6])))
    grp = []
    for v in pt:
        if grp and v / grp[-1][0] - 1 <= 1.3 * band: grp[-1].append(v)
        else: grp.append([v])
    for g in grp:
        if len(g) >= 3: C.append((1 if z >= sum(g) / len(g) else -1, "水平價位", sum(g) / len(g), len(g), 0))
    out = []
    for side in (1, -1):
        c = [x for x in C if x[0] == side and .005 < abs(x[2] / z - 1) <= .15]
        b = max(c, key=lambda x: (x[4] > 0, x[3], -abs(x[2] / z - 1)), default=None)
        out.append(b and [b[1], round(b[2], 1 if b[2] >= 100 else 2), round((b[2] / z - 1) * 100, 1), b[3], b[4]])
    return out


def jsobj(f):
    s = open(f, encoding="utf-8").read(); return json.loads(s[s.index("{"):s.rindex("}") + 1])


def group_marks(D):
    """每檔股票屬於哪些族群、族群今天的標記。和族群指數頁同一套（sector-index.js 的名單、sector-marks.js 的標記）。
    優先用概念股（主題）；沒有概念股才用細產業。回傳 {代號: [[族群, 標記], …]}，★ 排前面，最多 2 個。
    標記：3 大★新主流、2 小★主流、1 ○醞釀、w △轉強觀察、q ◇抗跌、0 沒有。標記不是今天的就整批當 0，不拿舊的充數。"""
    try:
        G = jsobj("sector-index.js")["g"]
    except Exception as e:
        print("[提醒] 週線大底：族群名單讀取失敗", e); return {}
    try:
        S = jsobj("sector-marks.js"); S = S if S["d"] == D else {}
    except Exception:
        S = {}
    if not S: print("[提醒] 週線大底：主流標記不是", D, "的，這次不標")
    def mk(k):
        c = S.get("g", {}).get(k, "0")[-1]
        if c in "23": return c
        if S.get("w", {}).get(k, "0")[-1] == "1": return "w"
        if c == "1": return c
        return "q" if S.get("q", {}).get(k, "0")[-1] == "1" else "0"
    out = {}
    for t in ("主題", "產業"):
        add = {}
        for k, g in G.items():
            if g.get("t") != t: continue
            for z in g["m"]:
                if z[0] not in out: add.setdefault(z[0], []).append([k, mk(k)])
        for c, L in add.items(): out[c] = sorted(L, key=lambda x: "32w1q0".index(x[1]))[:2]
    return out


def resilience(L, tw):
    """大盤大跌的日子撐不撐得住。L＝每日收盤（沒還原）、tw＝同日加權。條件和族群指數頁 ◆ 的股價部分相同（不看法人）：
    近 20 日加權跌 1% 以上的日子至少 3 天，七成以上贏加權、平均多贏 0.5% 以上，而且強弱線在 60 日新高的 2% 以內。
    回傳 [平均多贏幾 %, 贏幾天, 共幾天, 是否抗跌]；大跌日不到 3 天回傳 None。"""
    n = len(L)
    if n < 61 or any(not x for x in tw[-61:]) or not L[-1]: return None
    e = []
    for i in range(n - 20, n):
        m = tw[i] / tw[i - 1] - 1
        if m <= -.01 and L[i] and L[i - 1] and abs(L[i] / L[i - 1] - 1) <= .11: e.append(L[i] / L[i - 1] - 1 - m)
    if len(e) < 3: return None
    win, av = sum(x > 0 for x in e), sum(e) / len(e); rs = [a / b for a, b in zip(L[-60:], tw[-60:]) if a]
    return [round(av * 100, 1), win, len(e), int(win / len(e) >= .7 and av >= .005 and rs[-1] >= max(rs) * .98)]


def index_line(D):
    ix = json.load(open("data/index.json", encoding="utf-8"))["t"]; return [ix.get(d) for d in D]


def picks(d, D, C, val):
    """某一天的買點區名單，給篩選紀錄（pattern_log.py）用。val＝{代號: 成交值(億)}。回傳 {代號: 1 已轉強｜0 還沒轉強}"""
    j = D.index(d); DD = D[:j + 1]; we = week_ends(DD); out = {}
    for c, v in val.items():
        if not re.fullmatch(r"[1-9]\d{3}", c) or not v or v < MINVAL or c not in C or not C[c][j] or C[c][j] < MINPRICE: continue
        r = analyse(adjust(C[c][:j + 1]), we)
        if r and r["g"] == "b": out[c] = r["up"]
    return out


def market(D):
    """加權指數和季線、月線的距離（%）"""
    try:
        ix = json.load(open("data/index.json", encoding="utf-8"))["t"]; v = [ix[d] for d in sorted(ix) if d <= D and ix[d]]
        z = v[-1]; q = sum(v[-60:]) / 60; m = sum(v[-20:]) / 20
        return dict(z=round(z), q=round((z / q - 1) * 100, 1), m=round((z / m - 1) * 100, 1))
    except Exception as e:
        print("[提醒] 週線大底：大盤資料讀取失敗", e); return None


def build(TR, REV=None, CHIP=None):
    from longpx import load
    D, C = load((dt.date.fromisoformat(TR["d"]) - dt.timedelta(days=365 * 4)).isoformat())
    if TR["d"] in D: D = D[:D.index(TR["d"]) + 1]
    n = len(D); we = week_ends(D); we1 = week_ends(D[:-1]); rows = []; hb = {}; GP = group_marks(D[-1])
    try: tw = index_line(D)
    except Exception as e: tw = [None] * n; print("[提醒] 週線大底：加權資料讀取失敗，這次不標抗跌", e)
    for c, x in TR["v"].items():
        if not re.fullmatch(r"[1-9]\d{3}", c) or not x[0] or x[0] < MINVAL or not x[2] or x[2] < MINPRICE or c not in C: continue
        L = adjust(C[c][:n]); h = [habit_line(L[-260:])] + sup_res(L[-500:]); hb[c] = [x[4], x[2]] + h
        r = analyse(L, we)
        if not r: continue
        r.update(c=c, n=x[4], i=x[6], val=x[0], chg=x[5], rv=(REV or {}).get(c), ch=(CHIP or {}).get(c), hb=h)
        if r["g"] == "b":                    # 和前一個交易日比：1 今天新進買點區、2 本來就在、今天才轉強
            p = analyse(L[:-1], we1); r["nw"] = 1 if not p or p["g"] != "b" else 2 if r["up"] and not p["up"] else 0
        r["gp"] = GP.get(c, []); r["rs"] = resilience(C[c][:n], tw)
        if r["g"] != "f":                    # 已拉開的只列名字，不放走勢
            r["sp"] = [None if not L[i] else round(L[i], 1 if L[i] >= 100 else 2) for i in we[-(SHOW + 60):]]
        rows.append(r)
    rows.sort(key=lambda r: ("bwf".index(r["g"]), -r["up"], -r["bl"]))
    cnt = {g: sum(r["g"] == g for r in rows) for g in "bwf"}
    print(f"週線大底：買點區 {cnt['b']}、等拉回 {cnt['w']}、已拉開 {cnt['f']} 檔")
    v = [h[2] for h in hb.values() if h[2]]; print(f"支撐 {sum(bool(h[3]) for h in hb.values())} 檔、壓力 {sum(bool(h[4]) for h in hb.values())} 檔有明顯價位")
    print(f"慣性線：{len(hb)} 檔中，守著 {sum(h[1] == 0 for h in v)}、今天剛跌破 {sum(h[1] == 1 for h in v)}、跌破沒站回 {sum(h[1] == 2 for h in v)} 檔")
    fri = dt.date.fromisoformat(D[-1]).weekday() == 4
    return dict(d=D[-1], fri=int(fri), mk=market(D[-1]), rows=rows, hb=hb)


if __name__ == "__main__":
    import top100 as T
    o = build(T.jsvar(T.TRADE), T.load_rev(), T.load_chips())
    print(o["d"], o["mk"])
    for r in o["rows"]: print(r["g"], r["up"], {1: "新", 2: "轉"}.get(r.get("nw"), "　"), "抗跌" if r["rs"] and r["rs"][3] else "　　", r["gp"], r["rs"], r["c"], r["n"], "底", r["bl"], "週 離季線", r["bq"], "% 振幅", r["rg"], "% 成交", r["val"])
