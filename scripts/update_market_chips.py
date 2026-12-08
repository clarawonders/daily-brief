# -*- coding: utf-8 -*-
"""
大盤籌碼：三大法人現貨買賣超（證交所）＋ 期貨三大法人未平倉（期交所：臺股期貨／小型臺指／微型臺指）。
- 歷史累積在 data/market-chips.json，頁面讀 market-chips.js（同內容，window.MC）。
- 抓不到就略過，不會讓 workflow 失敗；已存的資料不會被覆蓋成較少。
- 環境變數 BACKFILL_DAYS：往前回補幾個日曆天（預設 0＝只抓今天；第一次可手動跑 90）。
"""
import os, io, re, csv, json, time, datetime as dt
import requests

OUT_JSON = os.environ.get("MC_JSON", "data/market-chips.json")
OUT_JS = os.environ.get("MC_JS", "market-chips.js")
BACKFILL = int(os.environ.get("BACKFILL_DAYS", "0") or 0)
UA = {"User-Agent": "Mozilla/5.0 (compatible; daily-brief-bot)"}
TZ = dt.timezone(dt.timedelta(hours=8))
SLEEP = float(os.environ.get("MC_SLEEP", "1.6"))

PRODUCTS = {"臺股期貨": "TX", "台股期貨": "TX", "小型臺指期貨": "MTX", "小型台指期貨": "MTX",
            "微型臺指期貨": "TMF", "微型台指期貨": "TMF"}
IDENT = {"自營商": "dealer", "投信": "trust", "外資及陸資": "foreign", "外資": "foreign"}


def num(x):
    if x is None: return None
    s = str(x).replace(",", "").replace("　", "").strip()
    if s in ("", "-", "--"): return None
    try:
        v = float(s)
        return int(v) if v == int(v) else v
    except ValueError:
        return None


def load():
    try:
        d = json.load(open(OUT_JSON, encoding="utf-8"))
        d.setdefault("spot", {}); d.setdefault("fut", {}); d.setdefault("lg", {}); d.setdefault("idx", {})
        return d
    except Exception:
        return {"spot": {}, "fut": {}, "lg": {}, "idx": {}}


# ---------- 現貨：證交所 三大法人買賣金額統計表 ----------
def fetch_spot(day):
    u = "https://www.twse.com.tw/rwd/zh/fund/BFI82U"
    r = requests.get(u, params={"type": "day", "dayDate": day.strftime("%Y%m%d"), "response": "json"},
                     headers=UA, timeout=30)
    r.raise_for_status()
    j = r.json()
    if j.get("stat") != "OK" or not j.get("data"):
        return None
    return parse_spot(j["data"])


def parse_spot(rows):
    """回傳 {key: 買賣差額(元)}；key: dealer_self, dealer_hedge, trust, foreign, foreign_dealer, total"""
    out = {}
    for r in rows:
        name = str(r[0]).replace(" ", "")
        diff = num(r[3])
        if diff is None: continue
        if name.startswith("自營商") and "自行" in name: out["dealer_self"] = diff
        elif name.startswith("自營商") and "避險" in name: out["dealer_hedge"] = diff
        elif name.startswith("投信"): out["trust"] = diff
        elif name.startswith("外資及陸資"): out["foreign"] = diff
        elif name.startswith("外資自營商"): out["foreign_dealer"] = diff
        elif name.startswith("合計"): out["total"] = diff
    need = {"dealer_self", "dealer_hedge", "trust", "foreign", "total"}
    return out if need <= set(out) else None


