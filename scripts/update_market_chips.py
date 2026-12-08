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
        d.setdefault("spot", {}); d.setdefault("fut", {})
        return d
    except Exception:
        return {"spot": {}, "fut": {}}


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


def fut_chunk(s, e_):
    """抓一段；若回傳網頁（多半是結尾日還沒公布），把結尾日往前縮，最多縮 7 天。"""
    for back in range(0, 8):
        end = e_ - dt.timedelta(days=back)
        if end < s: break
        r = fut_from_csv(s, end)
        if r is not None:
            return r
        time.sleep(SLEEP)
    return {}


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


def complete(d):
    """一天的期貨資料要三個契約 × 三種身份才算完整。"""
    return all(p in d and all(i in d[p] for i in ("dealer", "trust", "foreign")) for p in ("TX", "MTX", "TMF"))


def main():
    db = load()
    today = dt.datetime.now(TZ).date()
    n_spot = n_fut = 0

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
    if BACKFILL > 0:
        try:
            start = today - dt.timedelta(days=BACKFILL)
            # 期交所一次查詢區間有上限，分段（每段約 1 個月）
            s = start
            while s <= today:
                e_ = min(s + dt.timedelta(days=30), today)
                r = fut_chunk(s, e_)
                for d, v in r.items():
                    if complete(v) and d not in db["fut"]: db["fut"][d] = v; n_fut += 1
                print(f"[期貨 CSV] {s}～{e_} 取得 {len(r)} 天")
                s = e_ + dt.timedelta(days=1); time.sleep(SLEEP)
        except Exception as e:
            print(f"[期貨 CSV] 失敗：{e}")
    print(f"[期貨] 新增 {n_fut} 天，共 {len(db['fut'])} 天")

    db["spot"] = dict(sorted(db["spot"].items())); db["fut"] = dict(sorted(db["fut"].items()))
    db["updated"] = dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
    os.makedirs(os.path.dirname(OUT_JSON) or ".", exist_ok=True)
    json.dump(db, open(OUT_JSON, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    open(OUT_JS, "w", encoding="utf-8").write("window.MC=" + json.dumps(db, ensure_ascii=False, separators=(",", ":")) + ";")
    if not db["spot"] and not db["fut"]:
        print("沒有任何資料（可能來源暫時抓不到，或今天休市）；頁面會顯示「累積中」。")


if __name__ == "__main__":
    main()
