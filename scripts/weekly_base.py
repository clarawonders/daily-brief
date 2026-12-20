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
    n = len(D); we = week_ends(D); rows = []
    for c, x in TR["v"].items():
        if not re.fullmatch(r"[1-9]\d{3}", c) or not x[0] or x[0] < MINVAL or not x[2] or x[2] < MINPRICE or c not in C: continue
        L = adjust(C[c][:n]); r = analyse(L, we)
        if not r: continue
        r.update(c=c, n=x[4], i=x[6], val=x[0], chg=x[5], rv=(REV or {}).get(c), ch=(CHIP or {}).get(c))
        if r["g"] != "f":                    # 已拉開的只列名字，不放走勢
            r["sp"] = [None if not L[i] else round(L[i], 1 if L[i] >= 100 else 2) for i in we[-(SHOW + 60):]]
        rows.append(r)
    rows.sort(key=lambda r: ("bwf".index(r["g"]), -r["up"], -r["bl"]))
    cnt = {g: sum(r["g"] == g for r in rows) for g in "bwf"}
    print(f"週線大底：買點區 {cnt['b']}、等拉回 {cnt['w']}、已拉開 {cnt['f']} 檔")
    fri = dt.date.fromisoformat(D[-1]).weekday() == 4
    return dict(d=D[-1], fri=int(fri), mk=market(D[-1]), rows=rows)


if __name__ == "__main__":
    import top100 as T
    o = build(T.jsvar(T.TRADE), T.load_rev(), T.load_chips())
    print(o["d"], o["mk"])
    for r in o["rows"]: print(r["g"], r["up"], r["c"], r["n"], "底", r["bl"], "週 離季線", r["bq"], "% 振幅", r["rg"], "% 成交", r["val"])
