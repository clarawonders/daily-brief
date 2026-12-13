#!/usr/bin/env python3
"""族群指數：把每個族群的成員股做成等權重指數（起點 100），輸出 sector-index.js。
資料來源：data/prices.json（收盤價）、data/index.json（加權、櫃買）、revenue-data.js（證交所產業別）、groups.json（自訂主題族群）。
算法：每天取成員「當日報酬」的平均（單檔報酬限制在 ±11% 以內，避免除息缺口與極端值扭曲），再連乘成指數。價格未還原權值，除息日會有輕微低估。"""
import json, re, sys, os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = json.load(open(f"{R}/data/prices.json", encoding="utf8"))
IX = json.load(open(f"{R}/data/index.json", encoding="utf8"))
G = json.load(open(f"{R}/groups.json", encoding="utf8"))
s = open(f"{R}/revenue-data.js", encoding="utf8").read()
D, _ = json.JSONDecoder().raw_decode(s[s.index("const D=") + 8:])
dates, C = P["dates"], P["c"]
try:
    _t = open(f"{R}/revenue-trade.js", encoding="utf8").read()
    TR = json.loads(_t[_t.index("=") + 1:].strip().rstrip(";"))
    TV = {c: v[0] for c, v in TR["v"].items()}
    TVD, TVT = TR["d"], sum(TV.values())
except Exception as e:
    print("成交值讀取失敗：", e); TV, TVD, TVT = {}, None, 0
name = {x["c"]: x["n"] for x in D["all"]}
name.update(G.get("names", {}))
ind = {}
for x in D["all"]:
    k = x["i"].split("（")[0]
    ind.setdefault(k, []).append(x["c"])
BIG = {
 "半導體": ["半導體業"],
 "電子零組件（PCB・被動・連接器等）": ["電子零組件業"],
 "電腦及週邊／伺服器": ["電腦及週邊設備業"],
 "通信網路": ["通信網路業"],
 "光電／面板": ["光電業"],
 "其他電子／電子通路": ["其他電子業", "電子通路業"],
 "軟體／數位雲端": ["資訊服務業", "數位雲端"],
 "生技醫療": ["生技醫療業"],
 "綠能／油電燃氣": ["綠能環保", "油電燃氣業"],
 "塑膠／塑化": ["塑膠工業"],
 "原物料（鋼鐵・化工・水泥等）": ["鋼鐵工業", "化學工業", "水泥工業", "造紙工業", "玻璃陶瓷", "橡膠工業"],
 "紡織": ["紡織纖維"],
 "機電／自動化": ["電機機械", "電器電纜"],
 "汽車": ["汽車工業"],
 "營建／建材": ["建材營造"],
 "金融": ["金融保險業"],
 "航運": ["航運業"],
 "消費民生（食品・居家・貿易百貨・文創）": ["食品工業", "居家生活", "貿易百貨", "運動休閒", "文化創意業", "農業科技"],
 "觀光餐旅／休閒": ["觀光餐旅"],
}
MIN_N = 5
groups = {}
for bk, inds in BIG.items():
    cs = []
    for i in inds:
        cs += ind.get(i, [])
    cs = list(dict.fromkeys(cs))
    if len(cs) >= 2:
        groups[bk] = {"t": "大類", "codes": cs}
for k, v in ind.items():
    if len(v) >= MIN_N and k != "其他":
        groups[k] = {"t": "產業", "codes": v}
for k, v in G["themes"].items():
    v = [c for c in v if c in C]
    if len(v) >= 2:
        groups[k] = {"t": "主題", "codes": v}
def series(codes):
    out, lv = [100.0], 100.0
    for i in range(1, len(dates)):
        rs = []
        for c in codes:
            a, b = C[c][i - 1], C[c][i]
            if a and b and a > 0:
                r = b / a - 1
                rs.append(max(-0.11, min(0.11, r)))
        lv *= 1 + (sum(rs) / len(rs) if rs else 0)
        out.append(round(lv, 2))
    return out
