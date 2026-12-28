#!/usr/bin/env python3
"""盤中軌跡紀錄：讀 twse-snap Worker 的 /day（盤中每 5 分鐘一份全市場快照），
用族群指數頁一樣的三個「盤中異動」條件重跑一次，記下每個族群的觸發時間、收盤有沒有撐住，
以及上漲家數、加權、櫃買的盤中走勢。輸出 data/intraday/YYYY-MM-DD.json，給 digest.py 用。

要放在 daily-trade.yml 的最前面（族群指數還沒更新成今天之前），才會用「昨天為止」的資料判斷，跟盤中頁面一致。
已經有當天檔案就跳過（晚上重跑不會蓋掉）；加 --force 強制重算。
"""
import json, os, re, sys, time, urllib.request, datetime as dt

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAP = os.environ.get("SNAP_URL", "https://twse-snap.rainwords29.workers.dev").rstrip("/")
TYPES = ["大類", "主題"]          # 自訂族群存在各人瀏覽器裡，這裡沒有


def jsobj(path):
    t = open(f"{R}/{path}", encoding="utf-8").read()
    return json.JSONDecoder().raw_decode(t[t.index("=") + 1:].lstrip())[0]


def fnum(s):
    try:
        v = float(s)
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None


def ret(x, n):
    if len(x) > n and x[-1] and x[-1 - n]:
        return (x[-1] / x[-1 - n] - 1) * 100
    return None


