#!/usr/bin/env python3
"""補 2023 年以前的上市融資資料（頭部警報驗證用）。手動跑，抓完不用再跑。

・存到 data/hist/mg-YYYY.json.gz：dates 日期、loan 融資金額餘額（億元）、b 各檔融資餘額（張，四碼股票，位置對應日期）。
・刻意不動 data/margin-history.json：網站每天的融資計算不受影響。維持率之後用 data/hist/px-YYYY 的收盤價另外算。
・從 MGH_END 往回抓到 MGH_START，一年抓完提交一次；時間到或被擋就把進度存進快取，再按一次 Run workflow 會接著抓。
・開始前先抓 2023-11-01，和網站已有的數字核對，不一致就不抓，免得存到錯的資料。
資料來源：證交所 融資融券餘額 MI_MARGN
環境變數：MGH_START=2008 MGH_END=2023 MGH_MINUTES=315 MGH_SLEEP=3 MGH_PUSH=1
"""
import datetime as dt, gzip, json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from update_trade import get_json
from update_index import twse_month, num
from margin import pairs_of, clean

Y0, Y1 = int(os.environ.get("MGH_START") or 2008), int(os.environ.get("MGH_END") or 2023)
LIMIT = float(os.environ.get("MGH_MINUTES") or 315) * 60
SLEEP = float(os.environ.get("MGH_SLEEP") or 3)
PUSH = os.environ.get("MGH_PUSH") == "1"
OUT, CACHE = "data/hist", ".cache/mgh"
os.makedirs(OUT, exist_ok=True)
os.makedirs(CACHE, exist_ok=True)
T0 = time.time()


def hm(s):
    h, m = divmod(int(s / 60), 60)
    return f"{h} 小時 {m} 分" if h else f"{m} 分"


def parse(j):
    """→ (融資金額 仟元, {代號: 張})；欄位對不上回 (None, {})"""
    loan, bal = None, {}
    for fields, data in pairs_of(j):
        f = [clean(x) for x in fields]
        ti = next((i for i, x in enumerate(f) if x == "今日餘額"), None)      # 個股表有兩個，第一個是融資
        if ti is None:
            continue
        for row in data:
            if len(row) <= ti:
                continue
            c = clean(row[0])
            if "融資金額" in c:
                loan = num(row[ti])
            elif re.fullmatch(r"[1-9]\d{3}", c):
                v = num(row[ti])
                if v is not None:
                    bal[c] = int(v)
    return loan, bal


def day(d):
    """抓一天；資料完整回 {"l": 億元, "b": {...}}，不完整回 None"""
    j = get_json(f"https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN?date={d.replace('-', '')}&selectType=ALL&response=json")
    if not j or j.get("stat") not in (None, "OK"):
        return None
    loan, bal = parse(j)
    if not loan or len(bal) < 300:
        return None
    return {"l": round(loan / 1e5, 2), "b": bal}


def calendar(y):
    """這一年的交易日（證交所加權指數月資料），存進快取"""
    p = f"{CACHE}/cal-{y}.json"
    if os.path.exists(p):
        return json.load(open(p))
    ds, ok = [], True
    for m in range(1, 13):
        got = None
        for k in range(3):
            try:
                got = twse_month(y, m)
                if got:
                    break
            except Exception as e:
                print(f"  [重試 {k + 1}] 交易日 {y}-{m:02d}：{e}", flush=True)
            time.sleep(8 * (k + 1))
        ok = ok and bool(got)
        ds += list(got or {})
        time.sleep(SLEEP)
    ds = sorted(d for d in set(ds) if d.startswith(str(y)))
    if ok and len(ds) >= 200:
        json.dump(ds, open(p, "w"))
        return ds
    return []


def push(msg):
    if not PUSH:
        return
    subprocess.run("git add data/hist/mg-*.json.gz", shell=True, check=True)
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
        return
    subprocess.run(["git", "commit", "-q", "-m", msg], check=True)
    for _ in range(5):
        if subprocess.run(["git", "pull", "-q", "--rebase"]).returncode == 0 and subprocess.run(["git", "push", "-q"]).returncode == 0:
            print(f"  已提交：{msg}", flush=True)
            return
        time.sleep(10)
    sys.exit("推送失敗，資料還在快取，重跑一次即可")


