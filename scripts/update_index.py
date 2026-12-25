#!/usr/bin/env python3
"""每日抓加權指數與櫃買指數收盤，輸出 data/index.json（t 加權、o 櫃買、h 加權盤中最高）與 revenue-index.js（股價創高整理頁的對照線用）。
第一次執行會補最近 14 個月；之後只重抓最近 2 個月。失敗不會影響其他更新（會印出原因）。"""
import json, os, re, sys, datetime as dt
import requests

H = {"User-Agent": "Mozilla/5.0"}
DATA = "data/index.json"
KEEP = 300
HI = {}          # 加權每日盤中最高（twse_month 順便記下，存進 data/index.json 的 h，反彈判斷算前高用）

def get(url):
    r = requests.get(url, timeout=40, headers=H)
    r.raise_for_status()
    return r.json()

def iso(s):
    m = re.match(r"^(\d{2,4})[/-](\d{1,2})[/-](\d{1,2})$", str(s).strip())
    if not m:
        return None
    y, mo, d = int(m[1]), int(m[2]), int(m[3])
    if y < 1911:
        y += 1911
    return f"{y:04d}-{mo:02d}-{d:02d}"

def num(s):
    try:
        return float(str(s).replace(",", "").strip())
    except ValueError:
        return None

def twse_month(y, m):
    j = get(f"https://www.twse.com.tw/rwd/zh/TAIEX/MI_5MINS_HIST?date={y:04d}{m:02d}01&response=json")
    out = {}
    fields = j.get("fields") or []
    ci = next((i for i, f in enumerate(fields) if "收盤" in f), 4)
    hi = next((i for i, f in enumerate(fields) if "最高" in f), None)
    for row in j.get("data") or []:
        d, v = iso(row[0]), num(row[ci])
        if d and v:
            out[d] = v
            x = num(row[hi]) if hi is not None and hi < len(row) else None
            if x and x >= v:
                HI[d] = x
    return out

def tpex_month(y, m):
    errs = []
    # 新版
    try:
        j = get(f"https://www.tpex.org.tw/www/zh-tw/indexInfo/inx?date={y:04d}/{m:02d}/01&response=json")
        t = (j.get("tables") or [{}])[0]
        fields = t.get("fields") or []
        ci = next((i for i, f in enumerate(fields) if ("收" in f and "漲" not in f) or "櫃買指數" in f), 4)
        out = {}
        for row in t.get("data") or []:
            d, v = iso(row[0]), num(row[ci])
            if d and v:
                out[d] = v
        if out:
            return out
        errs.append("新版沒有資料")
    except Exception as e:
        errs.append(f"新版 {e}")
    # 舊版
    try:
        j = get(f"https://www.tpex.org.tw/web/stock/aftertrading/daily_trading_index/st41_result.php?l=zh-tw&d={y-1911}/{m:02d}&o=json")
        out = {}
        for row in j.get("aaData") or j.get("data") or []:
            d, v = iso(row[0]), num(row[4])
            if d and v:
                out[d] = v
        if out:
            return out
        errs.append("舊版沒有資料")
    except Exception as e:
        errs.append(f"舊版 {e}")
    raise RuntimeError("；".join(errs))

def months_back(n):
    t = dt.date.today()
    y, m = t.year, t.month
    res = []
    for _ in range(n):
        res.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return res[::-1]

def main():
    old = json.load(open(DATA, encoding="utf-8")) if os.path.exists(DATA) else {"t": {}, "o": {}}
    n = 2 if old["t"] and old["o"] else 14
    ok = {"t": 0, "o": 0}
    for key, fn, label in (("t", twse_month, "加權"), ("o", tpex_month, "櫃買")):
        for y, m in months_back(14 if key == "t" and not old.get("h") else n):      # 還沒有盤中最高時，加權補 14 個月
            try:
                got = fn(y, m)
                old[key].update(got)
                ok[key] += len(got)
            except Exception as e:
                print(f"[{label}] {y}-{m:02d} 失敗：{e}")
        print(f"{label}：本次取得 {ok[key]} 筆，累計 {len(old[key])} 筆")
    if not (old["t"] or old["o"]):
        sys.exit("[錯誤] 兩個指數都沒有資料，不更新")
    for k in ("t", "o"):
        ks = sorted(old[k])[-KEEP:]
        old[k] = {d: old[k][d] for d in ks}
    h = {**(old.get("h") or {}), **HI}
    old["h"] = {d: h[d] for d in old["t"] if d in h}
    print(f"加權盤中最高：累計 {len(old['h'])} 筆")
    os.makedirs("data", exist_ok=True)
    json.dump(old, open(DATA, "w", encoding="utf-8"), separators=(",", ":"))
    dates = sorted(set(old["t"]) | set(old["o"]))
    IX = {"d": dates, "t": [old["t"].get(d) for d in dates], "o": [old["o"].get(d) for d in dates]}
    open("revenue-index.js", "w", encoding="utf-8").write("var IX=" + json.dumps(IX, separators=(",", ":")) + ";")
    print(f"revenue-index.js：{len(dates)} 天，最後一天 {dates[-1]}")

if __name__ == "__main__":
    main()
