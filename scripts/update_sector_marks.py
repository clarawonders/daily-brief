#!/usr/bin/env python3
"""族群指數圖上的主流標記（sector-marks.js）。每天收盤後重算一次（約 30 秒）。

每個族群、每個交易日，在「同一種分類」（類股／細產業／概念股）裡比：
  ・創一年新高家數比例 排前 5（且 ≥2%、至少 2 檔）
  ・近 20 日族群漲幅 排前 5
標記：'1' 淡點＝只有創高前 5；'2' 小★＝兩者同時；'3' 大★＝兩者同時，且前 60 個交易日都沒有★（新主流浮現）
另有 △ 轉強觀察（欄位 w，從 dates 第 w0 天起）：近 5 日漲幅排前 3＋強弱線（族群÷加權）創 20 日新高＋六成以上成分股近 5 日上漲，且當天沒亮★。
回測（2022–2026，類股）：亮★的每一天，之後 20 日比同類中位數平均多 1.5%、勝率 59%；只看大★第一天是 +0.3%、45%。
資料：data/long/px-YYYY.json.gz ＋ data/prices.json（scripts/longpx.py），族群成員用 sector-index.js 的現在名單。
"""
import json, os, sys, time
from collections import deque
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from longpx import load, R

WIN, MINW, TOP, THR, QUIET = 250, 200, 5, 2.0, 60   # TOP：2026-12-22 由 3 放寬到 5（回測：第 4～5 名和前 3 名差不多）
WTOP = 3                                # △ 轉強觀察仍看近 5 日漲幅前 3
MN = 2                                  # 創一年新高至少幾檔才算

t0 = time.time()
D, C = load()
N = len(D)
s = open(f"{R}/sector-index.js", encoding="utf8").read()
SI = json.loads(s[s.index("{"):s.rindex("}") + 1])
TY = ("大類", "產業", "主題")
GRP = {k: [z[0] for z in g["m"] if z[0] in C] for k, g in SI["g"].items() if g.get("t") in TY}
GRP = {k: v for k, v in GRP.items() if len(v) >= 3}
NAME = {z[0]: z[1] for g in SI["g"].values() for z in g.get("m", [])}
print(f"交易日 {N} 天（{D[0]}～{D[-1]}），族群 {len(GRP)} 個", flush=True)

# 1. 每檔股票是否創一年新高（滑動最大值）
codes = sorted({c for v in GRP.values() for c in v})
NH = {}
for c in codes:
    a = C[c]; f = bytearray(N); dq = deque(); cnt = deque()
    valid = 0
    for t in range(N):
        v = a[t]
        while dq and dq[0][0] <= t - WIN:
            dq.popleft()
        if v:
            while dq and dq[-1][1] <= v:
                dq.pop()
            dq.append((t, v))
        cnt.append(1 if v else 0); valid += cnt[-1]
        if len(cnt) > WIN:
            valid -= cnt.popleft()
        if v and t >= WIN - 1 and valid >= MINW and dq[0][1] <= v:
            f[t] = 1
    NH[c] = f
print(f"創高旗標完成（{time.time() - t0:.0f} 秒）", flush=True)


# 2. 族群等權指數（單日 ±11%）
def rr(c, t):
    x, y = C[c][t - 1], C[c][t]
    if not x or not y:
        return None
    r = y / x - 1
    return max(-.11, min(.11, r)) if -.7 < r < 3 else None


IX = {}
for k, cs in GRP.items():
    lv, o = 100.0, [100.0]
    for t in range(1, N):
        rs = [r for r in (rr(c, t) for c in cs) if r is not None]
        lv *= 1 + (sum(rs) / len(rs) if rs else 0)
        o.append(lv)
    IX[k] = o

