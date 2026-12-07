#!/usr/bin/env python3
"""補抓「成交值前 100 名」的過去名單，讓頁面的「新進榜／連 N 日」馬上有意義。

只補名單（每天前 100 名的代號），寫進 data/top100-history.json 的 days（標 bf=1）；指標（均線、籌碼…）仍由 top100.py 每天累積。
只有歷史不足 NEED_DAYS 天時才執行，之後每天跑都是「已經夠了」直接結束。

資料來源（官方公開資料，依日期查詢）
  上市：證交所 每日收盤行情 MI_INDEX   https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX
  上櫃：櫃買中心 上櫃股票行情          https://www.tpex.org.tw/www/zh-tw/afterTrading/otc （失敗時改用舊版 stk_quote_result.php）
排名方式與 top100.py 相同：4 位數代號（排除 ETF、權證），上市櫃合併，依成交金額由大到小取前 100。

安全檢查：先用歷史裡已有的最早一天重算一次，跟當時存的名單比對，重合不到 85 檔就停止、不寫入。
本機測試：直接 import 這個檔案，替換 twse_day / tpex_day 即可。
"""
import json, os, re, sys, time, datetime as dt
import requests

HIST = os.environ.get("HIST_FILE", "data/top100-history.json")
NEED_DAYS = int(os.environ.get("BF_NEED_DAYS", "20"))
SCAN_BACK = int(os.environ.get("BF_SCAN_BACK", "45"))
SLEEP = float(os.environ.get("BF_SLEEP", "1.5"))
TOPN = 100
HDR = {"User-Agent": "Mozilla/5.0"}


def num(s):
    try:
        return float(str(s).replace(",", "").strip())
    except ValueError:
        return None


def get_json(url, params=None):
    r = requests.get(url, params=params, timeout=60, headers=HDR)
    r.raise_for_status()
    return r.json()


def clean(s):
    return str(s).replace(" ", "").replace("　", "").replace("\n", "")


def tables_of(j):
    """把各種版面的 json 整理成 [(fields, data)]"""
    out = []
    for t in j.get("tables") or []:
        if t.get("fields") and t.get("data"):
            out.append((t["fields"], t["data"]))
    for k in j:
        m = re.fullmatch(r"fields(\d*)", k)
        if m and j.get("data" + m.group(1)):
            out.append((j[k], j["data" + m.group(1)]))
    return out


def twse_day(d):
    """d: date → {代號: 成交金額(元)}；休市日回傳 {}"""
    j = get_json("https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX",
                 dict(date=d.strftime("%Y%m%d"), type="ALLBUT0999", response="json"))
    if j.get("stat") not in (None, "OK"):
        return {}
    for fields, data in tables_of(j):
        f = [clean(x) for x in fields]
        ci = next((i for i, x in enumerate(f) if "證券代號" in x), None)
        vi = next((i for i, x in enumerate(f) if "成交金額" in x), None)
        if ci is None or vi is None:
            continue
        out = {}
        for row in data:
            v = num(row[vi])
            if v:
                out[str(row[ci]).strip()] = v
        if out:
            return out
    return {}


def _tpex_rows(d):
    roc = f"{d.year - 1911}/{d.month:02d}/{d.day:02d}"
    tries = [
        ("https://www.tpex.org.tw/www/zh-tw/afterTrading/otc", dict(date=d.strftime("%Y/%m/%d"), type="EW", response="json")),
        ("https://www.tpex.org.tw/web/stock/aftertrading/daily_close_quotes/stk_quote_result.php", dict(l="zh-tw", o="json", d=roc, s="0,asc,0")),
    ]
    last = None
    for url, params in tries:
        try:
            j = get_json(url, params)
        except Exception as e:
            last = e
            continue
        tb = tables_of(j)
        if tb:
            return "named", tb[0]
        if j.get("aaData"):
            return "raw", ([], j["aaData"])
    if last:
        print("[提醒] 上櫃查詢失敗：", last)
    return None, ([], [])


