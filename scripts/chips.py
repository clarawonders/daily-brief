#!/usr/bin/env python3
"""三大法人買賣超（外資、投信）：每天抓上市＋上櫃，存進 data/chip-history.json。

  data/chip-history.json  = {"YYYY-MM-DD": {"代號": [外資買賣超(股), 投信買賣超(股)]}}  只留最近 KEEP 個交易日
  第一次執行（檔案不存在或天數太少）會自動往回補約 BACKFILL 個交易日，之後每天只補缺的日子。

資料來源（官方公開資料）
  上市：證交所 三大法人買賣超日報 T86       https://www.twse.com.tw/rwd/zh/fund/T86
  上櫃：櫃買中心 三大法人買賣超日報          https://www.tpex.org.tw/web/stock/3insti/daily_trade/3itrade_hedge_result.php
外資＝外資及陸資買賣超股數（不含外資自營商）；投信＝投信買賣超股數。單位是「股」。

欄位名稱官方偶爾會改，所以上市用欄位名稱找、上櫃用固定位置並檢查；找不到會把實際欄位印出來，
整個腳本失敗不會影響其他更新（workflow 用 continue-on-error）。

本機測試：設定 CHIP_TWSE_FILE / CHIP_TPEX_FILE 指到 json 檔、CHIP_DATE 指定日期（YYYY-MM-DD），就不會連網。
"""
import json, os, sys, time, datetime as dt
import requests

HIST = os.environ.get("CHIP_HIST_FILE", "data/chip-history.json")
KEEP = int(os.environ.get("CHIP_KEEP", "130"))      # 約半年（個股籌碼頁時間軸）
BACKFILL = int(os.environ.get("CHIP_BACKFILL", "145"))  # 歷史不足時往回補幾個平日
SLEEP = float(os.environ.get("CHIP_SLEEP", "1.2"))
UA = {"User-Agent": "Mozilla/5.0"}


def num(s):
    try:
        return int(float(str(s).replace(",", "").strip()))
    except ValueError:
        return None


def get_json(url, params=None):
    r = requests.get(url, params=params, timeout=60, headers=UA)
    r.raise_for_status()
    return r.json()


def twse_day(d):
    """d: datetime.date → {代號: [外資, 投信]}；休市日回傳 {}"""
    p = os.environ.get("CHIP_TWSE_FILE")
    j = json.load(open(p, encoding="utf-8")) if p else get_json(
        "https://www.twse.com.tw/rwd/zh/fund/T86", dict(date=d.strftime("%Y%m%d"), selectType="ALLBUT0999", response="json"))
    if j.get("stat") not in (None, "OK"):
        return {}
    tables = j.get("tables")
    if tables:                       # 新格式：tables 裡找第一個有 fields 的
        t = next((x for x in tables if x.get("fields") and x.get("data")), None)
        fields, data = (t["fields"], t["data"]) if t else ([], [])
    else:
        fields, data = j.get("fields", []), j.get("data", [])
    if not data:
        return {}
    clean = lambda s: str(s).replace(" ", "").replace("　", "")
    f = [clean(x) for x in fields]
    fi = next((i for i, x in enumerate(f) if "買賣超" in x and ("外陸資" in x or "外資及陸資" in x) and "自營" not in x.replace("不含外資自營商", "")), None)
    ti = next((i for i, x in enumerate(f) if "投信買賣超" in x), None)
    if fi is None or ti is None:
        sys.exit(f"[錯誤] 上市 T86 找不到外資／投信買賣超欄位；實際欄位：{fields}")
    out = {}
    for row in data:
        c = str(row[0]).strip()
        a, b = num(row[fi]), num(row[ti])
        if c and a is not None and b is not None:
            out[c] = [a, b]
    return out


def tpex_day(d):
    p = os.environ.get("CHIP_TPEX_FILE")
    if p:
        j = json.load(open(p, encoding="utf-8"))
    else:
        roc = f"{d.year - 1911}/{d.month:02d}/{d.day:02d}"
        j = get_json("https://www.tpex.org.tw/web/stock/3insti/daily_trade/3itrade_hedge_result.php",
                     dict(l="zh-tw", o="json", se="EW", t="D", d=roc))
    rows = j.get("aaData")
    if rows is None and j.get("tables"):
        rows = j["tables"][0].get("data")
    if not rows:
        return {}
    out = {}
    for row in rows:
        if len(row) < 14:
            sys.exit(f"[錯誤] 上櫃三大法人欄位數不是預期的 14 以上：{row}")
        c = str(row[0]).strip()
        a, b = num(row[4]), num(row[13])      # 4＝外資及陸資買賣超（不含外資自營商）、13＝投信買賣超
        if c and a is not None and b is not None:
            out[c] = [a, b]
    return out


def weekdays_back(end, n):
    d, out = end, []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= dt.timedelta(days=1)
    return sorted(out)


def main():
    hist = json.load(open(HIST, encoding="utf-8")) if os.path.exists(HIST) else {}
    today = dt.date.fromisoformat(os.environ["CHIP_DATE"]) if os.environ.get("CHIP_DATE") else dt.date.today()
    want = weekdays_back(today, BACKFILL if len(hist) < KEEP * 0.9 else 8)   # 歷史不足半年就往回補，夠了只補最近幾天
    offline = bool(os.environ.get("CHIP_TWSE_FILE"))
    added = 0
    for d in want:
        key = d.isoformat()
        if key in hist and hist[key]:
            continue
        try:
            a = twse_day(d)
            if not a:
                print(f"{key} 上市沒有資料（休市或尚未公布）")
                if not offline:
                    time.sleep(SLEEP)
                continue
            b = {}
            try:
                b = tpex_day(d)
            except SystemExit:
                raise
            except Exception as e:
                print(f"[提醒] {key} 上櫃抓取失敗，只存上市：{e}")
            a.update(b)
            hist[key] = a
            added += 1
            print(f"{key} 上市 {len(a) - len(b)} 檔、上櫃 {len(b)} 檔")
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
    print(f"完成：新增 {added} 天，目前共 {len(hist)} 天（{keys[0] if keys else '-'} ～ {keys[-1] if keys else '-'}）")


if __name__ == "__main__":
    main()
