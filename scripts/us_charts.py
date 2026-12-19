# 美股成交額 TOP20 的當天走勢（Yahoo 每 5 分鐘報價）→ 寫進 brief/YYYY-MM-DD.json 的 top.rows[].ln，新版盤前速覽（brief2.html）畫圖用。
# 用法：python -u scripts/us_charts.py [YYYY-MM-DD]；不給日期就補最近 5 天內還沒有走勢的速覽（Yahoo 的 5 分鐘資料只留幾十天）。
import datetime as dt, json, os, re, sys, time
from zoneinfo import ZoneInfo
import requests

NY = ZoneInfo("America/New_York")
UA = {"User-Agent": "Mozilla/5.0"}

def day_line(sym, day):
    """回傳 [[開盤後幾分鐘, 漲跌%]…]，基準是前一個交易日收盤"""
    r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}", params={"range": "1mo", "interval": "5m"}, headers=UA, timeout=25)
    r.raise_for_status()
    q = r.json()["chart"]["result"][0]
    prev, pts = None, []
    for t, c in zip(q["timestamp"], q["indicators"]["quote"][0]["close"]):
        if not c:
            continue
        x = dt.datetime.fromtimestamp(t, NY)
        m = x.hour * 60 + x.minute - 570
        if not 0 <= m <= 390:
            continue
        d = x.strftime("%Y-%m-%d")
        if d < day:
            prev = c
        elif d == day:
            pts.append((min(390, m + 5) if m < 390 else 390, c))
    if not prev or len(pts) < 10:
        return None
    out = [[0, round((pts[0][1] / prev - 1) * 100, 2)]] + [[m, round((c / prev - 1) * 100, 2)] for i, (m, c) in enumerate(pts) if i % 2 or i == len(pts) - 1]
    return [z for i, z in enumerate(out) if i == len(out) - 1 or z[0] != out[i + 1][0]]

def main():
    if len(sys.argv) > 1 and sys.argv[1].strip():
        days = [sys.argv[1].strip()]
    else:
        days = sorted(f[:10] for f in os.listdir("brief") if re.fullmatch(r"\d{4}-\d\d-\d\d\.json", f))[-5:]
    for d in days:
        p = f"brief/{d}.json"
        b = json.load(open(p, encoding="utf-8"))
        top = b.get("top") or {}
        rows = [x for x in top.get("rows", []) if x.get("y") and not x.get("ln")]
        if not rows:
            print(f"{d}：沒有要補的走勢", flush=True)
            continue
        t0, ok = time.time(), 0
        for i, x in enumerate(rows, 1):
            try:
                ln = None
                for k in range(3):
                    try:
                        ln = day_line(x["y"], top["d"])
                        break
                    except Exception:
                        if k == 2:
                            raise
                        time.sleep(3 * (k + 1))
                if ln:
                    if x.get("p") is not None and abs(ln[-1][1] - x["p"]) > 0.6:   # 跟富途的漲跌幅差太多就不用，避免畫錯
                        msg = f"漲跌對不上（{ln[-1][1]} / {x['p']}），略過"
                    else:
                        x["ln"], ok, msg = ln, ok + 1, f"{len(ln)} 點"
                else:
                    msg = "沒有資料"
            except Exception as e:
                msg = f"失敗：{str(e)[:80]}"
            eta = (time.time() - t0) / i * (len(rows) - i)
            print(f"[{i:2}/{len(rows)}] {'█' * (i * 20 // len(rows)):<20} {i * 100 // len(rows):3}% 約剩 {eta:.0f} 秒　{x['n']}：{msg}", flush=True)
            time.sleep(0.6)
        json.dump(b, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        print(f"{d}：完成 {ok}／{len(rows)} 檔", flush=True)

if __name__ == "__main__":
    main()
