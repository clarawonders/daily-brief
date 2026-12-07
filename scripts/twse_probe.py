"""一次性診斷：現在證交所哪個資料來源已經有「今天」的收盤資料？（不改任何檔案）"""
import datetime as dt, json, requests
HDR = {"User-Agent": "Mozilla/5.0"}
now = dt.datetime.utcnow() + dt.timedelta(hours=8)
today = now.date()
print("台北時間現在", now.strftime("%Y-%m-%d %H:%M"))

def get(name, url, params=None):
    print("\n=====", name, url, params or "")
    try:
        r = requests.get(url, params=params, headers=HDR, timeout=(15, 45))
        print("狀態", r.status_code, "長度", len(r.content))
        return r.json()
    except Exception as e:
        print("失敗：", e)

j = get("A 目前程式用的（openapi STOCK_DAY_ALL）", "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL")
if isinstance(j, list) and j:
    print("筆數", len(j), "第一筆", j[0])

for d in (today, today - dt.timedelta(1)):
    j = get(f"B 官網 MI_INDEX {d}", "https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX",
            dict(date=d.strftime("%Y%m%d"), type="ALLBUT0999", response="json"))
    if isinstance(j, dict):
        print("stat", j.get("stat"), "date", j.get("date"))
        for t in j.get("tables") or []:
            f = t.get("fields") or []
            if "證券代號" in f:
                data = t.get("data") or []
                print("每日收盤行情：欄位", f, "筆數", len(data), "第一筆", data[:1])

j = get("C 官網 STOCK_DAY_ALL", "https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY_ALL", dict(response="json"))
if isinstance(j, dict):
    print("stat", j.get("stat"), "date", j.get("date"), "欄位", j.get("fields"), "筆數", len(j.get("data") or []), "第一筆", (j.get("data") or [None])[:1])