def main():
    today = os.environ.get("DAY") or (dt.datetime.utcnow() + dt.timedelta(hours=8)).date().isoformat()
    out_p = f"{R}/data/intraday/{today}.json"
    if os.path.exists(out_p) and "--force" not in sys.argv:
        print(f"已有 {out_p}，跳過（要重算加 --force）")
        return
    src = os.environ.get("DAY_FILE")                      # 測試用：讀本機檔案
    t0 = time.time()
    if src:
        D = json.load(open(src, encoding="utf-8"))
    else:
        print(f"讀取 {SNAP}/day?d={today} …", flush=True)
        # 要帶瀏覽器 User-Agent，Python 預設的會被 Cloudflare 擋（403）
        with urllib.request.urlopen(urllib.request.Request(f"{SNAP}/day?d={today}", headers={"User-Agent": "Mozilla/5.0 (daily-brief)", **({"x-key": os.environ["WAR_PASS"].strip()} if os.environ.get("WAR_PASS", "").strip() else {})}), timeout=60) as r:
            D = json.load(r)
    if not D.get("b") or not D.get("f"):
        print("今天沒有盤中軌跡（休市、Worker 還沒更新，或排程沒跑），跳過")
        return
    codes, ys = D["b"].split("|")
    codes = codes.split(",")
    ys = [fnum(v) for v in ys.split(",")]
    common = [i for i, c in enumerate(codes) if re.fullmatch(r"[1-9]\d{3}", c)]
    frames = []
    for s in D["f"]:
        t, tw, otc, z = s.split("|", 3)
        pct = lambda a: (lambda zz, yy: (zz / yy - 1) * 100 if zz and yy else None)(*[fnum(v) for v in (a.split(",") + ["", ""])[:2]])
        zs = z.split(",")
        chg = {}
        for i, c in enumerate(codes):
            v = fnum(zs[i]) if i < len(zs) else None
            if v and ys[i]:
                chg[c] = max(-11.0, min(11.0, (v / ys[i] - 1) * 100))
        frames.append({"t": t, "tw": pct(tw), "otc": pct(otc), "chg": chg, "px": {c: fnum(zs[i]) for i, c in enumerate(codes) if i < len(zs)}})
    print(f"{len(frames)} 份快照（{frames[0]['t']}～{frames[-1]['t']}），{len(codes)} 檔，{time.time()-t0:.1f}s", flush=True)

    # 族群資料：用「昨天為止」的（今天如果已經更新進來，就往前退一天）
    SI = jsobj("sector-index.js")
    cut = 1 if SI["dates"] and SI["dates"][-1] >= today else 0
    TW = SI["tw"][:len(SI["tw"]) - cut]
    G = {k: g for k, g in SI["g"].items() if g.get("t") in TYPES and g.get("x")}
    LV = SI.get("lv") or {}
    hy_ok = bool(LV) and LV.get("d", "") < today       # 一年新高價是昨天為止才能用
    if not hy_ok:
        print("[提醒] 一年新高價已是今天的，條件②（創一年新高家數）這次不算")
    LC = (LV.get("c") or "").split(",") if hy_ok else []
    LY = LV.get("y") or []
    e20 = {}
    for k, g in G.items():
        r = ret(g["x"][:len(g["x"]) - cut], 20)
        t = ret(TW, 20)
        e20[k] = None if r is None or t is None else r - t
    nhb = {}
    for k, g in G.items():
        y = (g.get("nh") or {}).get("y") or []
        if len(y) > cut:
            nhb[k] = y[-1 - cut]
    mem = {k: [m[0] for m in g.get("m") or []] for k, g in G.items()}

    rec = {}                                             # k → 紀錄
    path = []
    for fi, F in enumerate(frames):
        chg = F["chg"]
        cm = [chg[codes[i]] for i in common if codes[i] in chg]
        path.append({"t": F["t"], "up": round(sum(v > 0 for v in cm) / len(cm) * 100, 1) if cm else None,
                     "dn": round(sum(v < 0 for v in cm) / len(cm) * 100, 1) if cm else None,
                     "tw": None if F["tw"] is None else round(F["tw"], 2), "otc": None if F["otc"] is None else round(F["otc"], 2)})
        gv, up = {}, {}
        for k, ms in mem.items():
            rs = [chg[c] for c in ms if c in chg]
            if rs:
                gv[k] = sum(rs) / len(rs)
                up[k] = sum(v > 0 for v in rs) / len(rs)
        hy = {c for i, c in enumerate(LC) if i < len(LY) and LY[i] is not None and F["px"].get(c) and F["px"][c] >= LY[i]}
        bm = F["tw"]
        if bm is None:
            v = [gv[k] for k in gv if G[k]["t"] == "大類"]
            bm = sum(v) / len(v) if v else 0
        now = {}
        for ty in TYPES:
            ks = [k for k in G if G[k]["t"] == ty and k in gv]
            if not ks:
                continue
            lr = sorted(ks, key=lambda k: -gv[k])
            er = sorted((k for k in ks if e20[k] is not None), key=lambda k: -e20[k])
            for k in ks:
                why, rel, u = [], gv[k] - bm, up.get(k, 0)
                if rel >= 2 and u >= .6:
                    why.append(f"贏加權 {rel:+.1f} 點・{round(u*100)}% 在漲")
                if hy and k in nhb:
                    cur = sum(1 for c in mem[k] if c in hy)
                    if cur - nhb[k] >= max(3, -(-int(G[k].get("n") or 0) * 3 // 100)):
                        why.append(f"創一年新高 {nhb[k]}→{cur} 家")
                if k in er and er.index(k) >= len(er) / 2 and lr.index(k) < 3 and gv[k] > 0 and len(ks) >= 6:
                    why.append(f"20 日排名後段 → 盤中第 {lr.index(k)+1}")
                if why:
                    now[k] = why
        last = fi == len(frames) - 1
        for k, why in now.items():
            r = rec.setdefault(k, {"k": k, "ty": "類股" if G[k]["t"] == "大類" else "概念股", "t": F["t"], "w": why, "on": 0})
            r["on"] += 1
            r["last"] = F["t"]
            r["g"] = round(gv[k], 2)
        if last:
            for k, r in rec.items():
                r["held"] = k in now
                r["cw"] = now.get(k)
                r["cg"] = round(gv[k], 2) if k in gv else None
        if (fi + 1) % 10 == 0 or last:
            print(f"[{fi+1}/{len(frames)}] {(fi+1)/len(frames):5.1%} {F['t']} 觸發累計 {len(rec)}", flush=True)

    al = sorted(rec.values(), key=lambda r: (not r.get("held"), r["t"]))
    out = {"d": today, "n": len(frames), "t0": frames[0]["t"], "t1": frames[-1]["t"], "hy": hy_ok,
           "path": path, "alerts": al}
    os.makedirs(os.path.dirname(out_p), exist_ok=True)
    json.dump(out, open(out_p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    held = [r["k"].split("（")[0] for r in al if r.get("held")]
    print(f"完成 → {out_p}：觸發 {len(al)} 個，收盤撐住 {len(held)} 個（{'、'.join(held[:6])}）")


if __name__ == "__main__":
    main()