gz = lambda y: f"{OUT}/mg-{y}.json.gz"
cf = lambda y: f"{CACHE}/mg-{y}.json"
years = [y for y in range(Y1, Y0 - 1, -1) if not os.path.exists(gz(y))]
print(f"要抓的年份：{years or '都抓完了'}（已存在的跳過）", flush=True)
if not years:
    sys.exit(0)

# ── 先試抓並核對 ──
print("先試抓：", flush=True)
try:
    known = json.load(open("data/margin-history.json", encoding="utf-8"))["2023-11-01"]["loan"] / 1e5
except Exception:
    known = None
for d in ("2023-11-01", "2015-06-10", "2008-06-11"):
    x = day(d); time.sleep(SLEEP)
    print(f"  {d}：" + (f"融資 {x['l']:,.0f} 億、{len(x['b'])} 檔" if x else "抓不到"), flush=True)
    if d == "2023-11-01":
        if not x:
            sys.exit("抓不到資料：可能被證交所暫時擋住，過幾小時再跑；若一直失敗，把這幾行貼給 Claude。")
        if known and abs(x["l"] - known) > 1:
            sys.exit(f"和網站已有的數字不一致（應為 {known:,.0f} 億），先不抓，請把這幾行貼給 Claude。")

tot = len(years) * 247
n = sum(len(json.load(open(cf(y)))) for y in years if os.path.exists(cf(y)))
done = streak = 0
t1 = time.time()
for y in years:
    cal = calendar(y)
    Y = json.load(open(cf(y))) if os.path.exists(cf(y)) else {}
    save = lambda: json.dump(Y, open(cf(y), "w"), separators=(",", ":"))
    print(f"\n== {y} 年：{len(cal)} 個交易日，快取已有 {len(Y)} 天", flush=True)
    if not cal:
        print("  交易日曆不完整，這一年先跳過，重跑會再試", flush=True)
        continue
    for d in cal:
        if d in Y:
            continue
        if time.time() - T0 > LIMIT:
            save()
            print(f"\n時間到了，{y} 年抓到 {len(Y)} 天，進度已存。再按一次 Run workflow 就會接著抓。", flush=True)
            sys.exit(0)
        x = day(d); time.sleep(SLEEP)
        if not x:
            streak += 1
            print(f"  [失敗] {d}", flush=True)
            if streak >= 8:
                save()
                sys.exit("連續 8 天抓不到，可能被暫時擋住。進度已存，過幾小時再按一次 Run workflow。")
            continue
        streak = 0
        Y[d] = x; n += 1; done += 1
        if done % 10 == 0:
            p = min(1, n / tot)
            print(f"[{'█' * int(p * 20)}{'░' * (20 - int(p * 20))}] {p:6.1%}  {n}/{tot} 天  全部剩約 {hm((time.time() - t1) / done * max(0, tot - n))}  {d}・{x['l']:,.0f} 億、{len(x['b'])} 檔", flush=True)
        if done % 20 == 0:
            save()
    save()
    D = sorted(Y)
    if len(D) < len(cal) * .97:
        print(f"  {y} 年只抓到 {len(D)}/{len(cal)} 天，先不存檔，重跑會補", flush=True)
        continue
    codes = sorted({c for d in D for c in Y[d]["b"]})
    raw = json.dumps({"y": str(y), "dates": D, "loan": [Y[d]["l"] for d in D], "b": {c: [Y[d]["b"].get(c) for d in D] for c in codes}}, separators=(",", ":")).encode()
    open(gz(y), "wb").write(gzip.compress(raw, 9, mtime=0))
    print(f"  ✓ {y} 年完成：{len(D)} 天、{len(codes)} 檔、{os.path.getsize(gz(y)) / 1e6:.1f} MB", flush=True)
    push(f"歷史融資 {y} 年")
left = [y for y in years if not os.path.exists(gz(y))]
print("\n全部完成 🎉" if not left else f"\n還缺 {left}，再按一次 Run workflow 會補。", flush=True)
