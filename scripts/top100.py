#!/usr/bin/env python3
"""成交值前 100 名的盤後狀態：漲跌結構、新高新低、均線、族群資金、逆勢強勢股、長下影線，並累積每天的歷史。

輸入（都是倉庫裡已有的檔案）：
  revenue-trade.js   最近一個收盤日的成交值、成交量、收盤價、創高旗標、名稱、漲跌幅、產業
  data/prices.json   每天收盤價歷史（最多 250 個交易日）
  revenue-index.js   加權、櫃買指數收盤
另外會再向證交所、櫃買中心各抓一次當日資料，取「開、高、低」（只為了算下影線）；抓不到不影響其他指標。
輸出：
  top100-data.js            var T100={...}   （top100.html 讀這個）
  data/top100-history.json  每天的指標與前 100 名單、開高低收（持續累積，最多 250 天）
本機測試：TWSE_FILE / TPEX_FILE 指到 json 檔就不連網。
"""
import json, os, re, sys, statistics as st
import requests

TRADE = os.environ.get("TRADE_FILE", "revenue-trade.js")
PRICES = os.environ.get("PRICES_FILE", "data/prices.json")
INDEX = os.environ.get("INDEX_FILE", "revenue-index.js")
HIST = os.environ.get("HIST_FILE", "data/top100-history.json")
OUT = os.environ.get("OUT_FILE", "top100-data.js")
MINPRICE = float(os.environ.get("EXT_MIN_PRICE", "30"))   # 前 100 名之外的掃描，股價（元）下限
MINVAL = float(os.environ.get("EXT_MIN_VAL", "1"))   # 前 100 名之外的掃描，成交值（億）下限
TWSE = "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"
TPEX = "https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes"
HDR = {"User-Agent": "Mozilla/5.0"}
KEEP = 250
TOPN = 100
WIN = [20, 60, 120, 240]
K = {"code": ["Code", "SecuritiesCompanyCode", "股票代號"],
     "o": ["OpeningPrice", "Open", "開盤價"], "h": ["HighestPrice", "High", "最高價"], "l": ["LowestPrice", "Low", "最低價"]}

def load_rev():
    """讀 data/history.json（月營收歷史，由 update_revenue.py 維護），算每檔：最新月份、年增、年增連續為正月數、近幾個月連續創高、最新月是否創 13 個月新高、累計年增。
    回傳 {代號: [月份, 年增%, 連正月數, 連續創高月數, 最新月創高(0/1), 累計年增%]}。讀不到就回傳空 dict。"""
    path = os.environ.get("REV_HIST_FILE", "data/history.json")
    if not os.path.exists(path):
        return {}
    try:
        H = json.load(open(path, encoding="utf-8"))
        ym = lambda m: tuple(int(x) for x in m.split("/"))
        months = [m for m in sorted(H, key=ym) if len(H[m]) >= 100][-13:]
        out = {}
        codes = set().union(*[set(H[m]) for m in months]) if months else set()
        for c in codes:
            ser = [(m, H[m][c]) for m in months if c in H[m] and H[m][c][2] is not None]
            if len(ser) < 11:
                continue
            revs = [t[1][2] for t in ser]
            yoys = [t[1][4] for t in ser]
            streak = 0
            for v in reversed(yoys):
                if v is not None and v > 0: streak += 1
                else: break
            hc = 0
            for i in range(len(revs) - 1, 9, -1):      # 該月營收 ≥ 之前所有月份（至少 10 個月可比）
                if revs[i] >= max(revs[:i]): hc += 1
                else: break
            hi = int(len(revs) >= 12 and revs[-1] >= max(revs[:-1]))
            out[c] = [ser[-1][0], yoys[-1], streak, hc, hi, ser[-1][1][6]]
        print("月營收歷史：", len(out), "檔")
        return out
    except Exception as e:
        print("[提醒] 月營收歷史讀取失敗，略過：", e)
        return {}


CHIP_LAST = None


