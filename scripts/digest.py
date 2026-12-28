#!/usr/bin/env python3
"""首頁「盤後精華」：把族群、法人、月營收整理成幾句重點，輸出 home-digest.js（window.HD）。
不抓網路資料，只讀網站已經更新好的檔案；放在 daily-trade.yml 最後。"""
import json, os, re, subprocess, statistics as st, datetime as dt

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def jsobj(path, start="="):
    t = open(f"{R}/{path}", encoding="utf-8").read()
    i = t.index(start) + len(start)
    return json.JSONDecoder().raw_decode(t[i:].lstrip())[0]


def short(k):
    return k.split("（")[0]


def sector_line():
    SI = jsobj("sector-index.js")
    tw = SI["tw"]
    ks = [k for k, g in SI["g"].items() if g.get("t") == "大類" and len(g.get("x") or []) >= 70]
    if len(ks) < 4:
        return None, {}
    X = {k: SI["g"][k]["x"] for k in ks}
    d = {k: (x[-1] / x[-2] - 1) * 100 for k, x in X.items()}
    t0 = (tw[-1] / tw[-2] - 1) * 100
    up, dn, n = sum(v > 0 for v in d.values()), sum(v < 0 for v in d.values()), len(ks)
    rel = lambda x, e: (x[e - 1] / x[e - 21] - 1) * 100 - (tw[e - 1] / tw[e - 21] - 1) * 100
    e20 = {k: rel(x, len(x)) for k, x in X.items()}
    p20 = {k: rel(x, len(x) - 5) for k, x in X.items()}
    mu, sd = st.mean(e20.values()), st.pstdev(e20.values()) or 1
    lead = sorted((k for k in ks if (e20[k] - mu) / sd >= 1.5), key=lambda k: -e20[k])
    r0 = {k: i for i, k in enumerate(sorted(ks, key=lambda k: -e20[k]))}
    r1 = {k: i for i, k in enumerate(sorted(ks, key=lambda k: -p20[k]))}
    th = max(4, round(n * .35))
    turn = sorted((k for k in ks if r1[k] - r0[k] >= th), key=lambda k: r0[k])
    srt = sorted(ks, key=lambda k: -d[k])
    # 大盤用加權的漲跌幅說，類股家數另外講，避免「加權跌 2% 卻寫漲跌互見」
    tw_ = ("加權持平" if abs(t0) < .1 else "加權" + (("重挫" if t0 <= -3 else "大跌" if t0 <= -1.5 else "下跌") if t0 < 0 else ("飆漲" if t0 >= 3 else "大漲" if t0 >= 1.5 else "上漲")) + f" {abs(t0):.1f}%")
    if dn >= n * .8:
        s = f"{tw_}、類股普跌，{short(srt[-1])}跌最重"
    elif up >= n * .8:
        s = f"{tw_}、類股普漲，{short(srt[0])}漲最多"
    else:
        s = f"{tw_}、類股漲跌互見，{short(srt[0])}最強、{short(srt[-1])}最弱"
    if lead:
        s += "；中期" + ("只有" if len(lead) == 1 else "由") + "、".join(short(k) for k in lead[:2]) + "領先"
    if turn:
        s += "，近 5 日轉強的是" + "、".join(short(k) for k in turn[:3]) + ("等" if len(turn) > 3 else "")
    return s + "。", {"t0": round(t0, 2), "up": up, "dn": dn, "n": n}


def chips_of(MC, d):
    """指定日期 d 的三大法人現貨與外資台指期；那天還沒公布就不給，不拿別天的數字代替。"""
    o = {}
    a = MC["spot"].get(d)
    if a:
        o["spot"] = {"d": d, "f": round(a["foreign"] / 1e8), "t": round(a["trust"] / 1e8),
                     "dl": round((a.get("dealer_self", 0) + a.get("dealer_hedge", 0)) / 1e8)}
    fd = sorted(MC["fut"])
    if d in fd:
        k = fd.index(d)
        fn = lambda x: MC["fut"][x]["TX"]["foreign"]["n"]
        o["fut"] = {"d": d, "n": fn(d), "chg": fn(d) - fn(fd[k - 1]) if k else None}
    return o


