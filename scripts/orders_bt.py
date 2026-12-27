#!/usr/bin/env python3
"""訂單能見度回測。標準在看到結果之前就訂好（2026-12-27 py 同意），不要看完結果再改。

訊號：合約負債約當 1 個月營收以上，年增為正，而且比營收年增高 10 個百分點以上（和 revenue.html「訂單」分頁相同）。
買進：申報期限後的隔一個交易日收盤（期限遇假日順延到下一個交易日）。持有 20／60／120 個交易日，以 60 日為主。
對照：同一季、同一份名單裡沒有訊號的公司。超額＝報酬減對照組中位數。
通過：60 日超額中位數 > 0，而且超過一半的季別為正；2019～2022、2023 以後兩段都成立；
      門檻 0.5／1／2 個月 × 差距 5／10／20 個百分點共 9 組，60 日超額中位數都 > 0。
另外看：訊號公司後面 1、2 季的營收年增有沒有比「同季、營收年增相近」的公司多加速（不配對的話，營收低的本來就容易反彈）。
第二組「訂單＋突破」（2026-12-27 看了漢唐的例子才加，和上面分開算，不影響上面的結果）：
  訊號：合約負債約當 1 個月營收以上、季增 20% 以上；申報期限後的隔一個交易日起 10 個交易日內（期限當天可能晚上才公布，不能用），收盤第一次創 60 日新高的那天買進。
  對照一：同一天起算，名單裡其他公司的中位數。對照二：同一季也在期限後 10 日內創 60 日新高、但沒有訂單訊號的公司（各自從突破日起算），
  看訂單有沒有比單純突破多賺。通過：至少 30 次，60 日對兩種對照的超額中位數都 > 0，而且超過一半的季別為正；兩段都成立；
  季增 10／20／30% × 期限後 5／10／20 日共 9 組，對兩種對照的 60 日超額中位數都 > 0。
限制：下市公司不在名單；財報用現在查得到的數字，可能含重編；股價除息沒還原，單日漲跌超過 10.6% 視為除權減資不計。
輸出：data/orders-bt.json（只有統計數字）"""
import bisect
import datetime as dt
import glob
import gzip
import json
import os
import sys
from statistics import median

from orders import CACHE, R, TODAY, back, codes, deadline, dump, due, feat, jload, meta

H = (20, 60, 120)
MIN_N = 3                                           # 一季至少 3 家有訊號才算一季


def prices(L):
    day = {}
    for f in sorted(glob.glob(f"{R}/data/hist/px-*.json.gz")):
        if int(f[-12:-8]) < 2019:
            continue
        y = json.load(gzip.open(f, "rt", encoding="utf-8"))
        for j, d in enumerate(y["dates"]):
            day[d] = {c: y["c"][c][j] for c in L if c in y["c"] and y["c"][c][j]}
    P = jload(f"{R}/data/prices.json")
    for j, d in enumerate(P["dates"]):
        if d not in day:
            day[d] = {c: P["c"][c][j] for c in L if c in P["c"] and j < len(P["c"][c]) and P["c"][c][j]}
    D = sorted(day)
    A = {}
    for c in L:                                     # 還原指數；沒成交沿用前一天
        a, last, v = [], None, 1.0
        for d in D:
            p = day[d].get(c)
            if p:
                if last and abs(p / last - 1) < .106:
                    v *= p / last
                last = p
            a.append(v if last else None)
        A[c] = a
    return D, A


def entry(D, k):
    i = bisect.bisect_left(D, deadline(k).isoformat())   # 期限當天，遇假日順延
    return i + 1


def run(F, D, A, mo=1.0, gap=10.0):
    """每一季的訊號、對照報酬 → {持有天數: [(季, 訊號家數, 對照家數, 該季超額中位數, [各檔超額], [各檔報酬], 對照中位數)]}"""
    out = {h: [] for h in H}
    for k, X in sorted(F.items()):
        i = entry(D, k)
        for h in H:
            if i + h >= len(D):
                continue
            s, z = [], []
            for c, f in X.items():
                a = A[c]
                if a[i] is None or a[max(0, i - 5)] is None:       # 還沒上市
                    continue
                on = f["mo"] is not None and f["gap"] is not None and f["mo"] >= mo and f["gap"] >= gap and f["cy"] > 0
                (s if on else z).append((a[i + h] / a[i] - 1) * 100)
            if len(s) >= MIN_N and len(z) >= MIN_N:
                m = median(z)
                out[h].append((k, len(s), len(z), median(s) - m, [x - m for x in s], s, m))
    return out


