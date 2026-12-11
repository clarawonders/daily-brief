#!/usr/bin/env python3
"""小台、微台「全市場未平倉量」→ data/oi-total.json、oi-total.js（market.html 讀這個檔）

用途：散戶淨部位 ≈ 全市場總未平倉 − 三大法人部位。期貨多空未平倉口數必相等，
所以「散戶淨多空」＝ −（外資＋投信＋自營商的淨部位），再除以全市場總未平倉口數得到比例。

資料：期交所「期貨每日交易行情」下載（dlFutDataDown，CSV）。
  - 契約 MTX＝小型臺指期貨、TMF＝微型臺指期貨
  - 加總「一般交易時段」各到期月份的「未沖銷契約數」；價差單（到期月份含「/」）不計
  - 平常每天只抓最近 10 天；第一次或要補資料時，手動執行 workflow 並填 backfill_days
失敗不會影響其他更新（workflow 用 continue-on-error）。
"""
import csv, datetime as dt, io, json, os, time
import requests

OUT_JSON = os.environ.get("OI_JSON", "data/oi-total.json")
OUT_JS = os.environ.get("OI_JS", "oi-total.js")
BACKFILL = int(os.environ.get("BACKFILL_DAYS", "0") or 0)
SLEEP = float(os.environ.get("OI_SLEEP", "1.6"))
URL = "https://www.taifex.com.tw/cht/3/dlFutDataDown"
UA = {"user-agent": "Mozilla/5.0 (compatible; daily-brief)", "referer": "https://www.taifex.com.tw/cht/3/dlFutDailyMarketView"}
CONTRACTS = ["MTX", "TMF"]


def num(x):
    try:
        return int(str(x).replace(",", "").strip())
    except Exception:
        return None


def parse(txt, cid):
    """回傳 {日期: 總未平倉}"""
    rows = list(csv.reader(io.StringIO(txt)))
    if not rows:
        return {}
    h = [c.strip() for c in rows[0]]

    def col(*keys):
        for i, c in enumerate(h):
            if any(k in c for k in keys):
                return i
        return None

    ci = dict(d=col("交易日期"), p=col("契約"), m=col("到期月份"), o=col("未沖銷"), s=col("交易時段"))
    if None in (ci["d"], ci["o"]):
        print("欄位對不上，表頭：", h)
        return {}
    out = {}
    for r in rows[1:]:
        if len(r) <= max(v for v in ci.values() if v is not None):
            continue
        if ci["p"] is not None and r[ci["p"]].strip() != cid:
            continue
        if ci["m"] is not None and "/" in r[ci["m"]]:  # 價差單
            continue
        if ci["s"] is not None and "盤後" in r[ci["s"]]:
            continue
        o = num(r[ci["o"]])
        if o is None:
            continue
        d = r[ci["d"]].strip().replace("/", "-")
        if len(d) != 10:
            continue
        out[d] = out.get(d, 0) + o
    return out


def fetch(cid, s, e):
    data = {"down_type": "1", "commodity_id": cid, "commodity_id2": "",
            "queryStartDate": s.strftime("%Y/%m/%d"), "queryEndDate": e.strftime("%Y/%m/%d")}
    r = requests.post(URL, data=data, headers=UA, timeout=60)
    r.raise_for_status()
    raw = r.content
    for enc in ("big5", "utf-8-sig"):
        try:
            txt = raw.decode(enc)
            if "交易日期" in txt:
                return parse(txt, cid)
        except Exception:
            pass
    print(cid, s, e, "讀不到 CSV（可能休市或格式改了），前 80 字：", raw[:80])
    return {}


def main():
    try:
        db = json.load(open(OUT_JSON, encoding="utf-8"))
    except Exception:
        db = {}
    today = dt.date.today()
    span = BACKFILL if BACKFILL > 0 else 10
    start = today - dt.timedelta(days=span)
    n = 0
    cur = start
    while cur <= today:
        end = min(cur + dt.timedelta(days=27), today)
        for cid in CONTRACTS:
            try:
                got = fetch(cid, cur, end)
            except Exception as ex:
                print(cid, cur, end, "失敗：", ex)
                got = {}
            for d, v in got.items():
                if v > 0 and db.setdefault(d, {}).get(cid) != v:
                    db[d][cid] = v
                    n += 1
            time.sleep(SLEEP)
        cur = end + dt.timedelta(days=1)
    db = dict(sorted(db.items()))
    os.makedirs(os.path.dirname(OUT_JSON) or ".", exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, separators=(",", ":"))
    with open(OUT_JS, "w", encoding="utf-8") as f:
        f.write("window.OIT=" + json.dumps(db, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print("更新", n, "筆；共", len(db), "天；最新", max(db) if db else "—")


if __name__ == "__main__":
    main()