def fix_past():
    """核對 digest/ 裡過去每一天的法人與期貨，和大盤籌碼對不上就改正（只動 spot、fut）。"""
    MC = jsobj("market-chips.js")
    for f in sorted(os.listdir(f"{R}/digest")):
        if not re.fullmatch(r"\d{4}-\d\d-\d\d\.json", f):
            continue
        p = f"{R}/digest/{f}"
        H = json.load(open(p, encoding="utf-8"))
        m = H.setdefault("mkt", {})
        new = chips_of(MC, f[:-5])
        bad = [k for k in ("spot", "fut") if k in new and m.get(k) != new[k]]
        if bad:
            m.update({k: new[k] for k in bad})
            json.dump(H, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            print("改正", f[:-5], "、".join(bad))


def market_part(day):
    """大盤籌碼頁＋股價創高頁的重點：三大法人現貨、外資台指期、融資、創高／新低、站上均線。day＝這份整理的日期"""
    o = {}
    upto = lambda x: not day or x <= day          # 只用到整理當天為止的資料
    try:
        MC = jsobj("market-chips.js")
        o.update(chips_of(MC, day or max(MC["spot"])))
        if "spot" not in o:
            print("[提醒] 大盤法人還沒有", day, "的資料，先不顯示，等下一次更新補上")
    except Exception as e:
        print("[提醒] 大盤籌碼讀取失敗：", e)
    try:
        MG = [r for r in jsobj("margin-data.js")["days"] if upto(r["d"])]
        x, y = MG[-1], MG[-2]
        o["mg"] = {"d": x["d"], "loan": x["loan"], "chg": round(x["loan"] - y["loan"], 1), "r": x["r"], "rc": round(x["r"] - y["r"], 1)}
    except Exception as e:
        print("[提醒] 融資讀取失敗：", e)
    try:
        BR = jsobj("revenue-breadth.js")
        c = BR["cols"]; rows = [r for r in BR["rows"] if r[c.index("可算20日")] and upto(r[0])]
        r, q = rows[-1], rows[-2]
        g = lambda row, k: row[c.index(k)]
        pct = lambda row, a, b: round(g(row, a) / g(row, b) * 100) if g(row, b) else None
        o["br"] = {"d": r[0], "h1": g(r, "新高1Y"), "l1": g(r, "新低1Y"), "h1p": g(q, "新高1Y"), "l1p": g(q, "新低1Y"),
                   "m20": pct(r, "站上20日均線", "可算20日"), "m60": pct(r, "站上60日均線", "可算60日"), "m20p": pct(q, "站上20日均線", "可算20日")}
    except Exception as e:
        print("[提醒] 創高資料讀取失敗：", e)
    return o


def turn_part():
    """大盤轉折檢核（同大盤籌碼頁的檢核卡）：近 20 日亮過幾種頭部警訊。"""
    S = json.load(open(f"{R}/data/signals-long.json", encoding="utf-8"))
    C = S["cols"]; Rw = [dict(zip(C, r)) for r in S["rows"]]; N = len(Rw)
    tw, ot = [], []
    for i, r in enumerate(Rw):
        tw.append(r["tw"] if r["tw"] is not None else tw[i - 1]); ot.append(r["otc"] if r["otc"] is not None else ot[i - 1])
    hi = lambda a, i, w: max(a[max(0, i - w + 1):i + 1])
    pct = lambda r, k: (r[k] or 0) / r["n"] * 100
    near = lambda i: tw[i] >= hi(tw, i, 120) * .97

    def mg(i):
        a, b = Rw[i]["ml"], (Rw[i - 60]["ml"] if i >= 60 else None)
        return a / b - 1 if a and b else None
    T = [("3 個月新低偏多", lambda i: i >= 60 and near(i) and pct(Rw[i], "nl3") >= 8),
         ("類股離高點", lambda i: Rw[i]["Bfar"] is not None and near(i) and Rw[i]["Bfar"] >= 8),
         ("概念股離高點", lambda i: Rw[i]["Tfar"] is not None and near(i) and Rw[i]["Tfar"] >= 12),
         ("櫃買沒跟上", lambda i: i >= 60 and tw[i] >= hi(tw, i, 60) and ot[i] <= hi(ot, i, 60) * .95),
         ("站上月線少", lambda i: i >= 60 and near(i) and (Rw[i]["a20"] if Rw[i]["a20"] is not None else 100) < 40),
         ("融資大增", lambda i: (mg(i) or 0) >= .25)]
    L = N - 1
    lit = [n for n, f in T if any(f(i) for i in range(max(0, L - 19), L + 1))]
    return {"d": Rw[L]["d"], "n": len(lit), "lit": lit, "dh": round((tw[L] / hi(tw, L, 120) - 1) * 100, 1)}


def mainstream_part():
    """新主流浮現（同族群指數頁）：近 20 日第一次亮大★的族群＋醞釀中（只有創高）。資料：sector-marks.js。"""
    SM = jsobj("sector-marks.js")
    SI = jsobj("sector-index.js")
    G = SI["g"]; SD = SM["dates"]; L = len(SD) - 1
    lb = {"大類": "類股", "產業": "細產業", "主題": "概念股"}

    def who(k, j, mx):
        h = (SM.get("h", {}).get(k) or {}).get(str(j)) or ""
        a = [SM["nm"].get(c, c) for c in h.split()]
        return a[:mx], len(a)

    big, brew = [], []
    for k, s in SM["g"].items():
        if k not in G:
            continue
        j = s.rfind("3")
        if j >= L - 19:
            d = SD[j]; x = G[k]["x"]; ds = SI["dates"]
            g = round((x[-1] / x[ds.index(d)] - 1) * 100, 1) if d in ds else None
            w, n = who(k, j, 5)
            big.append({"k": k, "t": lb.get(G[k]["t"], ""), "d": d, "g": g, "now": s[L] in "23", "who": w, "n": n})
        elif "2" not in s[-20:] and "3" not in s[-20:]:
            jj = next((i for i in range(L, L - 3, -1) if s[i] == "1"), None)
            if jj is not None:
                w, n = who(k, jj, 3)
                brew.append({"k": k, "t": lb.get(G[k]["t"], ""), "who": w, "n": n})
    big.sort(key=lambda o: o["d"], reverse=True)
    brew.sort(key=lambda o: -o["n"])
    return {"d": SD[L], "big": big[:14], "brew": brew[:10]}


def intraday_part(d):
    """盤中軌跡（intraday_record.py 產生）：異動族群撐住／回落、上漲家數與加權的盤中高低、尾盤方向"""
    I = json.load(open(f"{R}/data/intraday/{d}.json", encoding="utf-8"))
    P = [p for p in I["path"] if p.get("up") is not None]
    if not P:
        return None
    hi, lo, cl = max(P, key=lambda p: p["up"]), min(P, key=lambda p: p["up"]), P[-1]
    ref = next((p for p in reversed(P) if p["t"] <= "13:00"), P[0])   # 13:00 → 收盤 算尾盤
    tail = None
    if cl.get("tw") is not None and ref.get("tw") is not None:
        dtw = cl["tw"] - ref["tw"]
        tail = "拉" if dtw >= .3 else "殺" if dtw <= -.3 else "平"
    tws = [p["tw"] for p in P if p.get("tw") is not None]
    al = I.get("alerts") or []
    return {"n": len(al), "held": [[a["k"], a["t"], a.get("cg")] for a in al if a.get("held")][:8],
            "fade": [[a["k"], a["t"], a.get("cg")] for a in al if not a.get("held")][:8],
            "up": {"hi": hi["up"], "ht": hi["t"], "lo": lo["up"], "lt": lo["t"], "cl": cl["up"]},
            "tw": {"hi": max(tws), "lo": min(tws), "cl": tws[-1]} if tws else None,
            "dup": round(cl["up"] - ref["up"], 1), "tail": tail, "frames": I.get("n")}


def asia_focus(jk, d):
    """亞股卡片的今日重點：先看和台股的關係。h 標題、e [圓圈字, 說明, 文字]。同業漲跌都是追蹤股平均，會標檔數。"""
    pc = lambda v: ("+" if v > 0 else "−" if v < 0 else "") + f"{abs(v):.1f}%"
    IX = sorted((k, v) for k, v in jsobj("market-chips.js")["idx"].items() if k <= d and v)
    if IX[-1][0] != d:
        return None
    t0 = (IX[-1][1] / IX[-2][1] - 1) * 100
    main_ = [x for x in jk.get("idx") or [] if x[0] in ("日經", "KOSPI", "上證")]
    if not main_:
        return None
    G = {}
    for n, sym, p, g, q in jk.get("st") or []:
        x = G.setdefault(g, {"g": short(g), "q": q, "s": []}); x["s"].append((n, p))
        if x["q"] is None: x["q"] = q
    for x in G.values():
        x["a"] = sum(p for _, p in x["s"]) / len(x["s"]); x["n"] = len(x["s"])
        x["s"].sort(key=lambda z: -abs(z[1]))
    C = [x for x in G.values() if x["q"] is not None]
    wt = lambda x: abs(x["q"] - x["a"]) * (1 if x["n"] >= 2 else .6)       # 只有一檔的代表性較低
    big = max(C, key=wt) if C else None
    pv = [x[2] for x in main_]; m = sum(pv) / len(pv)
    if min(pv) > 0 or max(pv) < 0:
        w = "漲" if m > 0 else "跌"
        mood = "亞股" + ("大" if abs(m) >= 1.5 else "小" if abs(m) < .8 else "齊") + w
    else:
        mood = "亞股漲跌互見"
    if big and wt(big) >= 5 and abs(big["a"]) >= 3:
        only = "只" if big["a"] * big["q"] > 0 and abs(big["q"]) < abs(big["a"]) else ""
        fr = f"{big['g']}同業平均 {pc(big['a'])}，台股{only} {pc(big['q'])}"
    elif abs(t0 - m) >= 1:
        fr = f"台股 {pc(t0)}，" + ("方向相反" if t0 * m < 0 and mood != "亞股漲跌互見" else ("漲" if t0 > 0 else "跌") + ("幅明顯較大" if abs(t0) > abs(m) else "幅較小"))
    else:
        fr = f"台股 {pc(t0)}，走勢接近"
    e = []
    if big:
        tx = f"{big['g']}：亞股同業 {pc(big['a'])}（{'、'.join(n for n, _ in big['s'][:3])}{'，只有 1 檔' if big['n'] == 1 else ''}），台股 {pc(big['q'])}"
        e.append(["台", "和台股落差最大的族群", ("" if wt(big) >= 2 else "和台股沒有明顯落差，最大是") + tx])
    x = next((x for x in G.values() if x["g"] == "被動元件"), None)
    if x:
        s = sorted(x["s"], key=lambda z: z[0] != "太陽誘電")                # 太陽誘電放第一個
        e.append(["件", "被動元件", "、".join(f"{n} {pc(p)}" for n, p in s) + (f"；台股被動元件 {pc(x['q'])}" if x["q"] is not None else "")])
    hot = [f"{nm}{h[0]['g']} {pc(h[0]['p'])}（占{'追蹤股' if jk.get(k + '_src') else '前 100 大'}成交值 {h[0]['sh']:.0f}%{'，只有' + h[0]['s'][0][0] + ' 1 檔' if h[0].get('n') == 1 else ''}）" for k, nm in (("jp", "日本"), ("kr", "韓國")) for h in [jk.get(k + "_hot")] if h]
    if hot:
        e.append(["熱", "錢最集中的族群", "、".join(hot)])
    elif len(G) >= 4:
        r = sorted(G.values(), key=lambda x: -x["a"]); f = lambda x: f"{x['g']} {pc(x['a'])}（{x['n']} 檔）"
        e.append(["族", "追蹤股裡最強與最弱的族群", f"追蹤股最強是{f(r[0])}，最弱是{f(r[-1])}"])
    return {"h": mood + "，" + fr, "e": e, "off": [{"jp": "日本", "kr": "韓國", "cn": "中國"}[k] for k in jk.get("off") or []]}


def jk_part(d):
    """日韓對照：讀 scripts/jpkr.py 存的 data/jpkr.json，配上台股對照族群當天漲跌，算出落差。"""
    J = json.load(open(f"{R}/data/jpkr.json", encoding="utf-8"))
    if J.get("d") != d:
        return None
    SI = jsobj("sector-index.js")
    gp = {}
    if SI.get("dates") and SI["dates"][-1] == d:
        for k, g in SI["g"].items():
            x = g.get("x") or []
            if len(x) >= 2 and x[-1] and x[-2]:
                gp[k] = round((x[-1] / x[-2] - 1) * 100, 2)
    st_ = [[n, sym, p, g, gp.get(g)] for n, sym, p, g in J.get("st", [])]
    st_.sort(key=lambda r: -abs(r[2] - r[4]) if r[4] is not None else 0)
    big = next(([n, p, g, q] for n, sym, p, g, q in st_ if q is not None and abs(p - q) >= 3), None)
    out = {"idx": J.get("idx", []), "fx": J.get("fx", []), "off": J.get("off", []), "st": st_, "big": big}
    for k in ("jp_top", "jp_hot", "jp_src", "kr_top", "kr_hot", "kr_src", "kr_th", "ai"):   # 日韓熱族群、成交值、Gemini 總結
        if J.get(k):
            out[k] = J[k]
    if out.get("ai"):                                  # 已存的摘要再核對一次，和漲跌對不上就不放
        try:
            from jpkr_hot import ai_bad, why_ok
            out["ai"] = dict(out["ai"], why=why_ok(out["ai"].get("why")))
            bad = ai_bad(out["ai"], J)
            if bad:
                out.pop("ai"); print("[提醒] 日韓 AI 摘要不採用：", bad)
        except Exception as e:
            print("[提醒] 日韓 AI 摘要核對失敗：", e)
    try:
        fo = asia_focus(out, d)
        if fo:
            out["fo"] = fo
            print("亞股重點：", fo["h"])
    except Exception as e:
        print("[提醒] 亞股重點失敗：", type(e).__name__, e)
    if J.get("news"):
        out["news"] = [{"t": x["t"], "u": x["u"], "ts": x["ts"]} for x in J["news"][:12]]
    try:                                               # 日韓法人金流（scripts/jk_flow.py 產生）
        FL = json.load(open(f"{R}/data/jk-flow.json", encoding="utf-8"))
        if FL.get("d") == d:
            fl = {k: v for k, v in FL.items() if k != "d" and v}
            if fl:
                out["flow"] = fl
    except FileNotFoundError:
        pass
    except Exception as e:
        print("[提醒] 日韓金流讀取失敗：", e)
    return out


def board_part(day):
    """首頁「今日盤面」：只放收盤事實和過去的紀錄，不下結論。漲跌都用收盤價，超過漲跌停的（除權息、減資）不計。
    g＝每個概念股 [名稱, 平均漲跌 %, 上漲檔數, 檔數]，由強到弱
    rec＝近 60 個交易日亮過大 ★（新主流）的全部紀錄，輸贏都列：[亮燈日, 族群, 到今天漲跌 %, 同期加權 %, 隔幾個交易日]，新到舊
    his＝2022 年以來滿 20 個交易日的大 ★：次數、贏加權次數、平均多漲幾個百分點。族群名單是現在整理的，歷史成績會偏好看"""
    import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from longpx import load
    from theme_new import Themes
    D, C = load()
    IX = {d: v[0] for d, v in json.load(open(f"{R}/data/hist/index.json", encoding="utf-8")).items() if v[0]}
    IX.update(json.load(open(f"{R}/data/index.json", encoding="utf-8"))["t"])
    if D[-1] != day or day not in IX:
        print("[提醒] 今日盤面：收盤價或加權還沒有", day, "的資料，這次不更新"); return None
    T = Themes(D, C); n = len(D) - 1; pos = {d: i for i, d in enumerate(D)}; I = [IX.get(d) for d in D]
    chg = lambda c: (C[c][-1] / C[c][-2] - 1) * 100 if c in C and C[c][-1] and C[c][-2] and abs(C[c][-1] / C[c][-2] - 1) <= .106 else None
    g = []
    for k, cs in json.load(open(f"{R}/groups.json", encoding="utf-8"))["themes"].items():
        x = [v for v in map(chg, cs) if v is not None]
        if len(x) >= 3: g.append([short(k), round(sum(x) / len(x), 1), sum(v > 0 for v in x), len(x)])
    g.sort(key=lambda z: -z[1])
    out = {"d": day, "z": round(I[-1]), "c": round((I[-1] / I[-2] - 1) * 100, 2), "g": g}
    if T.d != day:
        print("[提醒] 今日盤面：主流標記不是", day, "的，這次不放戰績"); return out
    rec, ex = [], []
    for k, v in T.lv.items():
        for d, c in zip(T.S["dates"], T.S["g"][k]):
            if c != "3" or d not in pos: continue
            t = pos[d]
            if n - t <= 60: rec.append([d, short(k), round((v[n] / v[t] - 1) * 100, 1), round((I[n] / I[t] - 1) * 100, 1), n - t])
            if t + 20 <= n and I[t] and I[t + 20]: ex.append((v[t + 20] / v[t] - I[t + 20] / I[t]) * 100)
    out["rec"] = sorted(rec, reverse=True)
    if ex: out["his"] = [len(ex), sum(x > 0 for x in ex), round(sum(ex) / len(ex), 1)]
    return out


def focus_part(o):
    """今日重點（首頁盤後卡片最上面）：從漲跌落差、反彈回吐、新低增減、60 日極端值裡挑最突出的寫成一句話。
    只對照收盤事實，不下結論。o＝一天的整理（home-digest 或 digest/日期.json），所有資料只用到那一天為止。
    h 標題、e 佐證 [標籤, 文字]、ms 主流今天、brew 醞釀中、df 跟前一日不同、num 其他數字 [名稱, 數字, 說明]"""
    day = o["d"]
    pc = lambda v, n=1: ("+" if v > 0 else "−" if v < 0 else "") + f"{abs(v):.{n}f}%"
    ud = lambda v: f"漲 {v:.1f}%" if v >= .05 else f"跌 {-v:.1f}%" if v <= -.05 else "持平"
    SI = jsobj("sector-index.js")
    MC = jsobj("market-chips.js")
    n = SI["dates"].index(day) + 1                     # 族群資料還沒到這一天會丟錯，由呼叫端略過
    ix = [v for d, v in sorted(MC["idx"].items()) if d <= day and v] if day in MC.get("idx", {}) else SI["tw"][:n]
    t0, t1 = (ix[-1] / ix[-2] - 1) * 100, (ix[-2] / ix[-3] - 1) * 100
    W, mk = o.get("war") or {}, o.get("mkt") or {}
    br, ot = mk.get("br") or {}, W.get("ot")
    if br.get("d") != day:
        br = {}
    c = []                                             # (突出程度, 標題片段, 標籤, 佐證)

    # 1 前一日大跌（漲）後今天反向：漲回（吐回）幾成
    if t0 * t1 < 0 and abs(t1) >= 1.5 and abs(t0) >= .7:
        r = abs((ix[-1] - ix[-2]) / (ix[-2] - ix[-3])) * 100
        w = ("漲回前一日跌幅" if t0 > 0 else "吐回前一日漲幅") + ("的全部" if r >= 100 else f"的 {r:.0f}%")
        c.append((abs(t1) + 1, w, "", ""))
    # 2 加權和櫃買的落差；漲跌家數和指數反向
    if ot is not None and W.get("up"):
        u, dn = W["up"], W["dn"]
        big = next((e["t"] for e in o.get("ev") or [] if e.get("k") == "權值" and not e.get("c")), "")
        tx = f"加權 {pc(t0)}、櫃買 {pc(ot)}；上漲 {u:,} 家、下跌 {dn:,} 家" + (f"；市值前 50 大有 {big}" if big else "")
        gap = abs(t0 - ot)
        if t0 >= .5 and u < dn:
            c.append((4 + gap, f"但下跌家數較多（{dn:,} 比 {u:,}）", "廣度", tx))
        elif t0 <= -.5 and u > dn:
            c.append((4 + gap, f"但上漲家數較多（{u:,} 比 {dn:,}）", "廣度", tx))
        elif gap >= 1:
            same = t0 * ot > 0 and abs(ot) >= .05
            c.append((gap * 1.5, (f"櫃買{'漲' if ot > 0 else '跌'}更多（{abs(ot):.1f}%）" if same and abs(ot) > abs(t0) else "櫃買" + ("只" if same else "") + ud(ot)), "廣度", tx))
        else:
            c.append((.3, "", "廣度", tx))
    # 3 一年新低家數明顯增減
    if br.get("l1p") is not None:
        a, b = br["l1p"], br["l1"]
        k = (max(a, b) + 5) / (min(a, b) + 5)
        tx = f"一年新低 {a} → {b} 家，一年新高 {br['h1p']} → {br['h1']} 家；站上月線 {br['m20p']}% → {br['m20']}%" + (f"、季線 {br['m60']}%" if br.get("m60") is not None else "")
        hit = k >= 1.7 and max(a, b) >= 30
        c.append((k * 1.2 if hit else .5, f"一年新低{'增' if b > a else '減'}到 {b} 家" if hit else "", "高低", tx))
    # 4 近 60 日極端值：外資現貨、外資台指期、融資維持率
    num = []
    if day in MC["spot"]:
        a = [MC["spot"][d]["foreign"] / 1e8 for d in sorted(MC["spot"]) if d <= day][-60:]
        rk = 1 + sum(x > a[-1] if a[-1] > 0 else x < a[-1] for x in a)
        if rk <= 3 and abs(a[-1]) >= 100 and len(a) == 60:
            w = f"外資{'買' if a[-1] > 0 else '賣'}超 {abs(a[-1]):,.0f} 億，近 60 日第 {rk} 大"
            c.append((4.5 - rk, w, "", ""))
    if day in MC["fut"]:
        a = [MC["fut"][d]["TX"]["foreign"]["n"] for d in sorted(MC["fut"]) if d <= day][-60:]
        side = "空" if a[-1] < 0 else "多"
        rk = 1 + sum(x < a[-1] if a[-1] < 0 else x > a[-1] for x in a)
        ch = abs(a[-1]) - abs(a[-2])
        num.append([f"外資台指期淨{side}", f"{abs(a[-1]):,} 口", f"{'增' if ch > 0 else '減'} {abs(ch):,}・近 60 日第 {rk} 多"])
        if rk == 1 and len(a) == 60:
            w = f"外資台指期淨{side} {abs(a[-1]):,} 口，近 60 日最多"
            c.append((3.2, w, "", ""))
    MG = [r for r in jsobj("margin-data.js")["days"] if r["d"] <= day]
    if len(MG) >= 60:
        x, y = MG[-1], MG[-2]
        a = [r["r"] for r in MG[-60:]]
        lo = 1 + sum(v < x["r"] for v in a)
        pos = f"近 60 日第 {lo} 低" if lo <= 30 else f"近 60 日第 {61 - lo} 高"
        md = "" if x["d"] == day else x["d"][5:].replace("-", "/") + "・"
        num.append(["融資維持率", f"{x['r']:.1f}%", f"{md}{x['r'] - y['r']:+.1f} 點・{pos}".replace("-", "−")])
        num.append(["融資餘額", f"{x['loan']:,.0f} 億", f"{md}{x['loan'] - y['loan']:+.0f} 億".replace("-", "−")])
        if lo == 1 and x["d"] == day:
            w = f"融資維持率 {x['r']:.1f}%，近 60 日最低"
            c.append((3.4, w, "", ""))

    c.sort(key=lambda z: -z[0])
    fr = [z for z in c if z[1] and z[0] >= 1.5][:2]
    G = {k: g for k, g in SI["g"].items() if len(g.get("x") or []) >= n and g["x"][n - 2]}
    chg = lambda k: (G[k]["x"][n - 1] / G[k]["x"][n - 2] - 1) * 100
    th = sorted((k for k in G if G[k]["t"] == "主題"), key=lambda k: -chg(k))
    if not fr and abs(t0) >= 1.5 and th:               # 大漲大跌但沒有別的特徵：說哪一群最極端
        k = th[0] if t0 > 0 else th[-1]
        fr = [(0, f"{short(k)}{'漲' if t0 > 0 else '跌'}最多（{abs(chg(k)):.1f}%）")]
    h = "加權" + ud(t0) + ("，" + "，".join(z[1] for z in fr) if fr else "，今天沒有明顯變化")
    e = [[z[2], z[3]] for k in ("廣度", "高低") for z in c if z[2] == k]   # 佐證：廣度、高低、族群，有長紅題材時再加題材
    if len(th) >= 6:
        e.append(["族群", f"{len(th)} 個概念股族群有 {sum(chg(k) > 0 for k in th)} 個上漲；最強是"
                  + "、".join(f"{short(k)} {pc(chg(k))}" for k in th[:1]) + "，最弱是" + "、".join(f"{short(k)} {pc(chg(k))}" for k in th[-1:])])

    # 題材：有成分股漲 7% 以上、量兩倍長紅的題材（pattern_day.py 的 radar.json，只留近 5 天）
    try:
        rd = [x for x in json.load(open(f"{R}/data/ohl/day/radar.json", encoding="utf-8")) if x["d"] == day]
        if rd:
            top = max(rd, key=lambda x: len(x["m"])); nw = [short(x["k"]) for x in rd if x["new"]]
            tx = f"{len(rd)} 個題材有放量長紅" + (f"，{short(top['k'])}最多（{'、'.join(m[1] for m in top['m'][:3])}{' 等 ' + str(len(top['m'])) + ' 檔' if len(top['m']) > 3 else ''}）" if len(top["m"]) > 1 else "：" + "、".join(f"{short(x['k'])}（{x['m'][0][1]}）" for x in rd[:4]))
            e.append(["題材", tx + (f"；近兩週第一次出現的是{'、'.join(nw[:3])}" if nw else "")])
    except Exception as ex:
        print("[提醒] 題材長紅讀取失敗：", type(ex).__name__, ex)

    # 主流今天：同一批領頭股的族群只留一個（概念股優先），還亮著的排前面
    up = {g[0]: [g[2], g[3]] for g in (o.get("bd") or {}).get("g", [])} if (o.get("bd") or {}).get("d") == day else {}
    od = {"概念股": 0, "類股": 1, "細產業": 2}

    def merge(nm):
        m = {}
        for b in sorted((nm or {}).get("big", []), key=lambda b: od.get(b["t"], 3)):
            m.setdefault(tuple(sorted(b["who"])) or b["k"], []).append(b)
        return m
    ms = []
    for a in merge(o.get("nm")).values():
        b = a[0]; k = b["k"]
        if k not in G:
            continue
        x = G[k]["x"][:n]
        ms.append({"k": short(k), "d": b["d"], "on": any(z["now"] for z in a), "c": round(chg(k), 1), "u": up.get(short(k)),
                   "m5": x[-1] >= sum(x[-5:]) / 5, "m10": x[-1] >= sum(x[-10:]) / 10})
    ms.sort(key=lambda z: z["d"], reverse=True); ms.sort(key=lambda z: not z["on"])

    # 跟前一日不同：亮起、熄燈、外資現貨轉向、站上月線比例穿過 50%；都沒有就空的
    df = []
    pv = sorted(f[:-5] for f in os.listdir(f"{R}/digest") if re.fullmatch(r"\d{4}-\d\d-\d\d\.json", f) and f[:-5] < day)
    if pv and pv[-1] == SI["dates"][n - 2]:            # 前一個交易日的整理要在，才比
        P = json.load(open(f"{R}/digest/{pv[-1]}.json", encoding="utf-8"))
        lit = lambda nm: {b["k"] for b in (nm or {}).get("big", []) if b["now"]}
        L0, L1 = lit(P.get("nm")), lit(o.get("nm"))
        w1 = [short(a[0]["k"]) for a in merge(o.get("nm")).values() if any(b["k"] in L1 for b in a) and not any(b["k"] in L0 for b in a)]
        w0 = [short(a[0]["k"]) for a in merge(P.get("nm")).values() if any(b["k"] in L0 for b in a) and not any(b["k"] in L1 for b in a)]
        if w1: df.append(["亮起", "、".join(w1)])
        if w0: df.append(["熄燈", "、".join(w0)])
        f0, f1 = ((P.get("mkt") or {}).get("spot") or {}).get("f"), (mk.get("spot") or {}).get("f")
        if f0 and f1 and f0 * f1 < 0 and min(abs(f0), abs(f1)) >= 30:
            df.append(["外資", f"現貨由{'賣' if f0 < 0 else '買'}超 {abs(f0)} 億轉{'買' if f1 > 0 else '賣'}超 {abs(f1)} 億"])
    if br.get("m20p") is not None and (br["m20"] >= 50) != (br["m20p"] >= 50):
        df.append(["廣度", f"站上月線的比例{'升破' if br['m20'] >= 50 else '跌破'} 50%（{br['m20p']}% → {br['m20']}%）"])
    return {"h": h, "e": e, "ms": [m for m in ms if m["on"]][:4] + [m for m in ms if not m["on"]][:2], "brew": [short(b["k"]) for b in (o.get("nm") or {}).get("brew", [])[:4]], "df": df, "num": num}


def fill_focus():
    """過去的整理沒有今日重點的補上一次（日期選單回看時版面才一致）。"""
    for f in sorted(os.listdir(f"{R}/digest")):
        if not re.fullmatch(r"\d{4}-\d\d-\d\d\.json", f):
            continue
        p = f"{R}/digest/{f}"
        H = json.load(open(p, encoding="utf-8"))
        jk = H.get("jk")
        if "fo" in H and (not jk or "fo" in jk):
            continue
        try:
            if "fo" not in H:
                H["fo"] = focus_part(H)
            if jk and "fo" not in jk:
                jk["fo"] = asia_focus(jk, f[:-5])
        except Exception as e:
            print("[提醒] 補今日重點失敗：", f[:-5], type(e).__name__, e); continue
        json.dump(H, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        print("補今日重點", f[:-5], H["fo"]["h"])


def main():
    out = {"d": None}
    try:
        out["sec"], out["mk"] = sector_line()
    except Exception as e:
        print("[提醒] 族群重點失敗：", e)
    try:
        CK = jsobj("chips-data.js")
        S = {c: s for c, s in CK["S"].items() if not c.startswith("0")}
        out["d"] = CK.get("d")
        F = sum(s[3] or 0 for s in CK["S"].values())
        T = sum(s[6] or 0 for s in CK["S"].values())
        top = lambda i, sg: [[c, S[c][0], S[c][i]] for c in sorted((c for c in S if S[c][i] is not None and sg * S[c][i] > 0), key=lambda c: -sg * S[c][i])[:3]]
        out["chip"] = {"F": round(F), "T": round(T), "fb": top(3, 1), "fs": top(3, -1), "tb": top(6, 1), "ts": top(6, -1),
                       "both": sum(1 for s in S.values() if (s[3] or 0) > 0 and (s[6] or 0) > 0)}
    except Exception as e:
        print("[提醒] 法人重點失敗：", e)
    out["mkt"] = market_part(out.get("d"))
    try:
        bd = board_part(out["d"])
        if bd: out["bd"] = bd
    except Exception as e:
        print("[提醒] 今日盤面失敗：", type(e).__name__, e)
    try:
        out["nm"] = mainstream_part()
    except Exception as e:
        print("[提醒] 新主流浮現失敗：", e)
    try:
        jk = jk_part(out.get("d"))
        if jk:
            out["jk"] = jk
    except Exception as e:
        print("[提醒] 日韓對照失敗：", e)
    try:                                               # 戰情室收盤結果：先跑 war_digest.js（需要 node，GitHub 主機內建）；失敗就用已存的
        subprocess.run(["node", f"{R}/scripts/war_digest.js"], timeout=420, check=False)
    except Exception as e:
        print("[提醒] 戰情室收盤結果沒有更新：", e)
    try:                                               # 戰情室「氛圍」同時間比較的資料
        import mood_nodes
        mood_nodes.main()
    except Exception as e:
        print("[提醒] 氛圍同時間資料沒有更新：", e)
    try:                                               # 主流成績單：10:00、11:00、收盤最強兩個族群，之後補結果（只記錄，不顯示）
        import main_log
        main_log.main()
    except Exception as e:
        print("[提醒] 主流成績單沒有更新：", e)
    try:
        if out.get("d") and os.path.exists(f"{R}/data/intraday/war/{out['d']}.json"):
            out["war"] = json.load(open(f"{R}/data/intraday/war/{out['d']}.json", encoding="utf-8"))
    except Exception as e:
        print("[提醒] 戰情室收盤結果失敗：", e)
    try:
        if out.get("d") and os.path.exists(f"{R}/data/intraday/{out['d']}.json"):
            out["pan"] = intraday_part(out["d"])
    except Exception as e:
        print("[提醒] 盤中軌跡失敗：", e)
    try:
        E = json.load(open(f"{R}/data/events.json", encoding="utf-8"))
        if E.get("d") == out.get("d"):
            out["ev"] = E.get("ev", [])
    except Exception as e:
        print("[提醒] 今日事件讀取失敗：", e)
    try:
        META = jsobj("revenue-data.js", "const META=")
        D = jsobj("revenue-data.js", "const D=")
        upd = META.get("upd")
        day = dt.date.fromisoformat(upd).day if upd else 99
        if day <= 12:                                   # 只在月營收公布期間顯示
            new = [r for r in D["all"] if r.get("nw") == upd]
            out["rev"] = {"lbl": META.get("lbl"), "rep": META.get("rep"), "tot": META.get("tot"), "new": len(new),
                          "hi": sum(1 for r in D["all"] if r.get("hi")), "nhi": [[r["c"], r["n"]] for r in new if r.get("hi")][:5], "upd": upd}
    except Exception as e:
        print("[提醒] 月營收重點失敗：", e)
    try:                                               # 台股盤後 AI 總結（scripts/tw_ai.py，用 GEMINI_API_KEY；失敗就只顯示規則版摘要）
        import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from tw_ai import tw_summary
        a = tw_summary(out)
        if a:
            out["ai"] = a
            print("台股 AI 總結：", a["h"])
    except Exception as e:
        print("[提醒] 台股 AI 總結失敗：", e)
    try:
        out["fo"] = focus_part(out)
        print("今日重點：", out["fo"]["h"])
    except Exception as e:                             # 失敗時首頁自動改用舊版面
        print("[提醒] 今日重點失敗：", type(e).__name__, e)
    try:                                               # 盤面反查（scripts/reverse_check.py）：最強族群、早上寫的對不對；會用領漲股名字搜新聞
        from reverse_check import reverse_part
        op = f"{R}/digest/{out['d']}.json"
        old = json.load(open(op, encoding="utf-8")).get("rv") if os.path.exists(op) else None
        rv = reverse_part(out["d"], old=old)
        if rv:
            out["rv"] = rv
    except Exception as e:
        print("[提醒] 盤面反查失敗：", type(e).__name__, e)
    try:                                               # 收盤後的新聞（scripts/day_news.py），給盤後整理詳情頁 close.html
        import day_news
        op = f"{R}/digest/{out['d']}.json"
        old = json.load(open(op, encoding="utf-8")).get("dn") if os.path.exists(op) else None
        dn = day_news.run(out["d"], old=old)
        if dn:
            out["dn"] = dn
    except Exception as e:
        print("[提醒] 盤後新聞失敗：", type(e).__name__, e)
    open(f"{R}/home-digest.js", "w", encoding="utf-8").write("window.HD=" + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n")
    if out.get("d"):                                   # 每天另存一份，首頁可用日期選單回看；清單新到舊
        os.makedirs(f"{R}/digest", exist_ok=True)
        json.dump({k: v for k, v in out.items() if k != "bd"}, open(f"{R}/digest/{out['d']}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        ds = sorted((f[:-5] for f in os.listdir(f"{R}/digest") if re.fullmatch(r"\d{4}-\d\d-\d\d\.json", f)), reverse=True)
        json.dump(ds, open(f"{R}/digest/index.json", "w", encoding="utf-8"))
        try:                                           # 亞股（jk）只保留最近 7 份，更早的拿掉 jk、台股部分不動
            keep = []
            for d in ds:
                fp = f"{R}/digest/{d}.json"
                o = json.load(open(fp, encoding="utf-8"))
                if "jk" not in o:
                    continue
                if len(keep) < 7:
                    keep.append(d)
                else:
                    o.pop("jk")
                    json.dump(o, open(fp, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            json.dump(keep, open(f"{R}/digest/asia-index.json", "w", encoding="utf-8"))
        except Exception as e:
            print("[提醒] 亞股舊資料清理失敗：", e)
        try:
            fix_past()
        except Exception as e:
            print("[提醒] 核對過去的盤後整理失敗：", e)
        try:
            fill_focus()
        except Exception as e:
            print("[提醒] 補過去的今日重點失敗：", e)
        try:                                           # 過去的整理補上盤面反查（不搜新聞），並記錄盤前速覽寫的方向和結果
            from reverse_check import reverse_part, score
            for d in ds:
                fp = f"{R}/digest/{d}.json"
                o = json.load(open(fp, encoding="utf-8"))
                rv = None if "rv" in o else reverse_part(d, search=False)
                if rv:
                    o["rv"] = rv
                    json.dump(o, open(fp, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            score()
        except Exception as e:
            print("[提醒] 盤面反查紀錄失敗：", type(e).__name__, e)
    print("盤後精華：", out.get("d"), (out.get("sec") or "")[:40])


if __name__ == "__main__":
    main()
