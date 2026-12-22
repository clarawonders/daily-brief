#!/usr/bin/env python3
"""資金四象限（戰情室「資金」頁）。由 update_sector_index.py 呼叫，結果放進 live-meta.js 的 LM.fl，不用另外排程。

每個主題族群：成交值占全市場（一般股票）的比重，近 5 日平均 vs 再往前 60 日平均；加上近 20 日漲跌比所有主題族群平均多幾點。
六年回測（2018～20、2024～26，之後 20 個交易日、扣掉族群自己的平均）：
  占比放大 1.5 倍＋強（贏 5 點以上）：+1.2～1.3%，勝率約五成；占比放大 1.5 倍＋弱（輸 5 點以上）：-1.4～-2.1%，勝率 35～44%（約 116 次）。
每檔近 70 日成交值存在 data/intraday/flow-tv.json（daily-trade.yml 會整個 data/intraday 一起提交）；
第一次執行從 data/hist 補齊，之後每天接上當天。族群成員改了也不用重算，因為存的是個股。
"""
import glob, gzip, json, math, os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FP = f"{R}/data/intraday/flow-tv.json"
KEEP, SHORT, LONG = 75, 5, 60
stock = lambda c: len(c) == 4 and c.isdigit() and c[0] != "0"


def store(day, tv, dates, themes):
    """回 {日期: {代號: 億, _t: 全市場合計}}（近 KEEP 天），並接上今天。
    檔案只留主題族群成員和曾單日 5 億以上的股票，一天一欄，才不會太大"""
    H = {}
    try:
        P = json.load(open(FP, encoding="utf8"))
        for j, d in enumerate(P["d"]):
            H[d] = {"_t": P["t"][j], **{c: a[j] for c, a in P["v"].items() if a[j]}}
    except Exception:
        pass
    full = lambda v: {"_t": round(sum(x for c, x in v if stock(c) and x), 1), **{c: x for c, x in v if stock(c) and x}}
    want = dates[-KEEP:]
    if sum(d in H for d in want) < LONG + SHORT:                  # 第一次，或中間缺太多：用歷史檔補
        for f in sorted(glob.glob(f"{R}/data/hist/px-*.json.gz"))[-2:]:
            P = json.load(gzip.open(f, "rt", encoding="utf8"))
            for j, d in enumerate(P["dates"]):
                if d in want and d not in H:
                    H[d] = full([(c, a[j]) for c, a in P["v"].items()])
    try:                                                          # 漏掉的日子，從近 25 天的成交值紀錄補
        for d, v in json.load(open(f"{R}/data/tv-history.json", encoding="utf8")).items():
            if d in want and d not in H:
                H[d] = full(v.items())
    except Exception:
        pass
    if day and tv:
        H[day] = full([(c, round(x, 2) if x else 0) for c, x in tv.items()])
    H = {d: H[d] for d in sorted(H)[-KEEP:]}
    T = {c for cs in themes.values() for c in cs}
    cs = sorted({c for v in H.values() for c, x in v.items() if c != "_t" and (c in T or x >= 5)})
    json.dump({"d": list(H), "t": [v["_t"] for v in H.values()], "v": {c: [round(v.get(c, 0), 2) or 0 for v in H.values()] for c in cs}},
              open(FP, "w", encoding="utf8"), separators=(",", ":"))
    return H


def compute(dates, C, themes, day, tv):
    H = store(day, tv, dates, themes)
    ds = [d for d in dates if d in H][-(LONG + SHORT):]
    if len(ds) < 40 or ds[-1] != dates[-1]:
        raise ValueError(f"成交值只有 {len(ds)} 天，或還沒有 {dates[-1]}")
    tot = {d: H[d]["_t"] for d in ds}
    share = lambda cs, w: sum(sum(H[d].get(c, 0) for c in cs) / tot[d] for d in w) / len(w) * 100
    r20 = {}
    for k, cs in themes.items():
        s = 0
        for t in range(len(dates) - 20, len(dates)):
            v = [max(-.11, min(.11, C[c][t] / C[c][t - 1] - 1)) for c in cs if C[c][t] and C[c][t - 1]]
            s += math.log1p(sum(v) / len(v)) if v else 0
        r20[k] = s * 100
    avg = sum(r20.values()) / len(r20)
    return {"d": dates[-1], "g": {k: [round(share(cs, ds[:-SHORT]), 2), round(share(cs, ds[-SHORT:]), 2), round(r20[k] - avg, 1)]
                                  for k, cs in themes.items() if len(cs) >= 3}}
