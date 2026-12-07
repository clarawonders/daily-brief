#!/usr/bin/env python3
"""大盤融資與融資維持率（上市）：每天抓證交所融資融券餘額，估算維持率，輸出 margin-data.js 給 margin.html。

  data/margin-history.json = {"YYYY-MM-DD": {"loan": 融資金額餘額(仟元), "bal": 融資餘額(張), "mv": 擔保品市值(元), "cov": 有收盤價的融資餘額占比(%) }}
  第一次執行（天數太少）會往回補約 BACKFILL 個交易日，之後每天只補缺的幾天。

估算方式（不是官方數字）
  融資維持率 ≈ Σ（每檔融資餘額股數 × 當日收盤價） ÷ 融資金額餘額
  融資金額餘額＝證交所「信用交易統計」的「融資金額(仟元)今日餘額」；每檔融資餘額＝「融資融券彙總」各檔今日餘額。
  收盤價取 data/prices.json（只有 4 位數代號，5 位數 ETF 沒有收盤價，會算進 cov 的缺口）。

資料來源：證交所 融資融券餘額 MI_MARGN  https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN
欄位名稱官方偶爾會改，所以用欄位名稱找，找不到會把實際欄位印出來（腳本失敗不影響其他更新）。
本機測試：MARGIN_TWSE_FILE 指到 json、MARGIN_DATE 指定日期，就不連網。
"""
import json, os, re, sys, time, datetime as dt
import requests

HIST = os.environ.get("MARGIN_HIST", "data/margin-history.json")
PRICES = os.environ.get("PRICES_FILE", "data/prices.json")
INDEX = os.environ.get("INDEX_FILE", "revenue-index.js")
OUT = os.environ.get("MARGIN_OUT", "margin-data.js")
KEEP = int(os.environ.get("MARGIN_KEEP", "250"))
BACKFILL = int(os.environ.get("MARGIN_BACKFILL", "65"))
SLEEP = float(os.environ.get("MARGIN_SLEEP", "1.5"))
HDR = {"User-Agent": "Mozilla/5.0"}


def num(s):
    try:
        return float(str(s).replace(",", "").strip())
    except ValueError:
        return None


def jsvar(path):
    t = open(path, encoding="utf-8").read()
    return json.loads(t[t.index("{"):t.rindex("}") + 1])


def clean(s):
    return str(s).replace(" ", "").replace("　", "").replace("\n", "")


def pairs_of(j):
    """把各種版面的 json 整理成 [(fields, data)]"""
    out = []
    for t in j.get("tables") or []:
        if t.get("fields") and t.get("data"):
            out.append((t["fields"], t["data"]))
    for fk, dk in (("fields", "data"), ("creditFields", "creditList")):
        if j.get(fk) and j.get(dk):
            out.append((j[fk], j[dk]))
    return out


def twse_day(d):
    """d: date → {"loan": 仟元, "bal": {代號: 融資今日餘額(張)}}；休市或尚未公布回傳 {}"""
    p = os.environ.get("MARGIN_TWSE_FILE")
    if p:
        j = json.load(open(p, encoding="utf-8"))
    else:
        r = requests.get("https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN",
                         params=dict(date=d.strftime("%Y%m%d"), selectType="ALL", response="json"), timeout=60, headers=HDR)
        r.raise_for_status()
        j = r.json()
    if j.get("stat") not in (None, "OK"):
        return {}
    loan, bal = None, {}
    seen = []
    for fields, data in pairs_of(j):
        f = [clean(x) for x in fields]
        seen.append(fields)
        if f[0] == "項目":
            ti = next((i for i, x in enumerate(f) if "今日餘額" in x), None)
            for row in data:
                if "融資金額" in clean(row[0]) and ti is not None:
                    loan = num(row[ti])
        elif f[0] in ("代號", "股票代號"):
            ti = next((i for i, x in enumerate(f) if x == "今日餘額"), None)
            if ti is None or sum(1 for x in f if x == "今日餘額") < 2:
                sys.exit(f"[錯誤] 融資融券彙總找不到融資／融券各自的「今日餘額」欄位；實際欄位：{fields}")
            for row in data:
                c = str(row[0]).strip()
                v = num(row[ti])               # 第一個「今日餘額」＝融資（單位：交易單位＝張）
                if c and v is not None:
                    bal[c] = v
    if not bal and loan is None:
        return {}
    if loan is None or not bal:
        sys.exit(f"[錯誤] 融資資料不完整（融資金額={loan}，檔數={len(bal)}）；實際欄位：{seen}")
    return {"loan": loan, "bal": bal}