# ---------- 期貨：期交所 三大法人－區分各期貨契約 ----------
def fut_from_openapi():
    """最新一個交易日（openapi）。欄位名稱用關鍵字比對，避免因大小寫／括號不同而失敗。"""
    u = "https://openapi.taifex.com.tw/v1/MarketDataOfMajorInstitutionalTradersDetailsOfFuturesContractsBytheDate"
    r = requests.get(u, headers={**UA, "accept": "application/json"}, timeout=30)
    r.raise_for_status()
    arr = r.json()
    res = {}
    for it in arr:
        keys = list(it.keys())
        def pick(*must):
            for k in keys:
                kk = k.replace(" ", "").lower()
                if all(m in kk for m in must): return it[k]
            return None
        item = str(pick("item") or "").strip()
        con = str(pick("contract") or "").strip()
        date = str(pick("date") or "").strip()
        p, i = PRODUCTS.get(con), IDENT.get(item)
        if not (p and i and re.fullmatch(r"\d{8}", date)): continue
        # 若有多組 OpenInterest 欄位（口數／契約金額），優先取名稱最短、不含 amount 的
        cand = [k for k in keys if "openinterest" in k.replace(" ", "").lower() and "amount" not in k.lower() and "value" not in k.lower()]
        def by(tag):
            for k in cand:
                if tag in k.lower(): return it[k]
            return None
        lg, sh, nt = by("long"), by("short"), by("net")
        if lg is None or sh is None: continue
        d = f"{date[:4]}-{date[4:6]}-{date[6:]}"
        res.setdefault(d, {}).setdefault(p, {})[i] = {"l": num(lg), "s": num(sh), "n": num(nt) if nt is not None else num(lg) - num(sh)}
    return res


def fut_from_csv(start, end):
    """期交所下載（區間）。CSV 為 Big5。回傳 None 代表伺服器回的是網頁（通常是查詢區間含尚未公布的日期）。"""
    u = "https://www.taifex.com.tw/cht/3/futContractsDateDown"
    data = {"queryStartDate": start.strftime("%Y/%m/%d"), "queryEndDate": end.strftime("%Y/%m/%d"), "commodityId": ""}
    r = requests.post(u, data=data, headers=UA, timeout=60)
    r.raise_for_status()
    txt = None
    for enc in ("big5", "cp950", "utf-8-sig"):
        try:
            txt = r.content.decode(enc); break
        except Exception:
            txt = None
    if not txt: return {}
    if txt.lstrip().startswith("<"):
        m = re.search(r"<title>(.*?)</title>", txt, re.S | re.I)
        body = re.sub(r"<[^>]+>", " ", txt); body = re.sub(r"\s+", " ", body).strip()
        print(f"[期貨 CSV] {start}～{end} 回傳網頁而非 CSV：{(m.group(1).strip() if m else '')[:60]} ｜ {body[:160]}")
        return None
    return parse_fut_csv(txt)


