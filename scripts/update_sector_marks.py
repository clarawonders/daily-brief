#!/usr/bin/env python3
"""族群指數圖上的主流標記（sector-marks.js）。每天收盤後重算一次（約 30 秒）。

每個族群、每個交易日，在「同一種分類」（類股／細產業／概念股）裡比：
  ・創一年新高家數比例 排前 5（且 ≥2%、至少 2 檔）
  ・近 20 日族群漲幅 排前 5
標記：'1' 淡點＝只有創高前 5；'2' 小★＝兩者同時；'3' 大★＝兩者同時，且前 60 個交易日都沒有★（新主流浮現）
另有 △ 轉強觀察（欄位 w，從 dates 第 w0 天起）：近 5 日漲幅排前 3＋強弱線（族群÷加權）創 20 日新高＋六成以上成分股近 5 日上漲，且當天沒亮★。
另有 ◇ 抗跌觀察（欄位 q、qm，同樣從 w0 起）：大盤回檔時，強弱線仍在 60 日新高的族群，見 3c。
回測（2022–2026，類股）：亮★的每一天，之後 20 日比同類中位數平均多 1.5%、勝率 59%；只看大★第一天是 +0.3%、45%。
資料：data/long/px-YYYY.json.gz ＋ data/prices.json（scripts/longpx.py），族群成員用 sector-index.js 的現在名單。
"""
import json, os, re, sys, time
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

# 3c. ◇ 抗跌觀察：大盤在回檔（收盤離 60 日高 5% 以上且在月線下），但族群
#   ・強弱線（族群÷加權）在 60 日新高的 0.5% 以內
#   ・近 10 日內加權跌 1% 以上的日子（至少 2 天），平均跌得比加權少
#   ・六成以上成分股近 20 日贏過加權
#   ・近 20 日沒亮過 ★（亮了就歸主流雷達）
# 回測（2022/5～2026/11，概念股 166 次）：20 日內亮 ★ 11%，同一天其他族群 3%；但之後 20 日平均比加權 -0.2%。是觀察名單，不是買點。
# 概念股名單是現在整理的，成績會偏高。
QH, QN = 60, 10
tw = [TW.get(d) for d in D]
Q = {k: bytearray(b"0" * N) for k in GRP}
QD = {}                                  # 那天算進「大盤跌」的日子
for t in range(W0, N):
    if t < QH or any(not x for x in tw[t - QH:t + 1]):
        continue
    if tw[t] / max(tw[t - QH + 1:t + 1]) > .95 or tw[t] > sum(tw[t - 19:t + 1]) / 20:
        continue
    dn = [i for i in range(t - QN + 1, t + 1) if tw[i] / tw[i - 1] - 1 <= -.01]
    if len(dn) < 2:
        continue
    QD[t] = dn
    tr20 = tw[t] / tw[t - 20]
    for k in GRP:
        if any(c in b"23" for c in MK[k][t - 20:t + 1]):
            continue
        rs = [IX[k][i] / tw[i] for i in range(t - QH + 1, t + 1)]
        if rs[-1] < max(rs) * .995:
            continue
        if sum(IX[k][i] / IX[k][i - 1] - tw[i] / tw[i - 1] for i in dn) <= 0:
            continue
        ch = [C[c][t] / C[c][t - 20] for c in GRP[k] if C[c][t] and C[c][t - 20]]
        if ch and sum(x > tr20 for x in ch) / len(ch) >= .6:
            Q[k][t] = ord("1")
# 近 20 日亮過 ◇ 的族群：最後亮的那天，成分股在大盤跌的日子平均比加權多幾 %（只留贏的）
QM = {}
for k in GRP:
    j = Q[k].rfind(b"1")
    if j < N - 20:
        continue
    m = []
    for c in GRP[k]:
        e = [x - (tw[i] / tw[i - 1] - 1) for i in QD[j] if (x := rr(c, i)) is not None]
        if len(e) == len(QD[j]) and sum(e) > 0:
            m.append([c, round(sum(e) / len(e) * 100, 1)])
    g = sum(IX[k][i] / IX[k][i - 1] - tw[i] / tw[i - 1] for i in QD[j]) / len(QD[j]) * 100
    QM[k] = [round(g, 1), len(QD[j]), sorted(m, key=lambda z: -z[1])[:6], len(m), len(GRP[k])]

