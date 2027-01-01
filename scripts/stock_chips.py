#!/usr/bin/env python3
"""個股籌碼：個股融資融券、集保大戶持股（外資／投信 2026-12-29 停用：上市三大法人是證交所對外販售的資料），輸出 chips-data.js（總表）＋ chips/XX.json（各檔明細，依代號前兩碼分檔）。

用法
  python scripts/stock_chips.py --tdcc     抓集保股權分散表（每週一份，同一週不重複存），再重建網頁資料（daily-trade.yml，16:40）
  python scripts/stock_chips.py --margin   抓個股融資融券，再重建網頁資料（daily-margin.yml 21:30／22:30；margin-stock.yml 隔天早上 07:50 補當晚還沒更新的）
  python scripts/stock_chips.py            只重建網頁資料

資料
  data/prices.json         收盤價
  data/margin-stock.json   {"YYYY-MM-DD": {"代號": [融資餘額(張), 融券餘額(張)]}}，只留最近 KEEP_M 個交易日
  data/tdcc.json           {"YYYYMMDD": {"代號": [千張大戶持股%, 400 張以上持股%, 股東人數]}}，只留最近 KEEP_W 週
  revenue-data.js          股票名稱；top100-data.js 前 100 名名單

資料來源（官方公開資料）
  融資融券 2027-01-01 起只用政府開放資料，不再抓證交所、櫃買的一般網頁：
    上市 https://openapi.twse.com.tw/v1/exchangeReport/MI_MARGN      沒有日期欄位，用「前日餘額」比對已存的前一天來判斷（when_twse）
    上櫃 https://www.tpex.org.tw/openapi/v1/tpex_mainboard_margin_balance   有日期
    兩支都只有最新一天，漏掉的日子補不回來（圖上會空一天），所以早晚都跑
  集保結算所 集保戶股權分散表 https://opendata.tdcc.com.tw/getOD.ashx?id=1-5 （只提供最新一週，歷史要靠每週存下來累積）
任何一段抓不到都只印提醒、不中斷，網頁資料照樣用已有的資料重建（workflow 也設 continue-on-error）。
"""
import csv, io, json, os, re, sys, datetime as dt

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, "scripts"))
MH = f"{R}/data/margin-stock.json"
TH = f"{R}/data/tdcc.json"
KEEP_M = 130
KEEP_W = 26             # 半年；大戶默默收要 12 週。更早的在 github.com/wirelessr/tdcc-opendata-archive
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


# ───────────── 個股融資融券（政府開放資料）─────────────
M_TWSE = "https://openapi.twse.com.tw/v1/exchangeReport/MI_MARGN"
M_TPEX = "https://www.tpex.org.tw/openapi/v1/tpex_mainboard_margin_balance"
M_KEY = {"上市": ("股票代號", "融資前日餘額", "融資今日餘額", "融券今日餘額"),
         "上櫃": ("SecuritiesCompanyCode", "MarginPurchaseBalancePreviousDay", "MarginPurchaseBalance", "ShortSaleBalance")}


def m_rows(mk, arr):
    """→ {代號: [融資前日, 融資今日, 融券今日]}（張）；空白＝0。欄位對不上或檔數太少就丟錯誤，不存"""
    from margin import num
    if not isinstance(arr, list) or not arr:
        raise ValueError("沒有資料")
    kc, kp, kt, ks = M_KEY[mk]
    miss = [k for k in M_KEY[mk] if k not in arr[0]]
    if miss:
        raise ValueError(f"找不到欄位 {miss}；實際欄位：{list(arr[0])}")
    out = {}
    for x in arr:
        c = str(x[kc]).strip()
        if STOCK.fullmatch(c):
            out[c] = [round(num(x[k]) or 0) for k in (kp, kt, ks)]
    if len(out) < 300 or sum(v[1] for v in out.values()) <= 0:
        raise ValueError(f"只有 {len(out)} 檔或餘額全是 0")
    return out


def same(cur, i, day):
    """cur 第 i 欄和某一天已存的融資餘額，相同的檔數占比（只看 200 張以上；相鄰兩天本來就相同的約一成）"""
    cs = [c for c, v in cur.items() if v[i] > 200 and c in day]
    return sum(cur[c][i] == day[c][0] for c in cs) / len(cs) if len(cs) >= 100 else 0


def when_twse(cur, H, days, now):
    """上市資料沒有日期：今日餘額＝某天已存的 → 就是那天；前日餘額＝某天已存的 → 是下一個交易日。判斷不出來回傳 None，不存"""
    last = sorted(H)[-10:]
    for k in reversed(last):
        if same(cur, 1, H[k]) >= .9:
            return k
    for k in reversed(last):
        if same(cur, 0, H[k]) >= .7:
            nx = next((d for d in days if d > k), None)
            if nx is None:
                print(f"[提醒] 上市融資融券是 {k} 的下一個交易日，但收盤價還沒更新到那天，下次再存")
            return nx
    # 中間漏了一天以上，接不起來：早上跑的一定是前一個交易日；晚上分不出是今天還是昨天，留給早上
    if 5 <= now.hour < 16:
        k = next((d for d in reversed(days) if d < now.date().isoformat()), None)
        if k and k not in H:
            print(f"[提醒] 上市融資融券和已存的接不起來（中間漏了幾天），依時間當成 {k}")
            return k
    print("[提醒] 上市融資融券判斷不出日期，這次不存，早上再試")
    return None