def tpex_day(d):
    kind, (fields, data) = _tpex_rows(d)
    if not data:
        return {}
    out = {}
    if kind == "named":
        f = [clean(x) for x in fields]
        ci = next((i for i, x in enumerate(f) if "代號" in x), 0)
        vi = next((i for i, x in enumerate(f) if "成交金額" in x), None)
        if vi is None:
            sys.exit(f"[錯誤] 上櫃資料找不到成交金額欄位；實際欄位：{fields}")
    else:
        ci = 0
        vi = None
        for cand in (8, 9):               # 舊版沒有欄位名稱：用「成交金額 ≈ 成交股數 × 收盤價」判斷是哪一欄
            ratios = []
            for row in data[:200]:
                try:
                    sh, vl, cl = num(row[cand - 1]), num(row[cand]), num(row[2])
                except IndexError:
                    continue
                if sh and vl and cl:
                    ratios.append(vl / (sh * cl))
            ratios.sort()
            if ratios and 0.5 <= ratios[len(ratios) // 2] <= 2:
                vi = cand
                break
        if vi is None:
            sys.exit(f"[錯誤] 上櫃資料看不出成交金額欄位；第一列：{data[0]}")
    for row in data:
        v = num(row[vi])
        if v:
            out[str(row[ci]).strip()] = v
    return out


def top_codes(d):
    """回傳當天前 100 名代號（由大到小）；休市日回傳 None"""
    a = twse_day(d)
    if not a:
        return None
    time.sleep(SLEEP)
    b = tpex_day(d)
    a.update(b)
    c = [(k, v) for k, v in a.items() if re.fullmatch(r"[1-9]\d{3}", k)]
    c.sort(key=lambda t: -t[1])
    return [k for k, _ in c[:TOPN]]


def weekdays_before(d, n):
    out, x = [], d
    while len(out) < n:
        x -= dt.timedelta(days=1)
        if x.weekday() < 5:
            out.append(x)
    return out


def main():
    if not os.path.exists(HIST):
        print("還沒有歷史檔（先跑一次 top100.py），略過補抓")
        return
    H = json.load(open(HIST, encoding="utf-8"))
    days = H.get("days", [])
    if not days:
        print("歷史檔是空的，略過補抓")
        return
    if len(days) >= NEED_DAYS:
        print(f"歷史已有 {len(days)} 天，不需要補抓")
        return
    first = days[0]
    d0 = dt.date.fromisoformat(first["d"])
    # 安全檢查：重算已有的最早一天，跟當時存的名單比對
    chk = top_codes(d0)
    if chk is None:
        sys.exit(f"[錯誤] 查不到 {first['d']} 的行情，無法驗證，停止補抓")
    ov = len(set(chk) & set(first["top"]))
    print(f"驗證 {first['d']}：重算名單與已存名單重合 {ov} / {len(first['top'])} 檔")
    if ov < 85:
        sys.exit("[錯誤] 重合檔數太少（可能欄位或單位不同），為避免寫入錯的名單，停止補抓")
    have = {x["d"] for x in days}
    need = NEED_DAYS - len(days)
    added = []
    for d in weekdays_before(d0, SCAN_BACK):
        if len(added) >= need:
            break
        key = d.isoformat()
        if key in have:
            continue
        time.sleep(SLEEP)
        try:
            codes = top_codes(d)
        except SystemExit:
            raise
        except Exception as e:
            print(f"[提醒] {key} 抓取失敗：{e}")
            continue
        if codes is None:
            print(f"{key} 休市或沒有資料")
            continue
        if len(codes) < 90:
            print(f"[提醒] {key} 名單只有 {len(codes)} 檔，略過")
            continue
        added.append(dict(d=key, top=codes, bf=1))
        print(f"{key} 補入前 {len(codes)} 名")
    if not added:
        print("沒有補到任何一天")
        return
    H["days"] = sorted(days + added, key=lambda x: x["d"])
    json.dump(H, open(HIST, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"完成：補了 {len(added)} 天，歷史共 {len(H['days'])} 天（{H['days'][0]['d']} ～ {H['days'][-1]['d']}）")


if __name__ == "__main__":
    main()
