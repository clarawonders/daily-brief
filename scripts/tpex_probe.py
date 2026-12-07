"""一次性診斷：印出櫃買中心幾個可能的融資端點長什麼樣子（不改任何檔案）。"""
import json, re, requests, datetime as dt
HDR = {"User-Agent": "Mozilla/5.0"}
d = dt.date.today()
while d.weekday() >= 5 or d == dt.date.today():
    d -= dt.timedelta(1)
roc = f"{d.year-1911}/{d.month:02d}/{d.day:02d}"
iso = d.strftime("%Y/%m/%d")
print("測試日期", d)

def show(name, url, params=None):
    print("\n=====", name, url, params)
    try:
        r = requests.get(url, params=params, headers=HDR, timeout=60)
        print("狀態", r.status_code, "類型", r.headers.get("content-type"), "長度", len(r.content))
        try:
            j = r.json()
        except Exception:
            print("不是 JSON，前 300 字：", r.text[:300].replace("\n", " "))
            return
        if isinstance(j, dict):
            print("頂層欄位", list(j.keys()))
            for t in (j.get("tables") or [])[:4]:
                print(" 表格鍵", list(t.keys()), "欄位", t.get("fields"))
                data = t.get("data") or []
                print(" 筆數", len(data), "前2筆", data[:2], "最後2筆", data[-2:])
                for k in t:
                    if k not in ("fields", "data"):
                        print("  其他欄位", k, "=", str(t[k])[:300])
            for k in j:
                if k not in ("tables",):
                    print(" ", k, "=", str(j[k])[:200])
        else:
            print("列表長度", len(j), "前2筆", j[:2])
    except Exception as e:
        print("失敗：", e)

show("A 已用的端點（舊網址）", "https://www.tpex.org.tw/web/stock/margin_trading/margin_balance/margin_bal_result.php", dict(l="zh-tw", o="json", d=roc))
show("B 信用交易統計（舊網址猜測）", "https://www.tpex.org.tw/web/stock/margin_trading/margin_mid/margin_mid_result.php", dict(l="zh-tw", o="json", d=roc))
show("C 新站 融資融券餘額", "https://www.tpex.org.tw/www/zh-tw/margin/balance", dict(date=iso, id="", response="json"))
show("D 新站 信用交易統計", "https://www.tpex.org.tw/www/zh-tw/margin/trading", dict(date=iso, id="", response="json"))
print("\n===== OpenAPI 清單中跟融資／信用有關的路徑")
try:
    r = requests.get("https://www.tpex.org.tw/openapi/swagger.json", headers=HDR, timeout=60)
    sw = r.json()
    for p, v in sw.get("paths", {}).items():
        txt = json.dumps(v, ensure_ascii=False)
        if re.search(r"margin|融資|信用|券", p + txt, re.I):
            print(p, "|", str(next(iter(v.values())).get("summary", ""))[:80])
except Exception as e:
    print("失敗：", e)