def when_tpex(arr):
    s = re.sub(r"\D", "", str(arr[0].get("Date", "")))       # 民國 1151231 或西元 20261231
    y, r = (int(s[:-4]) + (1911 if len(s) == 7 else 0), s[-4:]) if len(s) in (7, 8) else (0, "")
    return f"{y}-{r[:2]}-{r[2:]}" if y else None


def fetch_margin(get=None, now=None):
    from margin import rget

    def web(u):
        r = rget(u)
        r.raise_for_status()
        return r.json()
    get = get or web
    now = now or dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))
    H = load(MH, {})
    if not H:
        print("[提醒] 讀不到 data/margin-stock.json，不更新，免得把歷史蓋掉")
        return
    P = load(f"{R}/data/prices.json", {"dates": [], "off": []})
    off = set(P.get("off", []))
    days = [x for x in P["dates"] if x not in off]
    for mk, url in (("上市", M_TWSE), ("上櫃", M_TPEX)):
        try:
            arr = get(url)
            cur = m_rows(mk, arr)
            k = when_twse(cur, H, days, now) if mk == "上市" else when_tpex(arr)
            if not k:
                if mk == "上櫃":
                    print(f"[提醒] 上櫃融資融券看不懂日期：{arr[0].get('Date')}")
                continue
            if k not in days:
                print(f"[提醒] {mk}融資融券的日期 {k} 不在收盤價的交易日裡，這次不存")
                continue
            row = {c: [v[1], v[2]] for c, v in cur.items()}
            old = H.setdefault(k, {})
            new = sum(old.get(c) != v for c, v in row.items())
            old.update(row)
            print(f"{k} {mk}融資融券 {len(row)} 檔" + (f"，更新 {new} 檔" if new else "，已存過"))
        except Exception as e:
            print(f"[提醒] {mk}融資融券抓取失敗：{type(e).__name__} {e}")
    for k in sorted(H)[:-KEEP_M]:
        del H[k]
    save(MH, H)
    print(f"融資融券共 {len(H)} 天，兩個市場都有的最新一天是 {full_day(H)}")


def full_day(H):
    """上市、上櫃都到齊的最新一天（只到一個市場時，檔數會少三成以上）"""
    n = max((len(v) for v in H.values()), default=0)
    return max((k for k, v in H.items() if len(v) >= n * .8), default=None)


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
    off = set(P.get("off", []))
    dates = [d for d in P["dates"] if d not in off][-KEEP_M:]
    if not dates:
        sys.exit("沒有籌碼資料")
    pidx = {d: i for i, d in enumerate(P["dates"])}
    weeks = sorted(TD)
    codes = sorted(c for c in set(name) | set(P["c"]) if STOCK.fullmatch(c) and c in P["c"])

    def series(c):
        px = P["c"].get(c, [])
        cl = [px[pidx[d]] if d in pidx and pidx[d] < len(px) else None for d in dates]
        mg, sh = [], []
        for d in dates:
            m = MS.get(d, {}).get(c)
            mg.append(m[0] if m else None)
            sh.append(m[1] if m else None)
        tw = [[w] + TD[w][c] for w in weeks if c in TD[w]]
        return cl, mg, sh, tw

    def last_close(cl):
        return next((x for x in reversed(cl) if x), None)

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
        cl, mg, sh, tw = series(c)
        if not any(cl[-10:]):                            # 近 10 個交易日都沒有收盤價（下市、停牌很久）的不列
            continue
        lc = last_close(cl)
        px = [x for x in P["c"].get(c, []) if x]
        r20 = round((px[-1] / px[-21] - 1) * 100, 1) if len(px) > 21 and px[-21] else None
        dd = round(tw[-1][1] - tw[-2][1], 2) if len(tw) >= 2 else None
        # S：[名稱, 收盤, 20日漲跌%, 3～10 停用（原外資、投信，固定 null，位置留著不動）, 11 融資5日%, 12 融券5日%, 13 千張大戶%, 14 大戶週增減(百分點), 15 股東人數週增減%]
        hp = None
        if len(tw) >= 2 and tw[-2][3]:
            hp = round((tw[-1][3] / tw[-2][3] - 1) * 100, 2)
        S[c] = [name.get(c, c), lc, r20] + [None] * 8 + [chg(mg, 5), chg(sh, 5), tw[-1][1] if tw else None, dd, hp]
        shards.setdefault(c[:2], {})[c] = {"c": cl, "m": mg, "s": sh, "w": tw,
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
    out = {"ix": {d: IX[d] for d in dates if d in IX}, "d": dates[-1], "md": full_day(MS), "tw": weeks[-1] if weeks else None, "S": S,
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