def stat(rows):
    if not rows:
        return None
    e = [x for r in rows for x in r[4]]
    s = [x for r in rows for x in r[5]]
    return dict(quarters=len(rows), n=len(e), ex=round(median(e), 2), qwin=round(sum(r[3] > 0 for r in rows) / len(rows) * 100),
                win=round(sum(x > 0 for x in e) / len(e) * 100), ret=round(median(s), 2), base=round(median(r[6] for r in rows), 2))


def breakout(a, i, w):
    """從第 i 天起 w 個交易日內，第一次收盤高於前 60 日最高收盤的那天；前 60 日要有股價"""
    for j in range(i, min(i + w, len(a))):
        p = a[j - 60:j] if j >= 60 else [None]
        if a[j] is not None and None not in p and a[j] > max(p) * 1.0001:
            return j
    return None


def run2(F, D, A, cq=20.0, w=10):
    """訂單＋突破。回傳 {持有天數: [(季, 代號, 買進日, 報酬, 對全體超額, 對單純突破超額或 None)]}"""
    out = {h: [] for h in H}
    for k, X in sorted(F.items()):
        i = entry(D, k)
        if i >= len(D):
            continue
        B = {c: breakout(A[c], i, w) for c in X}
        on = {c for c, f in X.items() if B[c] is not None and f["mo"] is not None and f["mo"] >= 1 and f["cq"] is not None and f["cq"] >= cq}
        for h in H:
            ret = lambda c, j: (A[c][j + h] / A[c][j] - 1) * 100
            pure = [ret(c, j) for c, j in B.items() if j is not None and c not in on and j + h < len(D)]
            for c in sorted(on):
                j = B[c]
                if j + h >= len(D):
                    continue
                z = [ret(x, j) for x in X if x not in on and A[x][j] is not None]
                if len(z) >= MIN_N:
                    out[h].append((k, c, D[j], ret(c, j), ret(c, j) - median(z), ret(c, j) - median(pure) if len(pure) >= MIN_N else None))
    return out


def stat2(rows):
    if not rows:
        return None
    o = dict(n=len(rows), firms=len({r[1] for r in rows}), ret=round(median(r[3] for r in rows), 2), up50=round(sum(r[3] >= 50 for r in rows) / len(rows) * 100),
             loss=round(sum(r[3] < 0 for r in rows) / len(rows) * 100))
    for n, i in (("all", 4), ("brk", 5)):
        e = [r for r in rows if r[i] is not None]
        q = {}
        for r in e:
            q.setdefault(r[0], []).append(r[i])
        o[n] = dict(n=len(e), ex=round(median(r[i] for r in e), 2), quarters=len(q), qwin=round(sum(median(v) > 0 for v in q.values()) / len(q) * 100)) if e else None
    return o


def second(F, D, A):
    M = run2(F, D, A)
    main_ = {str(h): stat2(M[h]) for h in H}
    half = {n: stat2([r for r in M[60] if t(r[0])]) for n, t in (("2019-2022", lambda k: k < "23Q1"), ("2023-", lambda k: k >= "23Q1"))}
    grid = {f"{g:.0f}/{w}": stat2(run2(F, D, A, g, w)[60]) for g in (10.0, 20.0, 30.0) for w in (5, 10, 20)}
    pos = lambda s, q: bool(s and all(s[n] and s[n]["ex"] > 0 and (not q or s[n]["qwin"] > 50) for n in ("all", "brk")))
    T = {"次數": bool(main_["60"] and main_["60"]["n"] >= 30), "主要": pos(main_["60"], 1), "兩段": all(pos(s, 1) for s in half.values()), "換門檻": all(pos(s, 0) for s in grid.values())}
    print("第二組：訂單季增 20% 以上＋期限後 10 日內創 60 日新高")
    f = lambda x: "無對照" if not x else f"{x['ex']:+.2f}%（{x['quarters']} 季贏 {x['qwin']}%）"
    for t, s in [(f"持有 {h} 日", main_[str(h)]) for h in H] + [(f"60 日 {n}", s) for n, s in half.items()] + [(f"60 日 季增/天數 {n}", s) for n, s in grid.items()]:
        print(f"  {t}：" + ("沒有訊號" if not s else f"{s['n']} 次 {s['firms']} 家，報酬中位數 {s['ret']:+.1f}%，賠錢 {s['loss']}%；比全體 {f(s['all'])}，比單純突破 {f(s['brk'])}"))
    print("結果：", "通過" if all(T.values()) else "沒通過", T)
    return dict(main=main_, half=half, grid=grid, test=T, ok=all(T.values()), last=[[r[0], r[1], r[2], round(r[3], 1)] for r in M[60]][-60:])


