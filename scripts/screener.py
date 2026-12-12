#!/usr/bin/env python3
"""綜合選股：把月營收、法人籌碼、股價強弱、族群合成一張表，輸出 screener-data.js 給 screen.html。
不抓任何網路資料，只讀網站已經每天更新的檔案；請放在 daily-trade.yml 的最後（stock_chips.py 之後）。

  revenue-data.js / revenue-all.js   月營收（年增率、13 個月新高、3 個月加速）
  chips-data.js                      外資／投信買賣超、投本比（stock_chips.py 產生）
  data/prices.json                   收盤價（20 日漲跌、60 日新高、均線）
  sector-index.js                    族群成員與族群指數（族群強弱）
"""
import json, os, re

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def jsobj(path, start="="):
    t = open(f"{R}/{path}", encoding="utf-8").read()
    i = t.index(start) + len(start)
    return json.JSONDecoder().raw_decode(t[i:].lstrip())[0]


def main():
    D = jsobj("revenue-data.js", "const D=")
    META = jsobj("revenue-data.js", "const META=")
    rev = {r["c"]: r for r in D["all"]}
    try:
        for r in jsobj("revenue-all.js"):
            rev.setdefault(r["c"], r)
    except Exception as e:
        print("[提醒] revenue-all.js 讀取失敗：", e)
    CK = jsobj("chips-data.js")
    S = CK["S"]
    P = json.load(open(f"{R}/data/prices.json", encoding="utf-8"))
    SI = jsobj("sector-index.js")
    tw = SI["tw"]

    # 族群強弱：近 20 日族群指數相對加權（百分點），同類型內排名百分位（1＝最強）
    G, mem = {}, {}
    def rel20(x):
        if len(x) < 21 or len(tw) < 21 or not x[-21] or not tw[-21]:
            return None
        return (x[-1] / x[-21] - 1) * 100 - (tw[-1] / tw[-21] - 1) * 100
    by_t = {}
    for k, g in SI["g"].items():
        if g.get("t") not in ("大類", "主題"):
            continue
        e = rel20(g.get("x") or [])
        if e is None:
            continue
        by_t.setdefault(g["t"], []).append((k, e))
        for m in g.get("m") or []:
            mem.setdefault(m[0], []).append(k)
    for t, arr in by_t.items():
        arr.sort(key=lambda z: -z[1])
        for i, (k, e) in enumerate(arr):
            G[k] = [t, round(e, 1), round(1 - i / max(1, len(arr) - 1), 2) if len(arr) > 1 else 1]

    out = {}
    for c, s in S.items():
        if c.startswith("0"):
            continue                                   # ETF 不列入選股
        px = [v for v in P["c"].get(c, []) if v]
        if len(px) < 61:
            continue
        cl = px[-1]
        r20 = round((cl / px[-21] - 1) * 100, 1)
        hi60 = int(cl >= max(px[-60:]))
        ma20, ma60 = sum(px[-20:]) / 20, sum(px[-60:]) / 60
        rv = rev.get(c)
        yoy = yp = None
        rh = mo = st = turn = 0
        if rv:
            ys = [v for v in rv.get("y") or []]
            if rv.get("u"):
                ys = ys[:-1]                           # 最新月還沒公布
            if ys:
                yoy = ys[-1]
                yp = ys[-2] if len(ys) > 1 else None
            rh = int(bool(rv.get("hi")) and not rv.get("u"))
            mo = {"acc": 1, "dec": -1}.get(rv.get("mo"), 0)
            st = rv.get("s") or 0
            turn = int(yoy is not None and yp is not None and yp <= 0 < yoy)
        gs = mem.get(c, [])
        big = next((k for k in gs if G.get(k, [""])[0] == "大類"), "")
        th = sorted((k for k in gs if G.get(k, [""])[0] == "主題"), key=lambda k: -G[k][2])[:3]
        gbest = max([G[k][2] for k in gs if k in G] or [0])
        gworst = min([G[k][2] for k in gs if k in G] or [1])
        y1 = px[-250:]
        hi250, lo250, lo60 = int(cl >= max(y1)), int(cl <= min(y1)), int(cl <= min(px[-60:]))
        ma240 = sum(px[-240:]) / len(px[-240:])
        # R：[名稱, 收盤, 20日%, 60日新高, 站上20日線, 站上60日線, 營收年增%, 前月年增%, 營收13月新高, 3個月動能(1加速/-1減速),
        #     年增連續月數, 年增轉正, 大類族群, [概念族群], 所屬族群最強百分位, 外資1日億, 投信1日億, 外資5日億, 投信5日億, 投本比20日%, 外資連續, 投信連續, 外本比20日%, 近 21 日走勢（相對起點 %，畫迷你線用）,
        #     一年新高, 一年新低, 60日新低, 站上年線, 融資5日%, 千張大戶週增減(百分點), 所屬族群最弱百分位]
        out[c] = [s[0], cl, r20, hi60, int(cl > ma20), int(cl > ma60), yoy, yp, rh, mo, st, turn, big, th, gbest,
                  s[3], s[6], s[4], s[7], s[19] if len(s) > 19 else None, s[9], s[10], s[17] if len(s) > 17 else None,
                  [round((v / px[-21] - 1) * 100) for v in px[-21:]],
                  hi250, lo250, lo60, int(cl > ma240), s[11] if len(s) > 11 else None, s[14] if len(s) > 14 else None, gworst]
    used = {k for r in out.values() for k in ([r[12]] + r[13]) if k}
    res = {"d": CK.get("d"), "rm": META.get("lbl"), "G": {k: G[k] for k in used if k in G}, "R": out,
           "L": CK.get("L", {})}
    open(f"{R}/screener-data.js", "w", encoding="utf-8").write(
        "window.SC=" + json.dumps(res, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print(f"綜合選股：{len(out)} 檔；營收 {META.get('lbl')}；籌碼 {CK.get('d')}；族群 {len(res['G'])} 個")


if __name__ == "__main__":
    main()