def tw():
    t = IX["t"]; base = None; out = []
    for d in dates:
        v = t.get(d)
        if v is None: v = out[-1][1] if out else None
        out.append((d, v))
    base = next(v for _, v in out if v)
    return [round((v or base) / base * 100, 2) for _, v in out]
res = {"dates": dates, "tw": tw(), "g": {}, "tvd": TVD, "tvt": round(TVT, 1)}
for k, g in groups.items():
    def rr(c, n):
        a = C[c]
        return round((a[-1] / a[-1 - n] - 1) * 100, 1) if a[-1] and a[-1 - n] else None
    mem = [[c, name.get(c, c), rr(c, 20), rr(c, 60), TV.get(c)] for c in g["codes"] if C[c][-1]]
    mem.sort(key=lambda z: -(z[2] if z[2] is not None else -999))
    res["g"][k] = {"t": g["t"], "n": len(g["codes"]), "x": series(g["codes"]), "m": mem, "tv": round(sum(TV.get(c, 0) for c in g["codes"]), 1)}
    if k in G.get("parent", {}) and G["parent"][k] in groups:
        res["g"][k]["p"] = G["parent"][k]
# ── 創新高家數：近 5 個交易日，每檔是否創一年（250 日）／60 日收盤新高；用來看哪個族群是主流
NHD = 5
UNIV = [x["c"] for x in D["all"] if x["c"] in C]
def is_hi(a, t, win, need):
    v = a[t]
    if not v: return False
    w = [x for x in a[max(0, t - win + 1):t + 1] if x]
    return len(w) >= need and v >= max(w)
NT = len(dates)
HI = {"y": {}, "m": {}}
for c in set(UNIV) | {c for g in groups.values() for c in g["codes"] if c in C}:
    a = C[c]
    HI["y"][c] = [is_hi(a, t, 250, 200) for t in range(NT - NHD, NT)]
    HI["m"][c] = [is_hi(a, t, 60, 55) for t in range(NT - NHD, NT)]
res["nh"] = {"d": dates[-NHD:], **{"t" + m: [sum(1 for c in UNIV if HI[m][c][j]) for j in range(NHD)] for m in "ym"}}
for k, g in groups.items():
    cs = [c for c in g["codes"] if c in C]
    o = {}
    for m in "ym":
        o[m] = [sum(1 for c in cs if HI[m][c][j]) for j in range(NHD)]
        o[m + "c"] = [c for c in cs if HI[m][c][-1]]
        o[m + "u"] = sum(1 for c in cs if any(HI[m][c]))
    res["g"][k]["nh"] = o
# ── 盤中即時用的門檻：明天盤中價格 ≥ 這個價就算創新高（一年＝前 249 日最高收盤，60 日＝前 59 日最高收盤）
LVC = sorted(set(UNIV) | {c for g in groups.values() for c in g["codes"] if c in C})
def thr(a, win, need):
    w = [x for x in a[-(win - 1):] if x]
    return max(w) if len(w) >= need else None
res["lv"] = {"d": dates[-1], "u": len(UNIV), "c": ",".join(LVC),
             "y": [thr(C[c], 250, 199) for c in LVC], "m": [thr(C[c], 60, 54) for c in LVC],
             "x": [i for i, c in enumerate(LVC) if c not in set(UNIV)]}
# ── 成交值歷史：每天把各族群成交值存起來（同一天重跑不會重複），供「量能放大倍數」使用
import os
HP = f"{R}/data/sector-tv-history.json"
try:
    H = json.load(open(HP, encoding="utf8"))
except Exception:
    H = {}
if TVD and TV:
    H[TVD] = {"_t": round(TVT, 1), **{k: v["tv"] for k, v in res["g"].items()}}
for d in sorted(H)[:-120]:
    del H[d]
json.dump(H, open(HP, "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
hd = sorted(H)
res["tvh"] = {"d": hd, "t": [H[d].get("_t") for d in hd], "g": {k: [H[d].get(k) for d in hd] for k in res["g"]}}
open(f"{R}/sector-index.js", "w", encoding="utf8").write("window.SI=" + json.dumps(res, ensure_ascii=False, separators=(",", ":")) + ";\n")
print("族群", len(res["g"]), "天數", len(dates), "最新", dates[-1])