def load_chips():
    global CHIP_LAST
    """讀 data/chip-history.json（chips.py 維護），算每檔：[外資近5日累計, 外資近20日累計, 投信近5日累計, 投信近20日累計, 投信連續買超天數, 可用天數]（單位：張）。"""
    path = os.environ.get("CHIP_HIST_FILE", "data/chip-history.json")
    if not os.path.exists(path):
        return {}
    try:
        H = json.load(open(path, encoding="utf-8"))
        days = sorted(H)[-20:]
        if not days:
            return {}
        out = {}
        codes = set().union(*[set(H[d]) for d in days])
        for c in codes:
            fs = [(H[d][c][0] if c in H[d] else 0) for d in days]
            ts = [(H[d][c][1] if c in H[d] else 0) for d in days]
            tc = 0
            for v in reversed(ts):
                if v > 0: tc += 1
                else: break
            k = lambda a: int(round(sum(a) / 1000))
            out[c] = [k(fs[-5:]), k(fs), k(ts[-5:]), k(ts), tc, len(days)]
        CHIP_LAST = days[-1]
        print("三大法人歷史：", len(out), "檔，", len(days), "天（", days[0], "～", days[-1], "）")
        return out
    except Exception as e:
        print("[提醒] 三大法人歷史讀取失敗，略過：", e)
        return {}


def ma_feat(L, close):
    """均線糾結特徵：20／60／120 日線差距（%）、各均線、20 日線 5 天變化、250 日收盤序列。資料不足回傳 None。"""
    def sma_(n, off=0):
        w = [v for v in L[len(L) - n - off:len(L) - off] if v]
        return sum(w) / len(w) if len(w) >= 0.8 * n else None
    if not close or len(L) < 125:
        return None
    m20, m60, m120, m240, m20b = sma_(20), sma_(60), sma_(120), sma_(240), sma_(20, 5)
    if None in (m20, m60, m120, m20b):
        return None
    mm = [m20, m60, m120]
    out = dict(mg=round((max(mm) - min(mm)) / (sum(mm) / 3) * 100, 1), m20=round(m20, 2), m60=round(m60, 2), m120=round(m120, 2),
               m240=None if m240 is None else round(m240, 2), s20=round((m20 / m20b - 1) * 100, 1))
    last = None; sp = []
    for v in L[-250:]:
        if v: last = v
        sp.append(None if last is None else round(last, 2))
    out["sp"] = sp
    return out


def jsvar(path):
    s = open(path, encoding="utf-8").read()
    return json.loads(s[s.index("{"): s.rindex("}") + 1])

def num(x):
    try:
        v = float(str(x).replace(",", "").strip())
        return v if v > 0 else None
    except ValueError:
        return None

def pick(r, names):
    for n in names:
        if n in r:
            return r[n]
    return None

def load_ohlc():
    """回傳 {代號: (開, 高, 低)}；失敗回傳空 dict"""
    out = {}
    for url, env in ((TWSE, "TWSE_FILE"), (TPEX, "TPEX_FILE")):
        try:
            p = os.environ.get(env)
            if p:
                rows = json.load(open(p, encoding="utf-8"))
            else:
                r = requests.get(url, timeout=60, headers=HDR)
                r.raise_for_status()
                rows = r.json()
            for r in rows:
                c = str(pick(r, K["code"]) or "").strip()
                o, h, l = (num(pick(r, K[k])) for k in ("o", "h", "l"))
                if c and o and h and l:
                    out[c] = (o, h, l)
        except Exception as e:
            print("[提醒] 取開高低失敗，略過下影線：", url, e)
    return out

def load_index_ohlc(D):
    """加權指數當日開高低收（證交所 MI_5MINS_HIST）；失敗回傳 None"""
    try:
        p = os.environ.get("INDEX_OHLC_FILE")
        if p:
            return json.load(open(p, encoding="utf-8"))
        y, m = D[:4], D[5:7]
        r = requests.get(f"https://www.twse.com.tw/rwd/zh/TAIEX/MI_5MINS_HIST?date={y}{m}01&response=json", timeout=40, headers=HDR)
        r.raise_for_status()
        j = r.json()
        want = f"{int(y) - 1911}/{m}/{D[8:10]}"
        for row in j.get("data") or []:
            if str(row[0]).strip() == want:
                o, h, l, c = (num(x) for x in row[1:5])
                if o and h and l and c:
                    return dict(o=o, h=h, l=l, c=c)
    except Exception as e:
        print("[提醒] 取加權指數開高低失敗，略過相對大盤的區間位置：", e)
    return None

def med(a):
    a = [x for x in a if x is not None]
    return round(st.median(a), 2) if a else None

SECRET_ROW_FIELDS = ("mg", "m20", "m60", "m120", "m240", "s20", "rg", "rv", "gp", "rs", "x60")   # 型態篩選用到的指標，不放在公開檔案裡
SECRET_FILE = os.environ.get("PSEC_FILE", "pattern-secret.js")


