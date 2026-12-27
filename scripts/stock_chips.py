#!/usr/bin/env python3
"""個股籌碼：外資／投信買賣超、個股融資融券、集保大戶持股，輸出 chips-data.js（總表）＋ chips/XX.json（各檔明細，依代號前兩碼分檔）。

用法
  python scripts/stock_chips.py --tdcc     抓集保股權分散表（每週一份，同一週不重複存），再重建網頁資料（daily-trade.yml，16:40）
  python scripts/stock_chips.py --margin   抓個股融資融券（官方約 21:00 公布），再重建網頁資料（daily-margin.yml，21:30／22:30）
  python scripts/stock_chips.py            只重建網頁資料

資料
  data/chip-history.json   外資／投信買賣超（股），由 chips.py 維護
  data/prices.json         收盤價
  data/margin-stock.json   {"YYYY-MM-DD": {"代號": [融資餘額(張), 融券餘額(張)]}}，只留最近 KEEP_M 個交易日
  data/tdcc.json           {"YYYYMMDD": {"代號": [千張大戶持股%, 400 張以上持股%, 股東人數]}}，只留最近 KEEP_W 週
  revenue-data.js          股票名稱；top100-data.js 前 100 名名單

資料來源（官方公開資料）
  證交所 融資融券彙總 MI_MARGN（selectType=ALL）
  櫃買中心 融資融券餘額 margin_bal_result
  集保結算所 集保戶股權分散表 https://opendata.tdcc.com.tw/getOD.ashx?id=1-5 （只提供最新一週，歷史要靠每週存下來累積）
任何一段抓不到都只印提醒、不中斷，網頁資料照樣用已有的資料重建（workflow 也設 continue-on-error）。
"""
import csv, io, json, os, re, sys, time, datetime as dt

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, "scripts"))
MH = f"{R}/data/margin-stock.json"
TH = f"{R}/data/tdcc.json"
KEEP_M = 130
KEEP_W = 26             # 半年；大戶默默收要 12 週。更早的在 github.com/wirelessr/tdcc-opendata-archive
SLEEP = 1.5
STOCK = re.compile(r"\d{4}")


def load(p, default):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return default


