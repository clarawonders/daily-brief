#!/usr/bin/env python3
"""每日更新「最近一個交易日」的成交值、成交量，輸出 revenue-trade.js。

資料來源（官方開放資料，免金鑰）：
  上市：證交所  https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL
  上櫃：櫃買中心 https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes
輸出：revenue-trade.js  →  var TR={d:'2026-12-05',v:{'2330':[成交值(億),成交量(張)],...}};

本機測試：把 TWSE_FILE / TPEX_FILE 環境變數指到 json 檔，就不會連網。
"""
import json, os, sys, datetime as dt
import requests

TWSE = "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"
TPEX = "https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes"
OUT = os.environ.get("OUT_FILE", "revenue-trade.js")

# 欄位名稱可能因官方調整而改變，這裡列出每個欄位可能的名稱，找到第一個存在的就用。
KEYS = {
    "code":   ["Code", "SecuritiesCompanyCode", "股票代號", "代號"],
    "date":   ["Date", "日期"],
    "volume": ["TradeVolume", "TradingShares", "成交股數", "成交數量"],
    "value":  ["TradeValue", "TransactionAmount", "TradingAmount", "成交金額", "成交值"],
}

def load(url, local_env):
    p = os.environ.get(local_env)
    if p:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    r = requests.get(url, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    return r.json()

def pick(row, names):
    for n in names:
        if n in row:
            return row[n]
    return None

def num(s):
    try:
        return float(str(s).replace(",", "").strip())
    except ValueError:
        return None

def roc_to_iso(s):
    """'1151205' 或 '115/12/05' 或 '20261205' → '2026-12-05'"""
    s = str(s).replace("/", "").replace("-", "").strip()
    if len(s) == 7:   # 民國
        return f"{int(s[:3]) + 1911}-{s[3:5]}-{s[5:7]}"
    if len(s) == 8:
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    return None

def parse(rows, label):
    if not rows:
        sys.exit(f"[錯誤] {label} 沒有資料")
    first = rows[0]
    missing = [k for k in ("code", "volume", "value") if pick(first, KEYS[k]) is None]
    if missing:
        sys.exit(f"[錯誤] {label} 找不到欄位 {missing}；實際欄位：{list(first.keys())}")
    out, date = {}, None
    for r in rows:
        code = str(pick(r, KEYS["code"]) or "").strip()
        v, a = num(pick(r, KEYS["volume"])), num(pick(r, KEYS["value"]))
        if not code or v is None or a is None:
            continue
        out[code] = [round(a / 1e8, 2), round(v / 1000)]   # 億元、張
        date = date or roc_to_iso(pick(r, KEYS["date"]) or "")
    print(f"{label}: {len(out)} 檔，日期 {date}")
    return out, date

def main():
    a, da = parse(load(TWSE, "TWSE_FILE"), "上市")
    b, db = parse(load(TPEX, "TPEX_FILE"), "上櫃")
    if len(a) < 800 or len(b) < 500:
        sys.exit(f"[錯誤] 檔數太少（上市 {len(a)}、上櫃 {len(b)}），不覆蓋舊檔")
    if da and db and da != db:
        print(f"[警告] 上市日期 {da} 與上櫃日期 {db} 不同，以較早者為準")
    d = min(x for x in (da, db) if x)
    v = {**b, **a}
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("var TR=" + json.dumps({"d": d, "v": v}, ensure_ascii=False, separators=(",", ":")) + ";")
    print(f"已寫入 {OUT}：{len(v)} 檔，交易日 {d}")

if __name__ == "__main__":
    main()
