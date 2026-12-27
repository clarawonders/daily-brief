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
# 航運和航空分開：證交所把航空公司放在航運業，這裡移出（航空另有自訂主題「航空」）
AIR = {"2610", "2618", "2646", "6757"}  # 華航、長榮航、星宇、台灣虎航
for k in list(groups):
    if k.split("（")[0] in ("航運", "航運業"):
        groups[k]["codes"] = [c for c in groups[k]["codes"] if c not in AIR]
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
# ── 新題材雷達：找出「近期一起大漲、但還沒被任何概念股收進來」的股票群 ──
#   1. 候選：近 5 日 ≥ +8% 或近 10 日 ≥ +15%，且近 20 日 ≥ +10%；今日成交值 ≥ 0.3 億；有 25 天以上收盤價
#   2. 近 30 日「每日漲跌減加權漲跌」的相關係數 ≥ 0.55 才算同一群（至少 3 檔）
#   3. 若某個既有概念股已涵蓋這群 ≥ 60% 成員 → 標成「已有：X」；否則是新題材候選
#   4. 和前幾天的群比對（成員重疊 ≥ 50%）→ 算出連續出現天數（存 data/radar-history.json）
def radar(themes_override=None):
    TH = themes_override if themes_override is not None else G["themes"]
    ind_of = {x["c"]: x["i"].split("（")[0] for x in D["all"]}
    in_th = {}
    for tk, cs in TH.items():
        for c in cs:
            in_th.setdefault(c, []).append(tk)
    def rr(c, n):
        a = C.get(c) or []
        return (a[-1] / a[-1 - n] - 1) * 100 if len(a) > n and a[-1] and a[-1 - n] else None
    cand = []
    for x in D["all"]:
        c = x["c"]
        a = C.get(c)
        if not a or sum(1 for v in a[-26:] if v) < 25 or (TV.get(c) or 0) < 0.3:
            continue
        r5, r10, r20 = rr(c, 5), rr(c, 10), rr(c, 20)
        if r20 is None or r20 < 10:
            continue
        if (r5 is not None and r5 >= 8) or (r10 is not None and r10 >= 15):
            cand.append(c)
    # 扣掉大盤：用「個股日報酬 − 加權日報酬」算相關，避免大盤齊漲齊跌時全部黏在一起
    tws = res["tw"][-31:]
    mk = [(tws[i] / tws[i - 1] - 1) if tws[i - 1] else 0.0 for i in range(1, len(tws))]
    def rets(c):
        a = C[c][-31:]
        return [((a[i] / a[i - 1] - 1) if a[i] and a[i - 1] else 0.0) - mk[i - 1] for i in range(1, len(a))]
    R2 = {c: rets(c) for c in cand}
    def corr(x, y):
        n = min(len(x), len(y))
        if n < 2:
            return 0
        x, y = x[-n:], y[-n:]
        mx, my = sum(x) / n, sum(y) / n
        sx = sum((v - mx) ** 2 for v in x) ** .5; sy = sum((v - my) ** 2 for v in y) ** .5
        return sum((x[i] - mx) * (y[i] - my) for i in range(n)) / (sx * sy) if sx and sy else 0
    CR = {(a, b): corr(R2[a], R2[b]) for a in cand for b in cand if a < b}
    cr = lambda a, b: 1.0 if a == b else CR[(a, b) if a < b else (b, a)]
    TH_C = 0.55
    # 貪婪分群：從漲最多的當種子，成員必須和群內一半以上的股票相關 ≥ 0.55（近 30 日、扣掉大盤）
    order = sorted(cand, key=lambda c: -(rr(c, 5) or 0))
    used, groups_ = set(), []
    for seed in order:
        if seed in used:
            continue
        ms = [seed]
        for c in sorted((c for c in order if c not in used and c != seed), key=lambda c: -cr(seed, c)):
            if cr(seed, c) < TH_C:
                break
            if sum(1 for m in ms if cr(m, c) >= TH_C) >= len(ms) / 2:
                ms.append(c)
        if len(ms) >= 3:
            used.update(ms)
            groups_.append(ms)
    grp = {i: ms for i, ms in enumerate(groups_)}
    out = []
    for ms in grp.values():
        if len(ms) < 3:
            continue
        # 太大的群（大盤齊漲）用相關性再切：只留和群內平均最相關的前 12 檔
        if len(ms) > 12:
            T = min(len(R2[c]) for c in ms)
            avg = [sum(R2[c][-T:][t] for c in ms) / len(ms) for t in range(T)]
            ms = sorted(ms, key=lambda c: -corr(R2[c][-T:], avg))[:12]
        cov = {}
        for c in ms:
            for tk in in_th.get(c, []):
                cov[tk] = cov.get(tk, 0) + 1
        best = max(cov.items(), key=lambda z: z[1]) if cov else (None, 0)
        known = best[0] if best[1] >= 0.6 * len(ms) else None
        inds = {}
        for c in ms:
            inds[ind_of.get(c, "其他")] = inds.get(ind_of.get(c, "其他"), 0) + 1
        mem = sorted([[c, name.get(c, c), ind_of.get(c, ""), round(rr(c, 5) or 0, 1), round(rr(c, 20) or 0, 1), in_th.get(c, [])] for c in ms], key=lambda z: -z[3])
        out.append({"m": mem, "n": len(ms), "r5": round(sum(z[3] for z in mem) / len(mem), 1), "r20": round(sum(z[4] for z in mem) / len(mem), 1),
                    "ind": [k for k, _ in sorted(inds.items(), key=lambda z: -z[1])][:3], "known": known,
                    "unth": sum(1 for z in mem if not z[5])})
    out.sort(key=lambda g: (g["known"] is not None, -g["r5"]))
    return out, len(cand)

