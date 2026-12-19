#!/usr/bin/env python3
"""補 2020 年以前的全市場收盤價，只給「空頭規則回測」用。手動跑，抓完就不用再跑。

・存到 data/hist/px-YYYY.json.gz（收盤價 c、成交金額 v［億元］）＋ data/hist/index.json（加權、櫃買）。
  刻意不放 data/long：網站每天的計算會讀 data/long，舊資料不能混進去。
・從 HIST_END 往回抓到 HIST_START，一年抓完就提交一次；時間快到就停在年度中間，存進快取，重跑會接著抓。
・個股清單是當天實際交易的股票，所以包含後來下市的公司。沒有還原除權息。
用法：python -u scripts/backfill_hist.py      環境變數 HIST_START=2018 HIST_END=2020 HIST_MINUTES=315 HIST_PUSH=1
"""
import datetime as dt, gzip, json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from update_trade import get_json, keep
from update_index import twse_month, tpex_month, num

Y0, Y1 = int(os.environ.get("HIST_START") or 2018), int(os.environ.get("HIST_END") or 2020)
LIMIT = float(os.environ.get("HIST_MINUTES") or 315) * 60
SLEEP = float(os.environ.get("HIST_SLEEP") or 3)
PUSH = os.environ.get("HIST_PUSH") == "1"
OUT, CACHE = "data/hist", ".cache/hist"
os.makedirs(OUT, exist_ok=True)
os.makedirs(CACHE, exist_ok=True)
T0 = time.time()


def hm(s):
    h, m = divmod(int(s / 60), 60)
    return f"{h} 小時 {m} 分" if h else f"{m} 分"


def bar(n, tot, done, t1, note=""):
    p = n / tot if tot else 1
    left = (time.time() - t1) / done * (tot - n) if done else 0
    print(f"[{'█' * int(p * 20)}{'░' * (20 - int(p * 20))}] {p * 100:5.1f}%  {n}/{tot} 天  全部剩約 {hm(left)}  {note}", flush=True)


def pick(fields, data):
    """從表格挑出 {代號: (收盤, 成交金額億)}；不是個股行情表就回 None"""
    fl = [str(f).replace(" ", "").strip() for f in fields]
    ic = next((i for i, f in enumerate(fl) if f in ("證券代號", "代號", "股票代號")), None)
    ip = next((i for i, f in enumerate(fl) if f in ("收盤價", "收盤")), None)
    iv = next((i for i, f in enumerate(fl) if f.startswith("成交金額")), None)
    if ic is None or ip is None:
        return None
    out = {}
    for r in data or []:
        if len(r) <= max(ic, ip):
            continue
        c, p = str(r[ic]).strip(), num(r[ip])
        if p and keep(c):
            v = num(r[iv]) if iv is not None and len(r) > iv else None
            out[c] = (p, round(v / 1e8, 2) if v else 0)
    return out


def tables(j):
    for t in j.get("tables") or []:
        yield t.get("fields") or [], t.get("data") or []
    for k in ("9", "8", ""):
        if j.get("fields" + k):
            yield j["fields" + k], j.get("data" + k) or []


def grab(urls):
    """回 {代號: (價, 額)}；{}＝有回應但沒有資料；None＝連不上"""
    res = None
    for u in urls:
        j = get_json(u)
        if j is None:
            continue
        res = {}
        for f, d in tables(j):
            x = pick(f, d)
            if x:
                return x
        if j.get("aaData"):                       # 櫃買舊版：0 代號、2 收盤（成交金額欄位不固定，不取）
            x = {str(r[0]).strip(): (num(r[2]), 0) for r in j["aaData"] if len(r) > 2 and num(r[2]) and keep(str(r[0]).strip())}
            if x:
                return x
    return res


def twse(d):
    return grab([f"https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?date={d:%Y%m%d}&type=ALLBUT0999&response=json"])


def tpex(d):
    return grab([f"https://www.tpex.org.tw/www/zh-tw/afterTrading/otc?date={d:%Y/%m/%d}&type=EW&response=json",
                 f"https://www.tpex.org.tw/web/stock/aftertrading/daily_close_quotes/stk_quote_result.php?l=zh-tw&d={d.year - 1911}/{d:%m/%d}"])


def month(fn, y, m):
    for k in range(3):
        try:
            return fn(y, m)
        except Exception as e:
            print(f"  [重試 {k + 1}] 指數 {y}-{m:02d}：{e}", flush=True)
            time.sleep(8 * (k + 1))
    return {}


def push(msg):
    if not PUSH:
        return
    subprocess.run(["git", "add", OUT], check=True)
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
        return
    subprocess.run(["git", "commit", "-q", "-m", msg], check=True)
    for k in range(4):
        if subprocess.run(["git", "pull", "-q", "--rebase"]).returncode == 0 and subprocess.run(["git", "push", "-q"]).returncode == 0:
            print(f"  已提交：{msg}", flush=True)
            return
        time.sleep(10)
    sys.exit("推送失敗，資料還在快取，重跑一次即可")