def weekdays_back(end, n):
    d, out = end, []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= dt.timedelta(days=1)
    return sorted(out)


def calc(day, closes):
    """day: twse_day 結果；closes: {代號: 收盤價} → 彙總"""
    tot = sum(day["bal"].values())
    mv = cov = 0.0
    for c, b in day["bal"].items():
        px = closes.get(c)
        if px:
            mv += b * 1000 * px
            cov += b
    return {"loan": day["loan"], "bal": round(tot), "mv": round(mv), "cov": round(cov / tot * 100, 1) if tot else 0}


def main():
    hist = json.load(open(HIST, encoding="utf-8")) if os.path.exists(HIST) else {}
    P = json.load(open(PRICES, encoding="utf-8"))
    idx = {d: i for i, d in enumerate(P["dates"])}
    off = set(P.get("off", []))
    today = dt.date.fromisoformat(os.environ["MARGIN_DATE"]) if os.environ.get("MARGIN_DATE") else dt.date.today()
    want = weekdays_back(today, BACKFILL if len(hist) < 20 else 8)
    offline = bool(os.environ.get("MARGIN_TWSE_FILE"))
    added = 0
    for d in want:
        key = d.isoformat()
        if key in hist or key in off:
            continue
        if key not in idx:
            print(f"{key} 收盤價資料裡沒有這天，略過")
            continue
        try:
            day = twse_day(d)
            if not day:
                print(f"{key} 沒有融資資料（休市或尚未公布）")
            else:
                closes = {c: v[idx[key]] for c, v in P["c"].items() if idx[key] < len(v)}
                hist[key] = calc(day, closes)
                added += 1
                h = hist[key]
                print(f"{key} 融資金額 {h['loan'] / 1e5:.0f} 億、擔保品市值 {h['mv'] / 1e8:.0f} 億、維持率約 {h['mv'] / (h['loan'] * 1000) * 100:.1f}%、價格涵蓋 {h['cov']}%")
        except SystemExit:
            raise
        except Exception as e:
            print(f"[提醒] {key} 抓取失敗：{e}")
        if not offline:
            time.sleep(SLEEP)
    keys = sorted(hist)[-KEEP:]
    hist = {k: hist[k] for k in keys}
    os.makedirs(os.path.dirname(HIST) or ".", exist_ok=True)
    json.dump(hist, open(HIST, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    # 輸出給網頁：加上加權指數（若有）
    ix = {}
    if os.path.exists(INDEX):
        try:
            I = jsvar(INDEX)
            ix = dict(zip(I["d"], I["t"]))
        except Exception as e:
            print("[提醒] 讀不到加權指數，略過：", e)
    days = []
    for k in keys:
        h = hist[k]
        days.append(dict(d=k, loan=round(h["loan"] / 1e5, 1), mv=round(h["mv"] / 1e8, 1), r=round(h["mv"] / (h["loan"] * 1000) * 100, 2),
                         bal=h["bal"], cov=h["cov"], ix=ix.get(k)))
    obj = dict(d=keys[-1] if keys else None, days=days)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("var MG=" + json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + ";")
    print(f"完成：新增 {added} 天，目前共 {len(hist)} 天（{keys[0] if keys else '-'} ～ {keys[-1] if keys else '-'}）")


if __name__ == "__main__":
    main()
