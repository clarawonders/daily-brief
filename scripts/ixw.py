#!/usr/bin/env python3
"""戰情室「拉指數／拖指數」用：每檔上市股票漲 1 元，加權大約動幾點。由 daily-trade.yml 每天收盤後執行。

輸出：data/ixw.json  {"d": 權重資料日, "src": 來源, "w": {代號: 每 1 元約幾點}, "ix": {近 30 個交易日: 加權收盤}}
權重：期交所「臺股期貨標的證券市值佔大盤比重」（全部上市股票，每月底更新一次；py 12/28 給的網址）。
算法：權重 × 資料日加權指數 ÷ 資料日股價。之後股價漲跌不影響這個數字（權重和股價同比例變），
      只有減資、分割、大量增資會變：減資和分割用單日跳動超過漲跌停來校正，增資等下個月的新權重。
不要改回「股本 ÷ 10 元」自己推：面額不是 10 元的會錯（國巨差 4 倍），私募股也不算在指數裡（南亞科高估 12%）。
抓不到或資料不完整就保留舊檔，不中斷其他更新。"""
import html, json, os, re, sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL, OUT = "https://www.taifex.com.tw/cht/2/weightedPropertion", f"{R}/data/ixw.json"


def parse(t):
    """網頁 → (資料日, {代號: 權重%})。一列可能並排兩組，所以拆成一格一格找「代號、名稱、N%」。"""
    m = re.search(r"資料日期[^0-9]{0,20}(\d{4})\D(\d{1,2})\D(\d{1,2})", re.sub(r"<[^>]+>", "", t))
    d = "%s-%02d-%02d" % (m[1], int(m[2]), int(m[3])) if m else None
    C = [html.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", t, re.S)]
    W = {}
    for i in range(len(C) - 2):
        p = re.fullmatch(r"([\d.]+)\s*%", C[i + 2])
        if p and re.fullmatch(r"\d{4}", C[i]) and not re.fullmatch(r"[\d.]+%?", C[i + 1]):
            W[C[i]] = float(p[1])
    return d, W


def build(d, W, src, full=True):
    s = sum(W.values())
    if not d or full and (len(W) < 900 or not 97 <= s <= 102):
        sys.exit(f"[略過] 權重資料不完整（日期 {d}、{len(W)} 檔、合計 {s:.1f}%），保留舊檔")
    P = json.load(open(f"{R}/data/prices.json", encoding="utf-8"))
    rows = json.load(open(f"{R}/data/signals-long.json", encoding="utf-8"))["rows"]
    ix = {r[0]: r[10] for r in rows if r[10]}
    d0 = next((x for x in reversed(P["dates"]) if x <= d and x in ix), None)
    if not d0:
        sys.exit(f"[略過] 沒有 {d} 的收盤價，保留舊檔")
    i, o = P["dates"].index(d0), {}
    for c, v in W.items():
        a = P["c"].get(c)
        if not a or i >= len(a):
            continue
        p = next((a[j] for j in range(i, max(-1, i - 6), -1) if a[j]), None)
        if not p:
            continue
        k, b = v / 100 * ix[d0] / p, p
        for x in a[i + 1:]:                             # 減資、分割：股價跳動超過漲跌停，股數反向變
            if x:
                if not .885 < x / b < 1.115:
                    k *= b / x
                b = x
        if k * b * .1 >= .1:                            # 漲停也拉不到 0.1 點的不收
            o[c] = float(f"{k:.4g}")
    if full and len(o) < 400:
        sys.exit(f"[略過] 只算出 {len(o)} 檔，保留舊檔")
    X = sorted(ix)[-30:]                                 # 近 30 個交易日加權收盤：畫面算「扣掉台積電的大盤」要用昨收
    json.dump({"d": d0, "src": src, "w": o, "ix": {x: ix[x] for x in X}}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"影響指數點數：期交所權重 {d0}，{len(W)} 檔合計 {s:.1f}%，收 {len(o)} 檔")


if __name__ == "__main__":
    import requests
    try:
        r = requests.get(URL, timeout=60, headers={"User-Agent": "Mozilla/5.0 (compatible; daily-brief-bot)"})
        r.raise_for_status()
        r.encoding = "utf-8"
        d, W = parse(r.text)
    except Exception as e:
        sys.exit(f"[略過] 期交所權重抓不到（{type(e).__name__}），保留舊檔")
    build(d, W, "期交所")
