#!/usr/bin/env python3
"""戰情室「拉指數／拖累指數最多」用：每檔上市股票漲 1 元，加權大約動幾點。由 daily-trade.yml 每天收盤後執行。

輸出：data/ixw.json  {"d": 收盤日, "src": 股數來源, "w": {代號: 每 1 元約幾點}}
算法：已發行普通股數 ÷（全部上市股票市值 ÷ 加權指數）。上櫃股票不影響加權，不收。
股數：證交所 openapi t187ap03_L（上市公司基本資料）。抓不到就保留舊檔，不中斷。
畫面用估算值就夠：12/16、12/22 存檔驗算，各檔加總和加權實際變動差 5% 以內。"""
import json, os, sys
import requests

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL, OUT = "https://openapi.twse.com.tw/v1/opendata/t187ap03_L", f"{R}/data/ixw.json"
KEY = "已發行普通股數"          # 欄位全名：已發行普通股數或TDR原股發行股數


def shares():
    r = requests.get(URL, timeout=60, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    r.raise_for_status()
    o = {}
    for z in r.json():
        c = str(z.get("公司代號", "")).strip()
        v = next((v for k, v in z.items() if KEY in k), "")
        try:
            v = float(str(v).replace(",", ""))
        except ValueError:
            continue
        if len(c) == 4 and c.isdigit() and not c.startswith("91") and v > 0:   # 91 開頭是存託憑證
            o[c] = v
    return o


def build(S, src):
    P = json.load(open(f"{R}/data/prices.json", encoding="utf-8"))
    rows = json.load(open(f"{R}/data/signals-long.json", encoding="utf-8"))["rows"]
    ix = {r[0]: r[10] for r in rows if r[10]}
    d = next((x for x in reversed(P["dates"]) if x in ix), None)
    if not d:
        sys.exit("[略過] 找不到同一天的收盤價和加權指數")
    i, px = P["dates"].index(d), {}
    for c in S:
        a = P["c"].get(c)
        v = next((a[j] for j in range(min(i, len(a) - 1), max(-1, i - 6), -1) if a[j]), None) if a else None
        if v:
            px[c] = v
    T = sum(S[c] * px[c] for c in px)
    if len(px) < 800 or T <= 0:
        sys.exit(f"[略過] 檔數太少（{len(px)}），保留舊檔")
    k = ix[d] / T
    w = {c: float(f"{S[c] * k:.4g}") for c in sorted(px) if S[c] * k * px[c] * .1 >= .1}   # 漲停也拉不到 0.1 點的不收
    json.dump({"d": d, "src": src, "w": w}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"影響指數點數：{d}，{len(px)} 檔計入市值，收 {len(w)} 檔")


if __name__ == "__main__":
    try:
        S = shares()
    except Exception as e:
        sys.exit(f"[略過] 上市公司股數抓不到（{type(e).__name__}），保留舊檔")
    build(S, "證交所")