RADAR, NCAND = radar()
RH = f"{R}/data/radar-history.json"
try:
    RHD = json.load(open(RH, encoding="utf8"))
except Exception:
    RHD = {}
prev_days = sorted(d for d in RHD if d < dates[-1])
for g in RADAR:
    st = set(z[0] for z in g["m"]); days = 1
    for d in reversed(prev_days[-10:]):
        if any(len(st & set(o)) >= 0.5 * min(len(st), len(o)) for o in RHD[d]):
            days += 1
        else:
            break
    g["days"] = days
RHD[dates[-1]] = [[z[0] for z in g["m"]] for g in RADAR]
for d in sorted(RHD)[:-15]:
    del RHD[d]
json.dump(RHD, open(RH, "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
res["radar"] = {"d": dates[-1], "nc": NCAND, "g": RADAR[:8]}
# ── 首頁「盤中焦點」用的精簡資料（約 40KB）：成分股索引、一年新高門檻、各族群近 20 日相對加權 ──
try:
    _ix = {c: i for i, c in enumerate(LVC)}
    def _r(a, n):
        return (a[-1] / a[-1 - n] - 1) * 100 if len(a) > n and a[-1] and a[-1 - n] else None
    _tw20 = _r(res["tw"], 20)
    _hd = sorted(H)[-20:]
    LM = {"d": dates[-1], "c": ",".join(LVC), "y": res["lv"]["y"], "x": res["lv"]["x"], "g": {}, "sn": len(_hd)}
    # 加權近 250 日（起點 100 的相對值），首頁「大盤氛圍」算 20 日線／季線／半年線／年線乖離用
    LM["tw"] = res["tw"][-250:]
    # 近 6 個交易日全市場成交值（億），戰情室「預估全日量」跟前 5 日平均比（多留一天：收盤更新後最後一天就是當天，要扣掉）
    LM["tv"] = [[d, H[d]["_t"]] for d in sorted(H)[-6:] if H[d].get("_t")]
    # 各股近 5 日平均成交值（億，對齊 LVC），戰情室算「量比」用（data/tv-history.json 由 events.py 每天累積，再補上今天）
    try:
        _VH = json.load(open(f"{R}/data/tv-history.json", encoding="utf8"))
    except Exception:
        _VH = {}
    if TVD and TV:
        _VH[TVD] = TV
    _vd = sorted(_VH)[-5:]
    def _v5(c):
        w = [_VH[d][c] for d in _vd if _VH[d].get(c) is not None]
        return round(sum(w) / len(w), 3) if w else None
    LM["v5"] = [_v5(c) for c in LVC]
    LM["v5n"] = len(_vd)
    # 一年新低門檻（前 249 日最低收盤）與近 20 日「創一年新高／新低家數」歷史，給首頁看新高家數短期趨勢
    def _lo(a):
        w = [x for x in a[-249:] if x]
        return min(w) if len(w) >= 199 else None
    LM["l"] = [_lo(C[c]) for c in LVC]
    def _is_lo(a, t):
        v = a[t]
        if not v: return False
        w = [x for x in a[max(0, t - 249):t + 1] if x]
        return len(w) >= 200 and v <= min(w)
    _H = []
    for t in range(NT - 20, NT):
        _H.append([dates[t], sum(1 for c in UNIV if is_hi(C[c], t, 250, 200)), sum(1 for c in UNIV if _is_lo(C[c], t))])
    LM["nh"] = _H
    # 1 個月／3 個月新高新低門檻（跟大盤強弱頁同定義：收盤 ≥ 前 N 日最高、≤ 前 N 日最低，N=20／60）
    def _hl(arr, n):
        w = [x for x in arr[-n:] if x]
        if len(w) < 0.7 * n or max(w) == min(w):
            return None, None
        return round(max(w), 2), round(min(w), 2)
    for _n in (20, 60):
        _p = [_hl(C[c], _n) for c in LVC]
        LM[f"h{_n}"] = [x[0] for x in _p]
        LM[f"l{_n}"] = [x[1] for x in _p]
    # 近 20 日 1 個月／3 個月新高新低家數歷史（data/breadth.json）
    try:
        _B = json.load(open(f"{R}/data/breadth.json", encoding="utf8"))
        _ci = {k: i for i, k in enumerate(_B["cols"])}
        _rw = [r for r in _B["rows"] if r[_ci["新高3M"]] is not None][-20:]
        LM["nhw"] = {"20": [[r[0], r[_ci["新高1M"]], r[_ci["新低1M"]]] for r in _rw],
                     "60": [[r[0], r[_ci["新高3M"]], r[_ci["新低3M"]]] for r in _rw]}
    except Exception as e:
        print("live-meta 1M/3M 歷史略過：", e)
    def _share(k):
        v = [H[d][k] / H[d]["_t"] * 100 for d in _hd if H[d].get(k) is not None and H[d].get("_t")]
        return round(sum(v) / len(v), 3) if v else None
    for k, g in res["g"].items():
        if g["t"] not in ("大類", "主題"):
            continue
        idx = [_ix[z[0]] for z in g["m"] if z[0] in _ix]
        e20 = _r(g["x"], 20)
        LM["g"][k] = [g["t"][0], idx, None if e20 is None or _tw20 is None else round(e20 - _tw20, 1), _share(k)]
    # 候選族群（戰情室「主流」頁燈號）：算失敗就不放，不影響其他資料
    try:
        sys.path.insert(0, f"{R}/scripts")
        from candidates import compute
        LM["cand"] = compute(dates, C, {k: g["codes"] for k, g in groups.items() if g["t"] == "主題"}, res["tw"], name)
        print("候選族群", dates[-1], [z[0] for z in LM["cand"]["d"].get(dates[-1], [])])
    except Exception as e:
        print("候選族群略過：", e)
    # 資金四象限（戰情室「資金」頁）：算失敗就沿用上一次的，不影響其他資料
    try:
        from flow import compute as flow
        LM["fl"] = flow(dates, C, {k: g["codes"] for k, g in groups.items() if g["t"] == "主題"}, TVD, TV)
        print("資金四象限", LM["fl"]["d"], len(LM["fl"]["g"]), "個族群")
    except Exception as e:
        print("資金四象限略過：", e)
        try:
            _o = open(f"{R}/live-meta.js", encoding="utf8").read()
            _o = json.JSONDecoder().raw_decode(_o[_o.index("LM=") + 3:])[0].get("fl")
            if _o:
                LM["fl"] = _o
        except Exception:
            pass
    # 龍頭啟動／波段候選（戰情室「主流」頁）：要在 flow 之後（用它存的成交值）；算失敗就沿用上一次的檔案，不影響其他資料
    try:
        from lead import save as lead
        _lj = lead({k: g["codes"] for k, g in groups.items() if g["t"] == "主題"})
        print("龍頭啟動", _lj["d"], sum(len(v) for v in _lj["r"].values()), "檔（近 10 日）")
    except Exception as e:
        print("龍頭啟動略過：", e)
    open(f"{R}/live-meta.js", "w", encoding="utf8").write("window.LM=" + json.dumps(LM, ensure_ascii=False, separators=(",", ":")) + ";\n")
except Exception as e:
    print("live-meta 失敗：", e)
# ── 長期族群指數 sector-long.js（由「補長期市場訊號資料」產生）──
# 網頁只要它涵蓋到 sector-index.js 的第一天就接得起來，所以平常不動它（省 repo 空間），
# 只有在快接不上（剩不到 40 天重疊）時才一次把近 250 日接上去，大約一年改寫一次。
try:
    _lp = f"{R}/sector-long.js"
    if os.path.exists(_lp):
        _s = open(_lp, encoding="utf8").read()
        L = json.loads(_s[_s.index("{"):_s.rindex("}") + 1])
        _last = L["dates"][-1]
        if _last not in dates:
            print("sector-long 最後日期", _last, "已不在近 250 日內，接不上，請重跑「補長期市場訊號資料」")
        elif dates.index(_last) < 40 and _last != dates[-1]:
            _j = dates.index(_last)
            _a = {k: v[-1] for k, v in L["g"].items()}
            _at = L["tw"][-1]
            for _i in range(_j + 1, len(dates)):
                L["dates"].append(dates[_i])
                L["tw"].append(round(_at * res["tw"][_i] / res["tw"][_j], 1))
                for _k, _v in L["g"].items():
                    _x = res["g"].get(_k, {}).get("x")
                    _v.append(round(_a[_k] * _x[_i] / _x[_j], 1) if _x and _x[_j] else _v[-1])
            open(_lp, "w", encoding="utf8").write("window.SIL=" + json.dumps(L, ensure_ascii=False, separators=(",", ":")) + ";\n")
            print("sector-long 接上到", dates[-1])
except Exception as e:
    print("sector-long 失敗：", e)
open(f"{R}/sector-index.js", "w", encoding="utf8").write("window.SI=" + json.dumps(res, ensure_ascii=False, separators=(",", ":")) + ";\n")
print("族群", len(res["g"]), "天數", len(dates), "最新", dates[-1])