def split_secret(obj):
    """把型態篩選的結果（100 名外的名單、各檔均線指標、營收）從公開資料拿出來，回傳要加密的內容。"""
    rx = {}
    for r in obj["rows"]:
        d = {k: r.pop(k) for k in SECRET_ROW_FIELDS if k in r}
        if d:
            rx[r["c"]] = d
    ext = obj.get("ext") or []
    obj["ext"] = []
    return {"ext": ext, "rx": rx}


def encrypt_secret(payload, password, iters=200000):
    """先用 gzip 壓縮（z=1；密文沒辦法再壓，先壓才不會讓倉庫每天多長一截）再加密。AES-256-GCM；金鑰由密碼經 PBKDF2-SHA256 產生。瀏覽器端用 WebCrypto 解開。"""
    import base64, gzip
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    salt, iv = os.urandom(16), os.urandom(12)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=iters).derive(password.encode("utf-8"))
    ct = AESGCM(key).encrypt(iv, gzip.compress(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9, mtime=0), None)
    b = lambda x: base64.b64encode(x).decode()
    return {"v": 2, "z": 1, "n": iters, "s": b(salt), "i": b(iv), "c": b(ct)}


def write_secret(payload):
    pwd = os.environ.get("PAGE_PASSWORD", "")
    if not pwd:
        print("[提醒] 沒有設定 PAGE_PASSWORD，型態篩選資料不會發佈（公開檔案裡也已拿掉）")
        return
    try:
        enc = encrypt_secret(payload, pwd)
        with open(SECRET_FILE, "w", encoding="utf-8") as f:
            f.write("var PSEC=" + json.dumps(enc, separators=(",", ":")) + ";")
        print("型態篩選資料已加密：", SECRET_FILE)
    except Exception as e:
        print("[提醒] 加密失敗，型態篩選資料不會發佈：", e)


def appear_stats(day_sets, code):
    """day_sets：由舊到新，每天前 100 名代號的集合。回傳 [連續在榜天數, 近 20 天在榜天數, 近 20 天實際天數]"""
    streak = 0
    for st_ in reversed(day_sets):
        if code in st_:
            streak += 1
        else:
            break
    win = day_sets[-20:]
    return [streak, sum(1 for st_ in win if code in st_), len(win)]