def cfile(y):
    return f"{CACHE}/px-{y}.json"


years = [y for y in range(Y1, Y0 - 1, -1) if not os.path.exists(f"{OUT}/px-{y}.json.gz")]
print(f"要抓的年份：{years or '都抓完了'}（已存在的跳過）", flush=True)
if not years:
    sys.exit(0)

# ── 先試抓：每隔幾年挑一天，確認兩邊都拿得到 ──
print("先試抓：", flush=True)
bad = 0
for y in sorted({years[0], years[len(years) // 2], years[-1]}, reverse=True):
    d = next((dt.date(y, 6, k) for k in range(10, 17) if dt.date(y, 6, k).weekday() == 2))
    a = twse(d); time.sleep(SLEEP)
    b = tpex(d); time.sleep(SLEEP)
    print(f"  {d}：上市 {len(a or {})} 檔、上櫃 {len(b or {})} 檔", flush=True)
    bad += not a
if bad == len({years[0], years[len(years) // 2], years[-1]}):
    sys.exit("三天都抓不到上市資料：可能被證交所暫時擋住，過幾小時再跑。")

IP = f"{OUT}/index.json"
IDX = json.load(open(IP)) if os.path.exists(IP) else {}
tot = len(years) * 247
base = sum(len(json.load(open(cfile(y)))["d"]) for y in years if os.path.exists(cfile(y)))
n, done, streak, t1 = base, 0, 0, time.time()
for y in years:
    ix = {}
    for m in range(1, 13):
        if not any(k.startswith(f"{y}-{m:02d}") for k in IDX):
            a, b = month(twse_month, y, m), month(tpex_month, y, m)
            for d, v in a.items():
                IDX[d] = [v, b.get(d)]
            time.sleep(SLEEP)
    cal = sorted(d for d in IDX if d.startswith(str(y)))
    json.dump(dict(sorted(IDX.items())), open(IP, "w"), separators=(",", ":"))
    Y = json.load(open(cfile(y))) if os.path.exists(cfile(y)) else {"d": {}}
    print(f"\n== {y} 年：{len(cal)} 個交易日，快取已有 {len(Y['d'])} 天", flush=True)
    if len(cal) < 200:
        print("  交易日曆不完整，這一年先跳過，重跑會再試", flush=True)
        continue
    for d in cal:
        if d in Y["d"]:
            continue
        if time.time() - T0 > LIMIT:
            json.dump(Y, open(cfile(y), "w"), separators=(",", ":"))
            push("歷史收盤價：指數")
            print(f"\n時間到了，{y} 年抓到 {len(Y['d'])} 天，已存進快取。再按一次 Run workflow 就會接著抓。", flush=True)
            sys.exit(0)
        dd = dt.date.fromisoformat(d)
        a = twse(dd); time.sleep(SLEEP)
        b = tpex(dd); time.sleep(SLEEP)
        if not a:
            streak += 1
            print(f"  [失敗] {d} 上市抓不到", flush=True)
            if streak >= 8:
                json.dump(Y, open(cfile(y), "w"), separators=(",", ":"))
                push("歷史收盤價：指數")
                sys.exit("連續 8 天抓不到，可能被暫時擋住。已存進快取，過幾小時再按一次 Run workflow。")
            continue
        streak = 0
        Y["d"][d] = {**(b or {}), **a}
        n += 1; done += 1
        if done % 10 == 0:
            bar(n, tot, done, t1, f"{d}・上市 {len(a)}、上櫃 {len(b or {})} 檔")
        if done % 20 == 0:
            json.dump(Y, open(cfile(y), "w"), separators=(",", ":"))
    json.dump(Y, open(cfile(y), "w"), separators=(",", ":"))
    D = sorted(Y["d"])
    if len(D) < len(cal) * .97:
        print(f"  {y} 年只抓到 {len(D)}/{len(cal)} 天，先不存檔，重跑會補", flush=True)
        continue
    codes = sorted({c for d in D for c in Y["d"][d]})
    g = lambda c, i: [(Y["d"][d].get(c) or (None, None))[i] for d in D]
    raw = json.dumps({"y": str(y), "dates": D, "c": {c: g(c, 0) for c in codes}, "v": {c: g(c, 1) for c in codes}}, separators=(",", ":")).encode()
    p = f"{OUT}/px-{y}.json.gz"
    open(p, "wb").write(gzip.compress(raw, 9, mtime=0))
    print(f"  ✓ {y} 年完成：{len(D)} 天、{len(codes)} 檔、{os.path.getsize(p) / 1e6:.1f} MB", flush=True)
    push(f"歷史收盤價 {y} 年")
left = [y for y in range(Y1, Y0 - 1, -1) if not os.path.exists(f"{OUT}/px-{y}.json.gz")]
print("\n全部完成 🎉" if not left else f"\n還缺 {left}，再按一次 Run workflow 會補。", flush=True)