def parse_fut_csv(txt):
    rows = list(csv.reader(io.StringIO(txt)))
    if not rows: return {}
    head = [h.strip() for h in rows[0]]
    def col(*names):
        for n in names:
            for i, h in enumerate(head):
                if n in h: return i
        return None
    ci = {"date": col("日期"), "prod": col("商品名稱"), "id": col("身份別"),
          "ol": col("多方未平倉口數"), "os": col("空方未平倉口數"), "on": col("多空未平倉口數淨額")}
    if None in (ci["date"], ci["prod"], ci["id"], ci["ol"], ci["os"]):
        print("[期貨 CSV] 欄位名稱對不上，表頭：", head); return {}
    res = {}
    for r in rows[1:]:
        if len(r) <= max(v for v in ci.values() if v is not None): continue
        p = PRODUCTS.get(r[ci["prod"]].strip()); i = IDENT.get(r[ci["id"]].strip())
        m = re.match(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", r[ci["date"]].strip())
        if not (p and i and m): continue
        d = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
        lg, sh = num(r[ci["ol"]]), num(r[ci["os"]])
        if lg is None or sh is None: continue
        nt = num(r[ci["on"]]) if ci["on"] is not None else None
        res.setdefault(d, {}).setdefault(p, {})[i] = {"l": lg, "s": sh, "n": nt if nt is not None else lg - sh}
    return res



# ---------- 加權指數收盤：證交所 每日市場成交資訊（月） ----------
def roc_date(x):
    m = re.match(r"\s*(\d{2,3})[/-](\d{1,2})[/-](\d{1,2})", str(x))
    if not m: return None
    return f"{int(m.group(1)) + 1911}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"


def fetch_idx_month(first_day):
    u = "https://www.twse.com.tw/rwd/zh/afterTrading/FMTQIK"
    r = requests.get(u, params={"date": first_day.strftime("%Y%m01"), "response": "json"}, headers=UA, timeout=30)
    r.raise_for_status()
    j = r.json()
    if j.get("stat") != "OK" or not j.get("data"): return {}
    fields = [str(f) for f in j.get("fields", [])]
    ci = next((i for i, f in enumerate(fields) if "加權" in f), None)
    if ci is None: ci = 4
    out = {}
    for row in j["data"]:
        d = roc_date(row[0]); v = num(row[ci]) if len(row) > ci else None
        if d and v: out[d] = v
    return out


# ---------- 大額交易人未沖銷部位（臺股期貨）：前五大、前十大、前五特法、前十特法 ----------
def lg_records_from_openapi():
    u = "https://openapi.taifex.com.tw/v1/OpenInterestOfLargeTradersFutures"
    r = requests.get(u, headers={**UA, "accept": "application/json"}, timeout=30)
    r.raise_for_status()
    arr = r.json()
    recs = []
    for it in arr:
        def pick(*must):
            for k in it:
                kk = k.replace(" ", "").replace("_", "").lower()
                if all(m in kk for m in must): return it[k]
            return None
        date = str(pick("date") or "").strip()
        recs.append({"date": date, "contract": str(pick("contract") if pick("contract") is not None else "").strip(),
                     "month": str(pick("month") or pick("settle") or "").strip(),
                     "type": str(pick("type") or pick("trader") or "").strip(),
                     "b5": num(pick("top5buy") if pick("top5buy") is not None else pick("5", "buy")),
                     "s5": num(pick("top5sell") if pick("top5sell") is not None else pick("5", "sell")),
                     "b10": num(pick("top10buy") if pick("top10buy") is not None else pick("10", "buy")),
                     "s10": num(pick("top10sell") if pick("top10sell") is not None else pick("10", "sell"))})
    if arr and not any(x["b5"] is not None for x in recs):
        print("[大額 openapi] 欄位對不上，第一筆內容：", json.dumps(arr[0], ensure_ascii=False)[:400])
    return recs


def lg_records_from_csv_text(txt):
    rows = list(csv.reader(io.StringIO(txt)))
    if not rows: return []
    head = [h.strip() for h in rows[0]]
    def find(*keys, avoid=("%", "百分", "比")):
        for i, h in enumerate(head):
            if all(k in h for k in keys) and not any(a in h for a in avoid): return i
        return None
    ci = {"date": find("日期"), "contract": find("商品"), "month": find("月份") if find("月份") is not None else find("到期"),
          "type": find("交易人類別"), "b5": find("前五大", "買"), "s5": find("前五大", "賣"),
          "b10": find("前十大", "買"), "s10": find("前十大", "賣")}
    if None in ci.values():
        print("[大額 CSV] 欄位名稱對不上，表頭：", head); return []
    recs = []
    for r in rows[1:]:
        if len(r) <= max(ci.values()): continue
        d = roc_date(r[ci["date"]]) or re.sub(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", lambda m: f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}", r[ci["date"]].strip())
        recs.append({"date": d, "contract": r[ci["contract"]].strip(), "month": r[ci["month"]].strip(), "type": r[ci["type"]].strip(),
                     "b5": num(r[ci["b5"]]), "s5": num(r[ci["s5"]]), "b10": num(r[ci["b10"]]), "s10": num(r[ci["s10"]])})
    return recs


def lg_csv(start, end):
    u = "https://www.taifex.com.tw/cht/3/largeTraderFutDown"
    data = {"queryStartDate": start.strftime("%Y/%m/%d"), "queryEndDate": end.strftime("%Y/%m/%d"), "contractId": "TX"}
    r = requests.post(u, data=data, headers=UA, timeout=60)
    r.raise_for_status()
    txt = None
    for enc in ("big5", "cp950", "utf-8-sig"):
        try:
            txt = r.content.decode(enc); break
        except Exception:
            txt = None
    if not txt: return {}
    if txt.lstrip().startswith("<"):
        m = re.search(r"<title>(.*?)</title>", txt, re.S | re.I)
        body = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", txt)).strip()
        print(f"[大額 CSV] {start}～{end} 回傳網頁而非 CSV：{(m.group(1).strip() if m else '')[:60]} ｜ {body[:160]}")
        return None
    return lg_aggregate(lg_records_from_csv_text(txt))


def lg_aggregate(recs):
    """只留臺股期貨（TX）；每天取：近月（最小的 6 位數到期月）與所有月份，各含 全部交易人 a、特定法人 s：[前5買,前5賣,前10買,前10賣]"""
    by = {}
    for x in recs:
        c = x["contract"].replace(" ", "")
        if not (c in ("TX", "臺股期貨", "台股期貨") or c.startswith("TX") and len(c) <= 3): continue
        dd = (x["date"] or "").strip()
        if re.fullmatch(r"\d{8}", dd): dd = f"{dd[:4]}-{dd[4:6]}-{dd[6:]}"
        elif re.fullmatch(r"\d{7}", dd): dd = f"{int(dd[:3]) + 1911}-{dd[3:5]}-{dd[5:]}"
        x = {**x, "date": dd}
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", dd): continue
        if None in (x["b5"], x["s5"], x["b10"], x["s10"]): continue
        t = x["type"].replace(" ", "")
        kind = "s" if (t in ("1", "特定法人") or "特定" in t) else "a" if (t in ("0", "全部", "全市場") or "全" in t or t == "") else None
        if kind is None: continue
        m = x["month"].replace(" ", "")
        if "所有" in m or "全部" in m or m.startswith("999999") or m.upper() == "ALL": key = "t"
        elif re.fullmatch(r"\d{6}", m): key = m
        else: continue
        by.setdefault(x["date"], {}).setdefault(key, {})[kind] = [x["b5"], x["s5"], x["b10"], x["s10"]]
    out = {}
    for d, mm in by.items():
        months = sorted(k for k in mm if k != "t")
        v = {}
        if months and "a" in mm[months[0]] and "s" in mm[months[0]]: v["m"] = months[0]; v["n"] = mm[months[0]]
        if "t" in mm: v["t"] = mm["t"]
        if "n" in v: out[d] = v
    return out


def chunked(fn, s, e_):
    """抓一段；若回傳網頁（多半是結尾日還沒公布），把結尾日往前縮，最多縮 7 天。"""
    for back in range(0, 8):
        end = e_ - dt.timedelta(days=back)
        if end < s: break
        r = fn(s, end)
        if r is not None: return r
        time.sleep(SLEEP)
    return {}


def complete(d):
    """一天的期貨資料要三個契約 × 三種身份才算完整。"""
    return all(p in d and all(i in d[p] for i in ("dealer", "trust", "foreign")) for p in ("TX", "MTX", "TMF"))


def main():
    db = load()
    today = dt.datetime.now(TZ).date()
    n_spot = n_fut = 0
    # 期貨、大額每次至少回看 7 天：openapi 只給「最新一天」，若當天資料較晚公布，隔天就會漏掉一天
    EFF = max(BACKFILL, 7)

    # 現貨
    days = [today - dt.timedelta(days=k) for k in range(0, BACKFILL + 1)]
    for d in days:
        if d.weekday() >= 5: continue
        key = d.isoformat()
        if key in db["spot"]: continue
        try:
            v = fetch_spot(d)
        except Exception as e:
            print(f"[現貨] {key} 失敗：{e}"); v = None
        if v: db["spot"][key] = v; n_spot += 1
        time.sleep(SLEEP)
    print(f"[現貨] 新增 {n_spot} 天，共 {len(db['spot'])} 天")

    # 期貨：先試 openapi（最新日），回補時再試 CSV 區間
    try:
        r = fut_from_openapi()
        for d, v in r.items():
            if complete(v) and d not in db["fut"]: db["fut"][d] = v; n_fut += 1
        print(f"[期貨 openapi] 取得 {len(r)} 天")
    except Exception as e:
        print(f"[期貨 openapi] 失敗：{e}")
    if EFF > 0:
        try:
            start = today - dt.timedelta(days=EFF)
            # 期交所一次查詢區間有上限，分段（每段約 1 個月）
            s = start
            while s <= today:
                e_ = min(s + dt.timedelta(days=30), today)
                r = chunked(fut_from_csv, s, e_)
                for d, v in r.items():
                    if complete(v) and d not in db["fut"]: db["fut"][d] = v; n_fut += 1
                print(f"[期貨 CSV] {s}～{e_} 取得 {len(r)} 天")
                s = e_ + dt.timedelta(days=1); time.sleep(SLEEP)
        except Exception as e:
            print(f"[期貨 CSV] 失敗：{e}")
    print(f"[期貨] 新增 {n_fut} 天，共 {len(db['fut'])} 天")


    # 大額交易人（臺股期貨）
    n_lg = 0
    try:
        r = lg_aggregate(lg_records_from_openapi())
        for d, v in r.items():
            if d not in db["lg"]: db["lg"][d] = v; n_lg += 1
        print(f"[大額 openapi] 取得 {len(r)} 天")
    except Exception as e:
        print(f"[大額 openapi] 失敗：{e}")
    if EFF > 0:
        try:
            s = today - dt.timedelta(days=EFF)
            while s <= today:
                e_ = min(s + dt.timedelta(days=30), today)
                r = chunked(lg_csv, s, e_)
                for d, v in r.items():
                    if d not in db["lg"]: db["lg"][d] = v; n_lg += 1
                print(f"[大額 CSV] {s}～{e_} 取得 {len(r)} 天")
                s = e_ + dt.timedelta(days=1); time.sleep(SLEEP)
        except Exception as e:
            print(f"[大額 CSV] 失敗：{e}")
    print(f"[大額] 新增 {n_lg} 天，共 {len(db['lg'])} 天")

    # 加權指數收盤（逐月）
    n_ix = 0
    try:
        first = (today - dt.timedelta(days=BACKFILL)).replace(day=1)
        cur = today.replace(day=1)
        while first <= cur:
            for d, v in fetch_idx_month(first).items():
                if db["idx"].get(d) != v: db["idx"][d] = v; n_ix += 1
            first = (first.replace(day=28) + dt.timedelta(days=4)).replace(day=1); time.sleep(SLEEP)
    except Exception as e:
        print(f"[加權指數] 失敗：{e}")
    print(f"[加權指數] 新增／更新 {n_ix} 天，共 {len(db['idx'])} 天")

    for k in ("spot", "fut", "lg", "idx"): db[k] = dict(sorted(db[k].items()))
    db["updated"] = dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
    os.makedirs(os.path.dirname(OUT_JSON) or ".", exist_ok=True)
    json.dump(db, open(OUT_JSON, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    open(OUT_JS, "w", encoding="utf-8").write("window.MC=" + json.dumps(db, ensure_ascii=False, separators=(",", ":")) + ";")
    if not db["spot"] and not db["fut"] and not db["lg"]:
        print("沒有任何資料（可能來源暫時抓不到，或今天休市）；頁面會顯示「累積中」。")


if __name__ == "__main__":
    main()