def run():
    TR = jsvar(TRADE)
    D = TR["d"]
    P = json.load(open(PRICES, encoding="utf-8"))
    IX = jsvar(INDEX) if os.path.exists(INDEX) else {"d": [], "t": [], "o": []}
    if P["dates"][-1] != D:
        print("[提醒] 收盤價歷史最後一天", P["dates"][-1], "與成交值日期", D, "不同，仍繼續")
    pct = lambda L: round((L[-1] / L[-2] - 1) * 100, 2) if len(L) >= 2 and L[-2] else None
    tse = pct(IX["t"]) if IX.get("d") and IX["d"][-1] == D else None
    otc = pct(IX["o"]) if IX.get("d") and IX["d"][-1] == D else None
    ohlc = load_ohlc()
    ix = load_index_ohlc(D)
    ipos = round((ix["c"] - ix["l"]) / (ix["h"] - ix["l"]), 2) if ix and ix["h"] > ix["l"] else None

    REV = load_rev()
    CHIP = load_chips()
    cand = [(k, x) for k, x in TR["v"].items() if re.fullmatch(r"[1-9]\d{3}", k) and x[0] is not None and x[5] is not None]
    cand.sort(key=lambda r: -r[1][0])
    top = cand[:TOPN]
    totv = sum(x[0] for _, x in top)
    rows = []
    for k, x in top:
        val, vol, close, flag, name, chg, ind = x
        L = P["c"].get(k, [])
        L2 = [v for v in L if v]
        def back(n):
            return round((close / L[-1 - n] - 1) * 100, 1) if close and len(L) > n and L[-1 - n] else None
        hi240 = max([v for v in L[-240:] if v] or [close or 0])
        dd = round((close / hi240 - 1) * 100, 1) if close and hi240 else None
        nl = 0
        for j, N in enumerate(WIN):
            w = [v for v in L[-N - 1:-1] if v]
            if len(w) >= 0.7 * N and close and close <= min(w) < max(w):
                nl |= 1 << j
        def ma(M):
            w = [v for v in L[-M:] if v]
            return len(w) >= 0.7 * M and close is not None and close > sum(w) / len(w)
        vw = val * 1e8 / (vol * 1000) if vol else None            # 當日均價＝成交值÷成交量
        cv = round((close / vw - 1) * 100, 2) if (close and vw) else None
        r = dict(c=k, n=name, i=ind, val=val, vol=vol, cv=cv, z=close, chg=chg, rel=None if tse is None else round(chg - tse, 2),
                 r5=back(5), r20=back(20), r60=back(60), r120=back(120), r240=back(240), dd=dd, nh=flag, nl=nl, a20=ma(20), a60=ma(60), lu=chg >= 9.5, ld=chg <= -9.5)
        seg120 = [v for v in L[-120:] if v]
        if len(seg120) >= 100:
            r["rg"] = round((max(seg120) / min(seg120) - 1) * 100, 0)
        mf = ma_feat(L, close)
        if mf:
            r.update({kk: vv for kk, vv in mf.items() if kk != "sp"})
            r["sp"] = [None if v is None else round(v, 1 if v >= 100 else 2) for v in mf["sp"]]   # 前 100 名每檔都存一年收盤，給「一年走勢」小圖
        if k in REV:
            r["rv"] = REV[k]
        if k in CHIP:
            r["ch"] = CHIP[k]
        if k in ohlc and close:
            o, h, l = ohlc[k]
            lo_body = min(o, close)
            r["sh"] = round((lo_body - l) / (h - l), 2) if h > l else None
            r["shp"] = round((lo_body - l) / l * 100, 1)
            r["pos"] = round((close - l) / (h - l), 2) if h > l else None
            r["rb"] = round((close / l - 1) * 100, 1)          # 距最低點反彈
            r["pb"] = round((1 - close / h) * 100, 1)          # 距最高點回落
            r["rp"] = None if (ipos is None or r["pos"] is None) else round(r["pos"] - ipos, 2)   # 區間位置減大盤
        rows.append(r)
    n = len(rows)
    up = [r for r in rows if r["chg"] > 0]
    dn = [r for r in rows if r["chg"] < 0]
    rows_sorted = sorted(rows, key=lambda r: -r["val"])
    m = dict(n=n, up=len(up), dn=len(dn), fl=n - len(up) - len(dn),
             wup=round(sum(r["val"] for r in up) / totv * 100, 1) if totv else None,
             wavg=round(sum(r["val"] * r["chg"] for r in rows) / totv, 2) if totv else None,
             eavg=round(st.mean(r["chg"] for r in rows), 2),
             eavg5=round(st.mean(r["chg"] for r in rows_sorted[5:]), 2) if n > 5 else None,
             d5=sum(1 for r in rows if r["chg"] <= -5), u5=sum(1 for r in rows if r["chg"] >= 5),
             top10=round(sum(r["val"] for r in rows_sorted[:10]) / totv * 100, 1) if totv else None,
             totv=round(totv), tse=tse, otc=otc,
             nh=[sum(1 for r in rows if r["nh"] >> j & 1) for j in range(4)],
             nl=[sum(1 for r in rows if r["nl"] >> j & 1) for j in range(4)],
             a20=sum(1 for r in rows if r["a20"]), a60=sum(1 for r in rows if r["a60"]),
             r5=med(r["r5"] for r in rows), r20=med(r["r20"] for r in rows), rel=med(r["rel"] for r in rows),
             w=TR.get("w"), ipos=ipos, avup=sum(1 for r in rows if r["cv"] is not None and r["cv"] > 0))
    # 成交值排名 100 名之外、同樣符合均線糾結條件的股票（只留符合者，附 250 日收盤序列）
    ext = []
    for rk, (k, x) in enumerate(cand[TOPN:], TOPN + 1):
        val, vol, close, flag, name, chg, ind = x
        if val < MINVAL:
            break
        if not close or close < MINPRICE:
            continue
        L = P["c"].get(k, [])
        mf = ma_feat(L, close)
        if not mf or mf["m240"] is None or len(L) < 245 or not L[-241] or not L[-61] or not L[-121]:
            continue
        r60 = (close / L[-61] - 1) * 100; r120 = (close / L[-121] - 1) * 100
        hi240 = max([v for v in L[-240:] if v] or [close])
        dd = (close / hi240 - 1) * 100
        if mf["mg"] <= 9 and close > max(mf["m20"], mf["m60"], mf["m120"], mf["m240"]) and mf["s20"] > 0 \
                and -15 <= r120 <= 25 and r60 <= 20 and dd >= -40:
            seg = [v for v in L[-120:] if v]
            ext.append(dict(c=k, n=name, k=rk, val=val, z=close, chg=chg, mg=mf["mg"], rg=round((max(seg) / min(seg) - 1) * 100, 0), rv=REV.get(k), ch=CHIP.get(k), r60=round(r60, 1), r120=round(r120, 1), dd=round(dd, 1), sp=mf["sp"]))
    # 族群
    g = {}
    for r in rows:
        a = g.setdefault(r["i"] or "其他", dict(i=r["i"] or "其他", cnt=0, v=0.0, vc=0.0))
        a["cnt"] += 1; a["v"] += r["val"]; a["vc"] += r["val"] * r["chg"]
    ind = sorted(({"i": a["i"], "cnt": a["cnt"], "share": round(a["v"] / totv * 100, 1), "avg": round(a["vc"] / a["v"], 2)} for a in g.values()),
                 key=lambda a: -a["share"])
    # 概念分類（data/concepts.json，手動維護；一檔可屬多個概念，所以占比加總會超過 100%）
    con = []
    CF = os.environ.get("CONCEPT_FILE", "data/concepts.json")
    if os.path.exists(CF):
        try:
            cj = json.load(open(CF, encoding="utf-8"))
            for cdef in cj.get("concepts", []):
                cs_ = set(cdef.get("codes", []))
                mem = [r for r in rows if r["c"] in cs_]
                for r in mem:
                    r.setdefault("cc", []).append(cdef["name"])
                if mem:
                    v = sum(r["val"] for r in mem)
                    con.append(dict(k=cdef["name"], cnt=len(mem), share=round(v / totv * 100, 1),
                                    avg=round(sum(r["val"] * r["chg"] for r in mem) / v, 2),
                                    mem=[[r["c"], r["n"], r["chg"]] for r in sorted(mem, key=lambda r: -r["val"])]))
            con.sort(key=lambda a: -a["share"])
            un = [r for r in rows if "cc" not in r]
            if un:
                v = sum(r["val"] for r in un)
                con.append(dict(k="未歸類", cnt=len(un), share=round(v / totv * 100, 1), avg=round(sum(r["val"] * r["chg"] for r in un) / v, 2),
                                mem=[[r["c"], r["n"], r["chg"]] for r in sorted(un, key=lambda r: -r["val"])], un=True))
        except Exception as e:
            print("[提醒] 概念清單讀取失敗，略過：", e)
    # 歷史
    H = json.load(open(HIST, encoding="utf-8")) if os.path.exists(HIST) else {"days": []}
    H["days"] = [x for x in H["days"] if x["d"] != D]
    H["days"].append(dict(d=D, m=m, top=[r["c"] for r in rows_sorted],
                          k=[[r["c"], r.get("sh"), r.get("shp"), r["z"]] for r in rows_sorted]))
    H["days"] = sorted(H["days"], key=lambda x: x["d"])[-KEEP:]
    os.makedirs(os.path.dirname(HIST) or ".", exist_ok=True)
    json.dump(H, open(HIST, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    # 與前一天名單比：新進榜、掉出榜
    chg_list = None
    if len(H["days"]) >= 2:
        a, b = set(H["days"][-2]["top"]), set(H["days"][-1]["top"])
        chg_list = dict(new=sorted(b - a), out=sorted(a - b), turn=len(b - a))
    hist = [dict(d=x["d"], tse=x["m"].get("tse"), a20=x["m"]["a20"], a60=x["m"]["a60"], wup=x["m"]["wup"], rel=x["m"].get("rel"),
                 nh=x["m"]["nh"][0], nl=x["m"]["nl"][0], up=x["m"]["up"], n=x["m"]["n"], top10=x["m"]["top10"]) for x in H["days"] if "m" in x]
    # 上榜備註：tn = [連續在榜天數, 近 20 個交易日內在榜天數, 這個統計實際用了幾天]；歷史不足 2 天時前端不顯示
    day_sets = [set(x["top"]) for x in H["days"]]
    for r in rows_sorted:
        r["tn"] = appear_stats(day_sets, r["c"])
    names = {r["c"]: r["n"] for r in rows}
    obj = dict(d=D, hn=len(H["days"]), hf=H["days"][0]["d"], m=m, rows=rows_sorted, ind=ind, con=con, ext=ext, chd=CHIP_LAST, hist=hist, turn=chg_list, hasohlc=bool(ohlc))
    if chg_list:
        pr = {c: TR["v"][c][4] for c in chg_list["out"] if c in TR["v"]}
        obj["turn"]["names"] = {**names, **pr}
    TN = None
    try:                                                   # 新題材（theme_new.py）：型態篩選排前面用
        from theme_new import Themes
        from longpx import load
        dd_, cc_ = load("2025-06-01"); TN = Themes(dd_, cc_)
        if dd_[-1] != D or TN.d != D: print("[提醒] 新題材：收盤價或主流標記不是", D, "的，這次不標"); TN = None
        else:
            for r in rows_sorted + ext:
                x = TN.new(r["c"], len(dd_) - 1)
                if x: r["nt"] = x
            obj["ntv"] = 1
    except Exception as e:
        TN = None; print("[提醒] 新題材略過：", type(e).__name__, e)
    try:                                                   # 均線糾結表格的族群、大跌日抗跌、近 60 日比加權（算法和週線大底共用）
        import weekly_base as W
        from longpx import load
        d6, c6 = load(f"{int(D[:4]) - 1}-01-01"); tw6 = W.index_line(d6); gm = W.group_marks(D)
        for r in rows_sorted + ext:
            r["gp"] = gm.get(r["c"], [])
            if d6[-1] != D or r["c"] not in c6: continue
            r["rs"] = W.resilience(c6[r["c"]], tw6)
            if r.get("r60") is not None and tw6[-1] and tw6[-61]: r["x60"] = round(r["r60"] - (tw6[-1] / tw6[-61] - 1) * 100, 1)
    except Exception as e:
        print("[提醒] 族群、抗跌欄位略過：", type(e).__name__, e)
    sec = split_secret(obj)
    try:                                                   # 週線大底名單（weekly_base.py），和型態篩選一起加密
        import weekly_base
        sec["wb"] = weekly_base.build(TR, REV, CHIP)
        for r in (sec["wb"] or {}).get("rows", []) if TN else []:
            x = TN.new(r["c"], len(TN.D) - 1)
            if x: r["nt"] = x
    except Exception as e:
        print("[提醒] 週線大底略過：", type(e).__name__, e)
    write_secret(sec)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("var T100=" + json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + ";")
    print("OK", D, "前", n, "名；歷史", len(H["days"]), "天；開高低", len(ohlc), "檔")

def live_t1():
    """戰情室「成交值前 100 vs 大盤」：每天前 100 名等權平均漲跌 − 加權漲跌（百分點）、贏大盤檔數比例，寫進 live-meta.js 的 t1。"""
    P = json.load(open("data/prices.json", encoding="utf-8"))
    ix = json.load(open("data/index.json", encoding="utf-8"))["t"]
    ds, C = P["dates"], P["c"]
    out = []
    for x in json.load(open(HIST, encoding="utf-8"))["days"][-30:]:
        if x["d"] not in ds or ds.index(x["d"]) < 1:
            continue
        j = ds.index(x["d"])
        a, b = ix.get(ds[j]), ix.get(ds[j - 1])
        if not a or not b:
            continue
        r = [C[c][j] / C[c][j - 1] - 1 for c in x["top"] if c in C and C[c][j] and C[c][j - 1]]
        r = [v for v in r if abs(v) <= 0.105]          # 除權息／減資等異常不計
        if len(r) < 80:
            continue
        t = a / b - 1
        out.append([x["d"], round((sum(r) / len(r) - t) * 100, 2), round(sum(v > t for v in r) / len(r) * 100)])
    s = open("live-meta.js", encoding="utf-8").read()
    L = json.loads(s[s.index("{"):s.rindex("}") + 1])
    L["t1"] = out
    cnt = {}                                            # 近 20 個交易日各股上榜天數：戰情室「今天新進榜」用來排除常客
    for x in json.load(open(HIST, encoding="utf-8"))["days"][-20:]:
        for c in x["top"]:
            cnt[c] = cnt.get(c, 0) + 1
    L["tc"] = cnt
    L["tl"] = {x["d"]: x["top"] for x in json.load(open(HIST, encoding="utf-8"))["days"][-8:]}   # 近 8 天名單，回看走勢用
    open("live-meta.js", "w", encoding="utf-8").write("window.LM=" + json.dumps(L, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print("成交值前 100 vs 大盤：", len(out), "天，最新", out[-1] if out else None)


if __name__ == "__main__":
    run()
    try:
        live_t1()
    except Exception as e:
        print("[提醒] 成交值前 100 vs 大盤略過：", type(e).__name__, e)
