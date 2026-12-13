#!/usr/bin/env python3
"""臺指選擇權波動率指數（台指 VIX）每日收盤 → data/vix.json、vix.js（大盤籌碼頁用）。

期交所免費提供近 3 個月的資料，更早的要付費購買；所以這裡每天抓最近幾個月，合併進 data/vix.json，歷史會慢慢累積。
期交所的下載連結是網頁動態產生的，這支程式會依序試幾種已知的檔案位置，並印出每一種的結果，方便調整。
失敗不影響其他更新（workflow 設 continue-on-error）。
"""
import json, os, re, datetime as dt
import requests

OUT, JS = "data/vix.json", "vix.js"
H = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.taifex.com.tw/cht/7/vixMinNew"}
BASE = "https://www.taifex.com.tw"


def get(url):
    try:
        r = requests.get(url, headers=H, timeout=40)
        if r.status_code != 200 or len(r.content) < 30:
            return None, f"HTTP {r.status_code}, {len(r.content)} bytes"
        for enc in ("utf-8", "big5", "cp950"):
            try:
                return r.content.decode(enc), "ok"
            except UnicodeDecodeError:
                pass
        return r.content.decode("utf-8", "ignore"), "ok"
    except Exception as e:
        return None, str(e)[:120]


DR = re.compile(r"(20\d\d)[/-]?(\d\d)[/-]?(\d\d)")
NR = re.compile(r"-?\d+\.\d+|-?\d+")


def parse(text):
    """通用解析：每行找日期與數字，取該行最後一個 5～150 之間的數字；同一天有很多筆（分鐘資料）取最後一筆＝收盤。"""
    if not text or "<html" in text[:500].lower():
        return {}
    out = {}
    for ln in text.splitlines():
        m = DR.search(ln)
        if not m:
            continue
        d = f"{m[1]}-{m[2]}-{m[3]}"
        try:
            dt.date.fromisoformat(d)
        except ValueError:
            continue
        rest = ln[m.end():]
        vals = [float(x) for x in NR.findall(rest)]
        vals = [v for v in vals if 5 <= v <= 150 and not (v == int(v) and v > 100)]
        if vals:
            out[d] = round(vals[-1], 2)
    return out


def months(n):
    t = dt.date.today().replace(day=1)
    res = []
    for _ in range(n):
        res.append(t.strftime("%Y%m"))
        t = (t - dt.timedelta(days=1)).replace(day=1)
    return res


def main():
    hist = json.load(open(OUT)) if os.path.exists(OUT) else {}
    got, tried = {}, []

    # 1. 從統計頁面找檔案連結
    for page in ("/cht/7/vixDaily3MNew", "/cht/7/vixMinNew", "/cht/7/vixMin3MNew"):
        html, st = get(BASE + page)
        tried.append((page, st))
        if not html:
            continue
        links = set(re.findall(r'''["'](/?[^"' ]*?(?:vix|VIX)[^"' ]*?\.(?:txt|csv|TXT|CSV))["']''', html))
        for lk in sorted(links):
            url = lk if lk.startswith("http") else BASE + ("" if lk.startswith("/") else "/") + lk
            t, st2 = get(url)
            p = parse(t)
            tried.append((url, f"{st2}，解析 {len(p)} 天"))
            got.update(p)

    # 2. 已知的檔案位置（每月日收盤檔、每日分鐘檔）
    if len(got) < 5:
        for ym in months(4):
            for pat in ("/file/taifex/Dailydownload/vix/log2data/{}new.txt",
                        "/file/taifex/Dailydownload/vix/log2data/{}.txt",
                        "/file/taifex/Dailydownload/vixDaily/{}new.txt"):
                url = BASE + pat.format(ym)
                t, st = get(url)
                p = parse(t)
                tried.append((url, f"{st}，解析 {len(p)} 天"))
                if p:
                    got.update(p)
                    break
    if len(got) < 5:
        d = dt.date.today()
        for _ in range(14):
            d -= dt.timedelta(days=1)
            if d.weekday() >= 5:
                continue
            url = f"{BASE}/file/taifex/Dailydownload/vix/log2data/{d:%Y%m%d}new.txt"
            t, st = get(url)
            p = parse(t)
            tried.append((url, f"{st}，解析 {len(p)} 天"))
            if p:
                got[max(p)] = p[max(p)]

    for u, s in tried:
        print(f"  {s:<28} {u}")
    if not got:
        print("[提醒] 這次沒有抓到台指 VIX；請把這段紀錄截圖給 Claude 調整抓取位置")
        return
    hist.update(got)
    ks = sorted(hist)
    json.dump({k: hist[k] for k in ks}, open(OUT, "w"), separators=(",", ":"))
    open(JS, "w").write("window.VIX=" + json.dumps({k: hist[k] for k in ks}, separators=(",", ":")) + ";\n")
    print(f"台指 VIX：本次 {len(got)} 天，累計 {len(ks)} 天（{ks[0]} ～ {ks[-1]}），最新 {hist[ks[-1]]}")


if __name__ == "__main__":
    main()
