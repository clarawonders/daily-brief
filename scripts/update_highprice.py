#!/usr/bin/env python3
"""高價股前 100 名相對強弱 + 外資／投信買賣超 → hp-data.js（highprice.html 讀這個檔）

資料全部來自倉庫裡已有的檔案，不另外連網：
  data/prices.json        每天收盤價（update_trade.py 產生）
  data/index.json         加權指數收盤（update_index.py 產生，欄位 t）
  data/chip-history.json  外資、投信買賣超股數（chips.py 產生）
  revenue-trade.js        股票名稱

算法（頁面下方也有寫）
  - 每天用「前一個交易日收盤價」排出前 100 名（上市櫃 4 位數代號的一般股），再算這些股票當天的等權平均漲跌，逐日連乘。
  - 全市場＝同一批一般股全部，等權平均。單日漲跌超過 10.5% 視為除權息／減資等資料異常，不計入。
  - 法人買賣超金額＝買賣超股數 × 當天收盤價（估算，單位：億元）。只含外資與投信，不含自營商。
  失敗不會影響其他更新（workflow 用 continue-on-error）。
"""
import json, os, re, statistics as st, datetime as dt

PRICES = os.environ.get("HP_PRICES", "data/prices.json")
INDEX = os.environ.get("HP_INDEX", "data/index.json")
CHIPS = os.environ.get("HP_CHIPS", "data/chip-history.json")
TRADE = os.environ.get("HP_TRADE", "revenue-trade.js")
OUT = os.environ.get("HP_OUT", "hp-data.js")
TOP = 100
LIM = 0.105


