#!/usr/bin/env python3
"""首頁「盤後精華」：把族群、法人、綜合選股、月營收整理成幾句重點，輸出 home-digest.js（window.HD）。
不抓網路資料，只讀網站已經更新好的檔案；放在 daily-trade.yml 最後（screener.py 之後）。"""
import json, os, statistics as st, datetime as dt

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
    if dn >= n * .8:
        s = f"大盤普跌（加權 {t0:+.1f}%），{short(srt[-1])}跌最重"
    elif up >= n * .8:
        s = f"大盤普漲（加權 {t0:+.1f}%），{short(srt[0])}漲最多"
    else:
        s = f"大盤漲跌互見（加權 {t0:+.1f}%），{short(srt[0])}最強、{short(srt[-1])}最弱"
    if lead:
        s += "；中期" + ("只有" if len(lead) == 1 else "由") + "、".join(short(k) for k in lead[:2]) + "領先"
    if turn:
        s += "，近 5 日轉強的是" + "、".join(short(k) for k in turn[:3]) + ("等" if len(turn) > 3 else "")
    return s + "。", {"t0": round(t0, 2), "up": up, "dn": dn, "n": n}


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
    try:
        SC = jsobj("screener-data.js")
        RW = SC["R"]
        P = [("營收創新高＋投信買超", lambda r: r[8] and r[18] > 0, lambda r: r[18]),
             ("營收創新高＋外資買超", lambda r: r[8] and r[17] > 0, lambda r: r[17]),
             ("強勢族群裡的法人買超", lambda r: r[14] >= .75 and r[17] > 0 and r[18] > 0, lambda r: r[17] + r[18]),
             ("股價創高＋土洋同買", lambda r: r[3] and r[15] > 0 and r[16] > 0, lambda r: r[15] + r[16]),
             ("營收轉正＋投本比高", lambda r: r[11] and r[19] is not None and r[19] >= .5, lambda r: r[19])]
        pre = []
        for t, f, sc in P:
            m = sorted((c for c, r in RW.items() if f(r)), key=lambda c: -sc(RW[c]))
            pre.append([t, len(m), [[c, RW[c][0]] for c in m[:3]]])
        out["pre"] = pre
    except Exception as e:
        print("[提醒] 選股重點失敗：", e)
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
    open(f"{R}/home-digest.js", "w", encoding="utf-8").write("window.HD=" + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print("盤後精華：", out.get("d"), (out.get("sec") or "")[:40])


if __name__ == "__main__":
    main()