# 3. 標記
MK = {k: bytearray(b"0" * N) for k in GRP}
H = {k: {} for k in GRP}
start = WIN + 20
for ty in TY:
    ks = [k for k in GRP if SI["g"][k]["t"] == ty]
    if len(ks) < 4:
        continue
    for t in range(start, N):
        cn = {k: sum(NH[c][t] for c in GRP[k]) for k in ks}
        sh = {k: cn[k] / len(GRP[k]) * 100 for k in ks}
        nh = {k for k in sorted((k for k in ks if cn[k] >= MN), key=lambda k: -sh[k])[:TOP] if sh[k] >= THR}
        rs = set(sorted(ks, key=lambda k: -(IX[k][t] / IX[k][t - 20]))[:TOP])
        for k in nh:
            star = k in rs
            if star:
                prev = MK[k][max(0, t - QUIET):t]
                MK[k][t] = ord("3") if (b"2" not in prev and b"3" not in prev) else ord("2")
            else:
                MK[k][t] = ord("1")
            if MK[k][t] != ord("2") or t >= N - 60:      # 小★只留最近 60 天的名單（省空間）
                H[k][t - start] = " ".join(c for c in GRP[k] if NH[c][t])

# 3b. △ 轉強觀察（只算有加權資料的近 250 日）
TW = json.load(open(f"{R}/data/index.json", encoding="utf8"))["t"]
W0 = max(start, N - 260)
W = {k: bytearray(b"0" * N) for k in GRP}
for ty in TY:
    ks = [k for k in GRP if SI["g"][k]["t"] == ty]
    if len(ks) < 4:
        continue
    for t in range(W0, N):
        if any(not TW.get(D[i]) for i in range(t - 19, t + 1)):
            continue
        for k in sorted(ks, key=lambda k: -(IX[k][t] / IX[k][t - 5]))[:WTOP]:
            if MK[k][t] in b"23":
                continue
            rs = [IX[k][i] / TW[D[i]] for i in range(t - 19, t + 1)]
            ch = [C[c][t] / C[c][t - 5] - 1 for c in GRP[k] if C[c][t] and C[c][t - 5]]
            if rs[-1] >= max(rs) and ch and sum(x > 0 for x in ch) / len(ch) >= .6:
                W[k][t] = ord("1")

out = {"d": D[-1], "dates": D[start:], "g": {k: MK[k][start:].decode() for k in GRP},
       "h": {k: v for k, v in H.items() if v}, "w0": W0 - start, "w": {k: W[k][W0:].decode() for k in GRP}, "nm": {c: NAME.get(c, c) for c in codes},
       "note": "1=只有創高前5（醞釀中） 2=創高＋漲幅同時前5 3=近60日第一次（新主流浮現）；創高至少2檔；w=△轉強觀察"}
txt = "window.SM=" + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n"
open(f"{R}/sector-marks.js", "w", encoding="utf8").write(txt)

# 4. 盤中暫估用的小檔 live-mainstream.js（戰情室／族群頁盤中算 ★）：
#    明天的價格 ≥ 前 249 日最高（且有效天數夠）＝創一年新高；族群 20 日漲幅＝r ×（1＋今日成員平均漲跌）
LC, LY = [], []
for c in codes:
    a = C[c]; w = [x for x in a[N - (WIN - 1):] if x]
    if len(w) >= MINW - 1:
        LC.append(c); LY.append(max(w))
IXC = {c: i for i, c in enumerate(LC)}
LG = {}
for k, cs in GRP.items():
    LG[k] = {"t": SI["g"][k]["t"], "m": [c for c in cs], "r": round(IX[k][N - 1] / IX[k][N - 20], 5),
             "q": int(b"2" in MK[k][N - (QUIET - 1):] or b"3" in MK[k][N - (QUIET - 1):])}
lv = {"d": D[-1], "c": LC, "y": LY, "g": LG, "nm": {c: NAME.get(c, c) for c in codes}, "top": TOP, "thr": THR, "mn": MN}
open(f"{R}/live-mainstream.js", "w", encoding="utf8").write("window.SML=" + json.dumps(lv, ensure_ascii=False, separators=(",", ":")) + ";\n")
print(f"live-mainstream.js {os.path.getsize(f'{R}/live-mainstream.js') / 1024:.0f} KB", flush=True)
big = sum(v.count("3") for v in out["g"].values())
print(f"完成：sector-marks.js {len(txt) / 1024:.0f} KB，{len(out['dates'])} 天，新主流大★ {big} 次（{time.time() - t0:.0f} 秒）", flush=True)