def accel(F):
    """營收加速：之後第 1、2 季的營收年增減現在的，和同季營收年增最接近的 5 家沒訊號公司比"""
    o = {}
    for n in (1, 2):
        e = []
        for k, X in F.items():
            N = F.get(back(k, -n), {})
            z, s = [], []
            for c, f in X.items():
                if f["ry"] is None or f["mo"] is None or f["gap"] is None or c not in N or N[c]["ry"] is None:
                    continue
                on = f["mo"] >= 1 and f["gap"] >= 10 and f["cy"] > 0
                (s if on else z).append((f["ry"], N[c]["ry"] - f["ry"]))
            if len(z) >= 5:
                e += [d - median(q[1] for q in sorted(z, key=lambda q: abs(q[0] - r))[:5]) for r, d in s]
        o[str(n)] = dict(n=len(e), diff=round(median(e), 1), win=round(sum(x > 0 for x in e) / len(e) * 100)) if e else None
    return o


def main():
    C = jload(CACHE)
    if not C:
        sys.exit("沒有快取資料，先跑 orders.py")
    L = [c for c in codes(meta()[0])[1] if C.get(c, {}).get("q")]
    D, A = prices(L)
    print(f"公司 {len(L)} 家，股價 {D[0]}～{D[-1]}，共 {len(D)} 天", flush=True)
    ks, k = [], due()
    while k >= "19Q1":
        ks.append(k)
        k = back(k)
    F = {k: {c: feat(C[c]["q"], k) for c in L if k in C[c]["q"]} for k in ks}
    B = run(F, D, A)
    main_ = {str(h): stat(B[h]) for h in H}
    half = {n: stat([r for r in B[60] if t(r[0])]) for n, t in (("2019-2022", lambda k: k < "23Q1"), ("2023-", lambda k: k >= "23Q1"))}
    grid = {f"{m}/{g}": stat(run(F, D, A, m, g)[60]) for m in (.5, 1.0, 2.0) for g in (5.0, 10.0, 20.0)}
    good = lambda s: bool(s and s["ex"] > 0 and s["qwin"] > 50)
    T = {"主要": good(main_["60"]), "兩段": all(good(s) for s in half.values()), "換門檻": all(s and s["ex"] > 0 for s in grid.values())}
    o = dict(d=TODAY.isoformat(), firms=len(L), main=main_, half=half, grid=grid, accel=accel(F), test=T, ok=all(T.values()),
             q=[[r[0], r[1], r[2], round(r[3], 1)] for r in B[60]])
    ln = lambda t, s: print(f"  {t}：" + ("樣本不足" if not s else f"{s['quarters']} 季 {s['n']} 次，超額中位數 {s['ex']:+.2f}%，贏的季別 {s['qwin']}%，贏的次數 {s['win']}%（訊號 {s['ret']:+.1f}%、對照 {s['base']:+.1f}%）"))
    for h in H:
        ln(f"持有 {h} 日", main_[str(h)])
    for n, s in half.items():
        ln(f"60 日 {n}", s)
    for n, s in grid.items():
        ln(f"60 日 門檻（月/差距）{n}", s)
    print("  營收加速：", o["accel"])
    print("結果：", "通過" if o["ok"] else "沒通過", T)
    o["b"] = second(F, D, A)
    dump(f"{R}/data/orders-bt.json", o)


if __name__ == "__main__":
    main()