def save(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(obj, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def jsobj(path):
    t = open(path, encoding="utf-8").read()
    return json.loads(t[t.index("=") + 1:].strip().rstrip(";"))


# ───────────── 個股融資融券 ─────────────
def m_twse(d):
    from margin import rget, pairs_of, clean, num
    r = rget("https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN",
             params=dict(date=d.strftime("%Y%m%d"), selectType="ALL", response="json"))
    r.raise_for_status()
    j = r.json()
    if j.get("stat") not in (None, "OK"):
        return {}
    out = {}
    for fields, data in pairs_of(j):
        f = [clean(x) for x in fields]
        if f and f[0] in ("代號", "股票代號"):
            ix = [i for i, x in enumerate(f) if x == "今日餘額"]
            if len(ix) < 2:
                print(f"[提醒] 上市融資融券找不到兩個「今日餘額」欄位；實際欄位：{fields}")
                return {}
            for row in data:
                c = str(row[0]).strip()
                a, b = num(row[ix[0]]), num(row[ix[1]])
                if STOCK.fullmatch(c) and a is not None:
                    out[c] = [round(a), round(b or 0)]
    return out


def m_tpex(d):
    from margin import rget, clean, num
    roc = f"{d.year - 1911}/{d.month:02d}/{d.day:02d}"
    r = rget("https://www.tpex.org.tw/web/stock/margin_trading/margin_balance/margin_bal_result.php",
             params=dict(l="zh-tw", o="json", d=roc))
    r.raise_for_status()
    j = r.json()
    tabs = [(t.get("fields") or [], t.get("data") or t.get("aaData") or []) for t in (j.get("tables") or [])]
    if j.get("aaData"):
        tabs.append((j.get("fields") or [], j["aaData"]))
    out = {}
    for fields, data in tabs:
        f = [clean(x) for x in fields]
        ia = next((i for i, x in enumerate(f) if x == "資餘額"), None)
        ib = next((i for i, x in enumerate(f) if x == "券餘額"), None)
        if ia is None or ib is None:
            if data and f:
                print(f"[提醒] 上櫃融資融券找不到「資餘額／券餘額」欄位；實際欄位：{fields}")
            continue
        for row in data:
            c = clean(row[0]) if row else ""
            if STOCK.fullmatch(c) and len(row) > max(ia, ib):
                a, b = num(row[ia]), num(row[ib])
                if a is not None:
                    out[c] = [round(a), round(b or 0)]
    return out


def fetch_margin():
    H = load(MH, {})
    P = load(f"{R}/data/prices.json", {"dates": [], "off": []})
    off = set(P.get("off", []))
    # 要抓的交易日：最近的價格日期（不足 KEEP_M 天時往回補，之後只補最近 5 天缺的）
    days = [x for x in P["dates"] if x not in off]
    want = days[-KEEP_M:] if len(H) < KEEP_M * 0.9 else days[-5:]   # 不足約半年就往回補
    today = dt.date.today().isoformat()
    if today not in days and dt.date.today().weekday() < 5 and today not in off:
        want.append(today)                     # 價格檔還沒更新到今天時，也試試今天
    got = 0
    for k in want:
        if k in H:
            continue
        d = dt.date.fromisoformat(k)
        row = {}
        try:
            row.update(m_twse(d))
        except Exception as e:
            print(f"[提醒] {k} 上市融資融券抓取失敗：{e}")
        time.sleep(SLEEP)
        try:
            row.update(m_tpex(d))
        except Exception as e:
            print(f"[提醒] {k} 上櫃融資融券抓取失敗：{e}")
        time.sleep(SLEEP)
        if len(row) > 500:
            H[k] = row
            got += 1
            print(f"{k} 融資融券 {len(row)} 檔")
        else:
            print(f"{k} 融資融券資料不足（{len(row)} 檔），先略過（可能尚未公布或休市）")
    for k in sorted(H)[:-KEEP_M]:
        del H[k]
    save(MH, H)
    print(f"融資融券：新增 {got} 天，共 {len(H)} 天")


# ───────────── 集保大戶 ─────────────
def fetch_tdcc():
    import requests
    H = load(TH, {})
    try:
        r = requests.get("https://opendata.tdcc.com.tw/getOD.ashx?id=1-5", timeout=(15, 90),
                         headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        txt = r.content.decode("utf-8-sig", errors="replace")
    except Exception as e:
        print(f"[提醒] 集保股權分散表抓取失敗：{e}")
        return
    rows = list(csv.reader(io.StringIO(txt)))
    if len(rows) < 1000:
        print(f"[提醒] 集保資料筆數太少（{len(rows)}），略過；開頭：{rows[:2]}")
        return
    agg, date = {}, None
    for row in rows[1:]:
        if len(row) < 6:
            continue
        dd, c, lv = row[0].strip(), row[1].strip(), row[2].strip()
        if not STOCK.fullmatch(c) or not lv.isdigit():
            continue
        date = dd
        lv = int(lv)
        try:
            ppl, pct = int(float(row[3])), float(row[5])
        except ValueError:
            continue
        a = agg.setdefault(c, [0.0, 0.0, 0])
        if lv == 15:
            a[0] += pct                                # 1,000,001 股以上＝千張大戶
        if 12 <= lv <= 15:
            a[1] += pct                                # 400,001 股以上
        if lv == 17:
            a[2] = ppl                                 # 合計人數
    if not date or len(agg) < 500:
        print(f"[提醒] 集保資料解析後太少（{len(agg)} 檔），略過")
        return
    if date in H:
        print(f"集保 {date} 已存過，略過")
        return
    H[date] = {c: [round(a[0], 2), round(a[1], 2), a[2]] for c, a in agg.items()}
    for k in sorted(H)[:-KEEP_W]:
        del H[k]
    save(TH, H)
    print(f"集保：新增 {date}（{len(agg)} 檔），共 {len(H)} 週")


# ───────────── 組網頁資料 ─────────────
def build():
    CH = load(f"{R}/data/chip-history.json", {})
    P = load(f"{R}/data/prices.json", {"dates": [], "c": {}})
    MS, TD = load(MH, {}), load(TH, {})
    s = open(f"{R}/revenue-data.js", encoding="utf-8").read()
    D, _ = json.JSONDecoder().raw_decode(s[s.index("const D=") + 8:])
    name = {x["c"]: x["n"] for x in D["all"]}
    for src, key in (("revenue-all.js", None), ("revenue-trade.js", "v")):   # 再用全部月營收名單、成交值資料補名稱（含金控、ETF）
        try:
            t = open(f"{R}/{src}", encoding="utf-8").read()
            o = json.JSONDecoder().raw_decode(t[t.index("=") + 1:].lstrip())[0]
            if key is None:
                for x in o:
                    name.setdefault(x["c"], x["n"])
            else:
                for c, v in o[key].items():
                    if len(v) > 4 and isinstance(v[4], str) and v[4]:
                        name.setdefault(c, v[4])
        except Exception as e:
            print(f"[提醒] {src} 名稱讀取失敗：", e)
    try:                                               # 月營收清單沒有的（如部分 KY 股），用前 100 名名單補名稱
        for r in jsobj(f"{R}/top100-data.js")["rows"]:
            name.setdefault(r["c"], r["n"])
    except Exception:
        pass
    dates = sorted(set(CH) | set(MS))[-KEEP_M:]
    if not dates:
        sys.exit("沒有籌碼資料")
    pidx = {d: i for i, d in enumerate(P["dates"])}
    weeks = sorted(TD)
    try:                                               # 發行股數＝最新一季股本(千元) × 1000 ÷ 面額 10 元（少數非 10 元面額的公司會有誤差）
        BQ = load(f"{R}/data/funding-bs.json", {}).get("q", {})
        cap = {c: v[1] * 100 for c, v in BQ[max(BQ)].items() if v and v[1]} if BQ else {}
    except Exception as e:
        print("[提醒] 股本讀取失敗：", e); cap = {}
    rdates = sorted(CH)

    def ratio(c, j, n):                                # 近 n 日累計買賣超股數 ÷ 發行股數（%）
        sh = cap.get(c)
        if not sh:
            return None
        t = sum((CH[d].get(c) or [0, 0])[j] for d in rdates[-n:])
        v = t / sh * 100
        return round(v, 3) if abs(v) <= 15 else None    # 超過 15% 多半是面額不是 10 元或股本資料有誤，不列

    def lots(c, j, n):                                 # 近 n 日累計買賣超（張）
        return round(sum((CH[d].get(c) or [0, 0])[j] for d in rdates[-n:]) / 1000)
    codes = sorted(c for c in set(name) | set(P["c"]) if STOCK.fullmatch(c) and c in P["c"])

    def series(c):
        px = P["c"].get(c, [])
        cl = [px[pidx[d]] if d in pidx and pidx[d] < len(px) else None for d in dates]
        fo, it, mg, sh = [], [], [], []
        for d in dates:
            v = CH.get(d, {}).get(c)
            fo.append(round(v[0] / 1000) if v else None)
            it.append(round(v[1] / 1000) if v else None)
            m = MS.get(d, {}).get(c)
            mg.append(m[0] if m else None)
            sh.append(m[1] if m else None)
        tw = [[w] + TD[w][c] for w in weeks if c in TD[w]]
        return cl, fo, it, mg, sh, tw

    def last_close(cl):
        return next((x for x in reversed(cl) if x), None)

    def amt(lots, cl, n):                               # 近 n 日買賣超金額（億）＝Σ 張 × 收盤價 ÷ 10 萬
        t, k = 0.0, 0
        for v, p in zip(reversed(lots), reversed(cl)):
            if k >= n:
                break
            if v is not None and p:
                t += v * p / 1e5
                k += 1
        return round(t, 2)

    def streak(lots):
        s0 = 0
        for v in reversed(lots):
            if v is None:
                continue
            if v > 0 and s0 >= 0:
                s0 += 1
            elif v < 0 and s0 <= 0:
                s0 -= 1
            else:
                break
        return s0

    def chg(arr, n):
        a = [x for x in arr if x is not None]
        if len(a) <= n or not a[-1 - n]:
            return None
        return round((a[-1] / a[-1 - n] - 1) * 100, 1)

    # 個股總覽用：更早的收盤（讓均線從頭就有值、可看一年）與近 12 個月營收年增
    early = [d for d in P["dates"] if d < dates[0]][-120:]
    REV, rm = {}, None
    try:
        t = open(f"{R}/revenue-data.js", encoding="utf-8").read()
        dec = json.JSONDecoder()
        for r in dec.raw_decode(t.split("const D=", 1)[1])[0]["all"]:
            REV[r["c"]] = r["y"]
        rm = dec.raw_decode(t.split("const MS=", 1)[1])[0]
    except Exception as e:
        print("[提醒] 月營收讀取失敗：", e)
    RR = {}                                            # 月營收金額（億）；有長期檔時，年增和金額都放 24 個月
    try:
        import rev_long
        H = rev_long.load()
        if rm and len(H) >= 13:
            ms = [m for m in sorted(H, key=rev_long.KEY) if rev_long.KEY(m) <= rev_long.KEY(rm[-1])][-24:]
            for c in REV:
                v = [H[m].get(c) or [None, None] for m in ms]
                REV[c] = [x[1] for x in v]
                RR[c] = [None if x[0] is None else round(x[0] / 1e5, 2 if x[0] < 1e7 else 1) for x in v]
            rm = ms
    except Exception as e:
        print("[提醒] 長期月營收讀取失敗，先用 12 個月：", type(e).__name__, e)
    S, shards = {}, {}
    for c in codes:
        cl, fo, it, mg, sh, tw = series(c)
        if not any(v is not None for v in fo) and not any(v is not None for v in mg):
            continue
        lc = last_close(cl)
        px = [x for x in P["c"].get(c, []) if x]
        r20 = round((px[-1] / px[-21] - 1) * 100, 1) if len(px) > 21 and px[-21] else None
        dd = round(tw[-1][1] - tw[-2][1], 2) if len(tw) >= 2 else None
        # S：[名稱, 收盤, 20日漲跌%, 外資1日億, 外資5日億, 外資20日億, 投信1日億, 投信5日億, 投信20日億, 外資連續天數, 投信連續天數, 融資5日%, 融券5日%, 千張大戶%, 大戶週增減(百分點), 股東人數週增減%, 外本比5日%, 外本比20日%, 投本比5日%, 投本比20日%, 外資張1/5/20日, 投信張1/5/20日]
        hp = None
        if len(tw) >= 2 and tw[-2][3]:
            hp = round((tw[-1][3] / tw[-2][3] - 1) * 100, 2)
        S[c] = [name.get(c, c), lc, r20, amt(fo, cl, 1), amt(fo, cl, 5), amt(fo, cl, 20), amt(it, cl, 1), amt(it, cl, 5), amt(it, cl, 20),
                streak(fo), streak(it), chg(mg, 5), chg(sh, 5), tw[-1][1] if tw else None, dd, hp,
                ratio(c, 0, 5), ratio(c, 0, 20), ratio(c, 1, 5), ratio(c, 1, 20),
                lots(c, 0, 1), lots(c, 0, 5), lots(c, 0, 20), lots(c, 1, 1), lots(c, 1, 5), lots(c, 1, 20)]
        shards.setdefault(c[:2], {})[c] = {"c": cl, "f": fo, "i": it, "m": mg, "s": sh, "w": tw,
                                          "e": [P["c"][c][pidx[d]] if pidx[d] < len(P["c"][c]) else None for d in early], "y": REV.get(c), **({"rr": RR[c]} if c in RR else {})}
    try:
        T = jsobj(f"{R}/top100-data.js")
        top100 = [r["c"] for r in T["rows"] if r.get("c") in S]
    except Exception as e:
        print("[提醒] 前 100 名名單讀取失敗：", e); top100 = []
    hp100 = sorted((c for c in S if S[c][1]), key=lambda c: -S[c][1])[:100]
    os.makedirs(f"{R}/chips", exist_ok=True)
    for k, v in shards.items():
        save(f"{R}/chips/{k}.json", {"d": dates, "de": early, "rm": rm, "s": v})
    try:                                               # 加權指數收盤（個股圖疊加對照用）
        t = open(f"{R}/market-chips.js", encoding="utf-8").read()
        IX = json.JSONDecoder().raw_decode(t[t.index("=") + 1:].lstrip())[0].get("idx", {})
    except Exception as e:
        print("[提醒] 加權指數讀取失敗：", e); IX = {}
    out = {"ix": {d: IX[d] for d in dates if d in IX}, "d": dates[-1], "md": max(MS) if MS else None, "tw": weeks[-1] if weeks else None, "S": S,
           "L": {"top100": top100, "hp": hp100}}
    open(f"{R}/chips-data.js", "w", encoding="utf-8").write("window.CK=" + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print(f"個股籌碼：{len(S)} 檔，{len(dates)} 天，最新 {dates[-1]}；融資融券 {len(MS)} 天；集保 {len(weeks)} 週")


if __name__ == "__main__":
    if "--margin" in sys.argv:
        try:
            fetch_margin()
        except Exception as e:
            print("[提醒] 融資融券更新失敗：", e)
    if "--tdcc" in sys.argv:
        try:
            fetch_tdcc()
        except Exception as e:
            print("[提醒] 集保更新失敗：", e)
    build()