# 3d. ◆ 抗跌＋法人買的個股（全市場四碼股票，收盤 10 元以上）。大盤同 3c 在回檔時才看：
#   ・近 20 日加權跌 1% 以上的日子（至少 3 天），七成以上贏加權、平均多贏 0.5% 以上
#   ・強弱線（股價÷加權）在 60 日新高的 2% 以內；近 20 日漲幅不到 15%（還沒噴）
#   ・外資＋投信近 10 日買超 7 天以上，合計 0.3 億以上
# 回測（法人資料只有 2026/7～11，254 次）：之後 20 日和全體平均差不多（-0.2%），是觀察名單。抗跌但法人賣超的明顯較差（-2.9%，86 次）。
SQN = 40
SQ, SI2 = {}, {}
try:
    CH = json.load(open(f"{R}/data/chip-history.json", encoding="utf8"))
    NM2 = dict(re.findall(r'"c":"(\d{4})","n":"([^"]+)"', open(f"{R}/revenue-data.js", encoding="utf8").read()))
    NM2.update({c: n for c, n in NAME.items() if n != c})
    days = {}
    for t in range(N - SQN, N):
        if any(not x for x in tw[t - QH:t + 1]) or tw[t] / max(tw[t - QH + 1:t + 1]) > .95 or tw[t] > sum(tw[t - 19:t + 1]) / 20:
            continue
        dn = [i for i in range(t - 19, t + 1) if tw[i] / tw[i - 1] - 1 <= -.01]
        if len(dn) >= 3 and all(D[i] in CH for i in range(t - 9, t + 1)):
            days[t] = dn
    for c, a in C.items():
        if len(c) != 4 or not c.isdigit() or c[0] == "0":
            continue
        f = bytearray(b"0" * SQN); inf = None
        for t, dn in days.items():
            if not a[t] or a[t] < 10 or not a[t - 20] or a[t] / a[t - 20] >= 1.15:
                continue
            e = [x - (tw[i] / tw[i - 1] - 1) for i in dn if (x := rr(c, i)) is not None]
            if len(e) < 3 or sum(x > 0 for x in e) / len(e) < .7 or sum(e) / len(e) < .005:
                continue
            rs = [a[i] / tw[i] for i in range(t - QH + 1, t + 1) if a[i]]
            if rs[-1] < max(rs) * .98:
                continue
            nb = [((CH[D[i]].get(c) or [0, 0])[0] or 0) + ((CH[D[i]].get(c) or [0, 0])[1] or 0) for i in range(t - 9, t + 1)]
            v = sum(n * (a[i] or 0) for n, i in zip(nb, range(t - 9, t + 1))) / 1e8
            if sum(n > 0 for n in nb) < 7 or v < .3:
                continue
            f[t - N + SQN] = ord("1"); inf = [round(sum(e) / len(e) * 100, 1), sum(n > 0 for n in nb), round(v, 1)]
        if inf:
            j = N - SQN + f.find(b"1")
            SQ[c] = f.decode()
            SI2[c] = [NM2.get(c, c), *inf, round((a[-1] / a[j] - 1) * 100, 1) if a[-1] else None]
    print(f"◆ 抗跌＋法人買：近 {SQN} 日 {len(SQ)} 檔", flush=True)
except Exception as e:                    # 法人資料有問題時，不影響 ★ 標記
    print("◆ 個股抗跌略過：", e, flush=True)

# 3e. 題材：近 14 天站內速覽、風向雲、文字雲、公告提到的族群和個股（scripts/theme_news.py）
#   個股「有題材」＝自己有非偏空的消息，或所屬概念股有標偏多的消息
TN = {"g": {}, "c": {}}
try:
    import theme_news
    TH = {k for k in GRP if SI["g"][k]["t"] == "主題"}
    act = [c for c in SQ if "1" in SQ[c][-5:]]
    TN = theme_news.build(D[-1], TH, {c: SI2[c][0] for c in act})
    IN = {}
    for k in TH:
        for c in GRP[k]:
            IN.setdefault(c, []).append(k)
    TN["y"] = [c for c in act if any(z[2] >= 0 for z in TN["c"].get(c, [])) or any(z[2] > 0 for k in IN.get(c, []) for z in TN["g"].get(k, []))]
    print(f"題材：{len(act)} 檔裡有 {len(TN['y'])} 檔", flush=True)
    # 每天記下當天亮 ◆ 的股票和有沒有題材，累積夠了再驗證（data/intraday 會整個被 daily-trade.yml 提交）
    lp = f"{R}/data/intraday/qd-log.json"
    try:
        LG2 = json.load(open(lp, encoding="utf8"))
    except Exception:
        LG2 = {}
    LG2[D[-1]] = {c: int(c in TN["y"]) for c in act if SQ[c][-1] == "1"}
    json.dump(LG2, open(lp, "w", encoding="utf8"), separators=(",", ":"))
except Exception as e:
    print("題材略過：", e, flush=True)

# 3f. t5＝最後一天「近 20 日漲幅」同類別前 5 名（2026-12-27）：頁面用來判斷「主流延續」的放寬版——
#   今天沒亮 ★，但近 5 天亮過、20 日漲幅還在前 5，也算主流延續（sector.html 的 mState()、live.html 的 MST）。
#   回測（2022～2026，概念股，之後 20 日贏同類中位數）：當天亮★ +5.7 點／63%；這種 +5.2 點／61%；其他亮過但沒亮的 +3.1 點／57%。
T5 = []
for ty in TY:
    ks = [k for k in GRP if SI["g"][k]["t"] == ty]
    if len(ks) >= 4:
        T5 += sorted(ks, key=lambda k: -(IX[k][-1] / IX[k][-21]))[:TOP]

out = {"d": D[-1], "t5": T5, "dates": D[start:], "g": {k: MK[k][start:].decode() for k in GRP},
       "h": {k: v for k, v in H.items() if v}, "w0": W0 - start, "w": {k: W[k][W0:].decode() for k in GRP},
       "q": {k: Q[k][W0:].decode() for k in GRP if b"1" in Q[k]}, "qm": QM, "sq": SQ, "si": SI2, "tn": TN, "nm": {c: NAME.get(c, c) for c in codes},
       "note": "1=只有創高前5（醞釀中） 2=創高＋漲幅同時前5 3=近60日第一次（新主流浮現）；創高至少2檔；w=△轉強觀察；q=◇抗跌觀察"}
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