def jload(p, default=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print("讀不到", p, e)
        return default


def names():
    try:
        s = open(TRADE, encoding="utf-8").read()
        j = json.loads(s[s.index("{"):s.rindex("}") + 1])
        return {c: a[4] for c, a in j["v"].items()}
    except Exception as e:
        print("讀不到名稱", e)
        return {}


def main():
    P = jload(PRICES)
    if not P:
        raise SystemExit("沒有 prices.json，結束")
    dates, C = P["dates"], P["c"]
    N = len(dates)
    IDX = (jload(INDEX, {}) or {}).get("t", {})
    CH = jload(CHIPS, {}) or {}
    NM = names()
    codes = [c for c in C if re.fullmatch(r"[1-9]\d{3}", c)]

    def px(c, i):
        if i < 0 or i >= N:
            return None
        v = C[c][i]
        return v if isinstance(v, (int, float)) and v > 0 else None

    def ranked(i):
        a = [(px(c, i), c) for c in codes if px(c, i)]
        a.sort(reverse=True)
        return a

    # ---- 1. 累積報酬 ----
    series = []
    cm = cp = 100.0
    for i in range(1, N):
        prev = [(px(c, i - 1), c) for c in codes if px(c, i - 1) and px(c, i)]
        prev.sort(reverse=True)
        if len(prev) < 500:
            continue

        def rets(cs):
            r = []
            for c in cs:
                x = px(c, i) / px(c, i - 1) - 1
                if abs(x) <= LIM:
                    r.append(x)
            return r

        rt = rets([c for _, c in prev[:TOP]])
        ra = rets([c for _, c in prev])
        if len(rt) < 60 or len(ra) < 500:
            continue
        mt, ma = sum(rt) / len(rt), sum(ra) / len(ra)
        cm *= 1 + mt
        cp *= 1 + ma
        w = IDX.get(dates[i])
        series.append([dates[i], round(cm, 3), round(cp, 3), w, round(mt * 100, 3), round(ma * 100, 3), round(st.median(rt) * 100, 3)])

    # ---- 2. 最新一天的名單與統計 ----
    i = N - 1
    cur = ranked(i)
    top = [c for _, c in cur[:TOP]]
    allc = [c for _, c in cur]

    def feat(c):
        p = px(c, i)
        h = [x for x in (px(c, j) for j in range(max(0, i - 60), i)) if x]
        a20 = [x for x in (px(c, j) for j in range(i - 19, i + 1)) if x]
        a60 = [x for x in (px(c, j) for j in range(i - 59, i + 1)) if x]

        def r(n):
            q = px(c, i - n)
            return (p / q - 1) * 100 if q else None

        return dict(p=p, r1=r(1), r5=r(5), r20=r(20), r60=r(60), nh=bool(h and p >= max(h)),
                    a20=len(a20) >= 15 and p >= sum(a20) / len(a20), a60=len(a60) >= 45 and p >= sum(a60) / len(a60))

    F = {c: feat(c) for c in allc}

    def summ(cs):
        f = [F[c] for c in cs]
        n = len(f)

        def av(k):
            v = [x[k] for x in f if x[k] is not None and abs(x[k]) < 300]
            return round(sum(v) / len(v), 2) if v else None

        def md(k):
            v = [x[k] for x in f if x[k] is not None and abs(x[k]) < 300]
            return round(st.median(v), 2) if v else None

        return dict(n=n, r1=av("r1"), r5=av("r5"), r20=av("r20"), r60=av("r60"), m1=md("r1"), m5=md("r5"), m20=md("r20"), m60=md("r60"),
                    nh=round(sum(x["nh"] for x in f) / n * 100, 1), a20=round(sum(x["a20"] for x in f) / n * 100, 1),
                    a60=round(sum(x["a60"] for x in f) / n * 100, 1))

    def ir(n):
        a, b = IDX.get(dates[i]), IDX.get(dates[i - n]) if i - n >= 0 else None
        return round((a / b - 1) * 100, 2) if a and b else None

    # ---- 四象限：當日漲跌（相對加權）× 收盤相對當日均價（均價＝成交值÷成交量，來自 revenue-trade.js）----
    quad = []
    try:
        ts = open(TRADE, encoding="utf-8").read()
        TJ = json.loads(ts[ts.index("{"):ts.rindex("}") + 1])
        if TJ.get("d") == dates[i]:
            tse = ir(1)
            for c in top:
                x = TJ["v"].get(c)
                if not x or not x[0] or not x[1] or not x[2] or x[5] is None:
                    continue
                val, vol, close, flag, name, chg, ind = x[:7]
                vw = val * 1e8 / (vol * 1000)
                hi = [v for v in (px(c, j) for j in range(max(0, i - 239), i + 1)) if v]
                quad.append(dict(c=c, n=name, i=ind, val=round(val, 2), cv=round((close / vw - 1) * 100, 2), z=close, chg=chg,
                                 rel=None if tse is None else round(chg - tse, 2),
                                 dd=round((close / max(hi) - 1) * 100, 1) if hi else None, r20=None if F[c]["r20"] is None else round(F[c]["r20"], 1)))
        else:
            print("[提醒] 成交值日期", TJ.get("d"), "與收盤價最新日", dates[i], "不同，四象限先不更新")
    except Exception as e:
        print("[提醒] 四象限資料略過：", e)
    # ---- 首頁「盤中焦點」用：把高價股前 100 名名單與昨日強弱比例寫進 live-meta.js（族群指數步驟先產生該檔）----
    try:
        _lp = "live-meta.js"
        if os.path.exists(_lp):
            _t = open(_lp, encoding="utf8").read()
            _LM = json.loads(_t[_t.index("{"):_t.rindex("}") + 1])
            _hp = dict(d=dates[i], c=top)
            _qr = [x for x in quad if x.get("rel") is not None]
            if _qr:
                _hp["n"] = len(_qr)
                _hp["w"] = sum(1 for x in _qr if x["rel"] < 0)
                _qk = lambda x: "fl" if abs(x["cv"]) <= 0.15 else ("ur" if x["rel"] > 0 else "ul") if x["cv"] > 0 else ("lr" if x["rel"] > 0 else "ll")
                _hp["q"] = {k: sum(1 for x in _qr if _qk(x) == k) for k in ("ur", "ul", "lr", "ll", "fl")}
            _LM["hp"] = _hp
            open(_lp, "w", encoding="utf8").write("window.LM=" + json.dumps(_LM, ensure_ascii=False, separators=(",", ":")) + ";\n")
    except Exception as e:
        print("[提醒] live-meta 高價股名單略過：", e)
    snap = dict(top=summ(top), mkt=summ(allc), idx=dict(r1=ir(1), r5=ir(5), r20=ir(20), r60=ir(60)),
                date=dates[i], cut=cur[TOP - 1][0], tiers=[], q=quad)
    for name, fn in [("1,000 元以上", lambda p: p >= 1000), ("500–1,000 元", lambda p: 500 <= p < 1000),
                     ("300–500 元", lambda p: 300 <= p < 500), ("300 元以下", lambda p: p < 300)]:
        cs = [c for c in top if fn(F[c]["p"])]
        if cs:
            snap["tiers"].append(dict(name=name, **summ(cs)))

    # ---- 3. 外資／投信買賣超（金額，億元）----
    # 每日彙總另存 data/hp-chips-hist.json，舊日子不會因 chip-history 只留 80 天而消失，時間軸可一直拉長。
    # 手動回補：設 HP_BACKFILL=天數，會向證交所／櫃買補抓 chip-history 沒有的舊日子（只在記憶體彙總，不存個股明細）。
    HPH = "data/hp-chips-hist.json"
    hist_rows = jload(HPH, {}) or {}
    hist_rows = {k: v for k, v in hist_rows.items() if len(v) > 5 and v[5] == TOP}   # 名單檔數改過時，舊口徑的日子不混在一起
    bf = int(os.environ.get("HP_BACKFILL", "0") or 0)
    if bf:
        import sys, time
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import chips as CK
        miss = [d for d in dates[1:] if d not in CH and d not in hist_rows][-bf:]
        print(f"回補 {len(miss)} 天：{miss[0] if miss else '-'} ～ {miss[-1] if miss else '-'}")
        for d in miss:
            try:
                dd = dt.date.fromisoformat(d)
                a = CK.twse_day(dd) or {}
                time.sleep(CK.SLEEP)
                try:
                    a.update(CK.tpex_day(dd) or {})
                except Exception as e:
                    print(f"[提醒] {d} 上櫃失敗：{e}")
                time.sleep(CK.SLEEP)
                if len(a) > 500:
                    CH[d] = a
                else:
                    print(f"{d} 資料不足，略過")
            except Exception as e:
                print(f"[提醒] {d} 回補失敗：{e}")
    cd = [d for d in sorted(CH) if d in dates]
    drows, stock_amt = [], {}
    for d in cd:
        j = dates.index(d)
        if j < 1:
            continue
        prev = [c for _, c in ranked(j - 1)[:TOP]]
        topset = set(prev)
        ft = tt = fa = ta = 0.0
        fu = tu = 0
        f23 = t23 = 0.0
        for c, v in CH[d].items():
            if not re.fullmatch(r"[1-9]\d{3}", c) or not px(c, j):
                continue
            fv, tv = v[0] * px(c, j) / 1e8, v[1] * px(c, j) / 1e8
            fa += fv
            ta += tv
            if c in topset:
                ft += fv
                tt += tv
                fu += fv > 0
                tu += tv > 0
                if c == "2330":
                    f23, t23 = fv, tv
        drows.append([d, round(ft, 2), round(tt, 2), round(fa, 2), round(ta, 2), len(topset), round(f23, 2), round(t23, 2)])
    for r in drows:
        hist_rows[r[0]] = r
    os.makedirs("data", exist_ok=True)
    with open(HPH, "w", encoding="utf-8") as fh:
        json.dump(hist_rows, fh, ensure_ascii=False, separators=(",", ":"))
    drows = [hist_rows[k] for k in sorted(hist_rows)]
    # 最新名單在最近 W 天的個股累計
    W = 20
    last = cd[-W:]
    for c in top:
        f = t = 0.0
        for d in last:
            j = dates.index(d)
            v = CH[d].get(c)
            if v and px(c, j):
                f += v[0] * px(c, j) / 1e8
                t += v[1] * px(c, j) / 1e8
        stock_amt[c] = [round(f, 2), round(t, 2)]
    stocks = [[c, NM.get(c, c), F[c]["p"], stock_amt[c][0], stock_amt[c][1]] for c in top]
    chips = dict(rows=drows, stocks=stocks, w=len(last), n=len(top))

    # ---- 高價股前 100 名的市場廣度：每天用「前一交易日收盤」排出前 100 名，算創 N 日新高／新低家數、站上均線比例 ----
    BWIN = [20, 60, 120, 240]
    br = []
    for t in range(1, N):
        prev = [(px(c, t - 1), c) for c in codes if px(c, t - 1) and px(c, t)]
        if len(prev) < 500:
            continue
        prev.sort(reverse=True)
        tops = [c for _, c in prev[:TOP]]
        avail = [t >= int(Nw * 0.9) for Nw in BWIN]
        hi, lo, ab, ms = [0] * 4, [0] * 4, [0, 0], [0, 0]
        for c in tops:
            L = C[c]
            today = px(c, t)
            for j, Nw in enumerate(BWIN):
                if not avail[j]:
                    continue
                w = [x for x in L[max(0, t - Nw):t] if isinstance(x, (int, float)) and x > 0]
                if len(w) < 0.7 * min(Nw, t) or max(w) == min(w):
                    continue
                if today >= max(w):
                    hi[j] += 1
                elif today <= min(w):
                    lo[j] += 1
            for k, M in enumerate((20, 60)):
                if t + 1 < int(M * 0.9):
                    continue
                w = [x for x in L[max(0, t - M + 1):t + 1] if isinstance(x, (int, float)) and x > 0]
                if len(w) < 0.7 * min(M, t + 1):
                    continue
                ms[k] += 1
                ab[k] += today > sum(w) / len(w)
        br.append([dates[t], len(tops)] + [hi[j] if avail[j] else None for j in range(4)] + [lo[j] if avail[j] else None for j in range(4)]
                  + [ab[0] if ms[0] else None, ms[0], ab[1] if ms[1] else None, ms[1]])
    out = dict(series=series, snap=snap, chips=chips, br=br, updated=dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime("%Y-%m-%d %H:%M"))
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("var HP=" + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print("寫入", OUT, "序列", len(series), "天；法人", len(drows), "天；名單", len(top), "檔；最新", dates[i])


if __name__ == "__main__":
    main()
