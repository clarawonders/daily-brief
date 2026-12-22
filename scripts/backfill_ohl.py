#!/usr/bin/env python3
"""補歷史開盤、最高、最低價（回測「漲停打開」「衝高回落」「跳空」用）。手動跑，跑完不用再跑。

・存到 data/ohl/ohl-YYYY.json.gz：dates 日期、o 開盤、h 最高、l 最低（每檔一列，位置對應日期）。收盤和成交值沿用 data/hist。
・要先有同一年的 data/hist/px-YYYY.json.gz（用它的交易日，也拿它的收盤價核對有沒有抓錯）。
・網站每天的更新和頁面都不讀這些檔案，不會影響畫面。沒有還原除權息。
・一年抓完就提交一次；時間到或被擋就把進度存進快取，再按一次 Run workflow 會接著抓。
環境變數：OHL_YEARS=2026,2025,2024,2020,2019,2018  OHL_MINUTES=315  OHL_PUSH=1  OHL_SLEEP=3
"""
import datetime as dt, gzip, json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from update_trade import get_json, keep
from update_index import num

YEARS = [y.strip() for y in (os.environ.get("OHL_YEARS") or "2026,2025,2024,2020,2019,2018").split(",") if y.strip()]
LIMIT = float(os.environ.get("OHL_MINUTES") or 315) * 60
SLEEP = float(os.environ.get("OHL_SLEEP") or 3)
PUSH = os.environ.get("OHL_PUSH") == "1"
HIST, OUT, CACHE = "data/hist", "data/ohl", ".cache/ohl"
os.makedirs(OUT, exist_ok=True)
os.makedirs(CACHE, exist_ok=True)
T0 = time.time()


def hm(s):
    h, m = divmod(int(s / 60), 60)
    return f"{h} 小時 {m} 分" if h else f"{m} 分"


def pick(fields, data):
    """個股行情表 → {代號: [開, 高, 低, 收]}；不是行情表回 None"""
    fl = [str(f).replace(" ", "").strip() for f in fields]
    at = lambda *ns: next((i for i, f in enumerate(fl) if f in ns), None)
    ic, io, ih, il, ip = at("證券代號", "代號", "股票代號"), at("開盤價", "開盤"), at("最高價", "最高"), at("最低價", "最低"), at("收盤價", "收盤")
    if None in (ic, io, ih, il, ip):
        return None
    out = {}
    for r in data or []:
        if len(r) <= max(ic, io, ih, il, ip):
            continue
        c, v = str(r[ic]).strip(), [num(r[i]) for i in (io, ih, il, ip)]
        if keep(c) and all(v):
            out[c] = v
    return out


def grab(urls):
    """{代號: [開高低收]}；{}＝有回應但沒資料；None＝連不上"""
    res = None
    for u in urls:
        j = get_json(u)
        if j is None:
            continue
        res = {}
        tb = [(t.get("fields") or [], t.get("data") or []) for t in j.get("tables") or []]
        tb += [(j["fields" + k], j.get("data" + k) or []) for k in ("9", "8", "") if j.get("fields" + k)]
        for f, d in tb:
            x = pick(f, d)
            if x:
                return x
        if j.get("aaData"):                      # 櫃買舊版：0 代號、2 收盤、4 開盤、5 最高、6 最低
            x = {}
            for r in j["aaData"]:
                v = [num(r[i]) for i in (4, 5, 6, 2)] if len(r) > 6 else [None]
                if keep(str(r[0]).strip()) and all(v):
                    x[str(r[0]).strip()] = v
            if x:
                return x
    return res


def day(d):
    """抓一天上市＋上櫃；有一邊抓不到就回 None"""
    x = dt.date.fromisoformat(d)
    a = grab([f"https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?date={x:%Y%m%d}&type=ALLBUT0999&response=json"])
    time.sleep(SLEEP)
    b = grab([f"https://www.tpex.org.tw/www/zh-tw/afterTrading/otc?date={x:%Y/%m/%d}&type=EW&response=json",
              f"https://www.tpex.org.tw/web/stock/aftertrading/daily_close_quotes/stk_quote_result.php?l=zh-tw&d={x.year - 1911}/{x:%m/%d}"])
    time.sleep(SLEEP)
    return (a, b)


def check(got, C, i):
    """跟既有收盤價核對：回 (可比對檔數, 收盤相同比例, 高低價合理比例)"""
    n = same = ok = 0
    for c, (o, h, l, p) in got.items():
        q = C.get(c, [])
        q = q[i] if i < len(q) else None
        if not q:
            continue
        n += 1
        same += abs(q - p) < 1e-6
        ok += l <= min(o, p) + 1e-9 and h >= max(o, p) - 1e-9
    return n, same / n if n else 0, ok / n if n else 0


def push(msg):
    if not PUSH:
        return
    subprocess.run(["git", "add", OUT], check=True)
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
        return
    subprocess.run(["git", "commit", "-q", "-m", msg], check=True)
    for _ in range(4):
        if subprocess.run(["git", "pull", "-q", "--rebase"]).returncode == 0 and subprocess.run(["git", "push", "-q"]).returncode == 0:
            print(f"  已提交：{msg}", flush=True)
            return
        time.sleep(10)
    sys.exit("推送失敗，資料還在快取，重跑一次即可")


def hist(y):
    p = f"{HIST}/px-{y}.json.gz"
    return json.load(gzip.open(p, "rt", encoding="utf8")) if os.path.exists(p) else None


def done_file(y, dates):
    p = f"{OUT}/ohl-{y}.json.gz"
    return os.path.exists(p) and len(json.load(gzip.open(p, "rt", encoding="utf8"))["dates"]) >= len(dates) * .97


todo = []
for y in YEARS:
    H = hist(y)
    if not H:
        print(f"{y} 年沒有 data/hist 收盤價，先跳過（要先跑「補 2020 年以前收盤價」）", flush=True)
    elif done_file(y, H["dates"]):
        print(f"{y} 年已經抓完，跳過", flush=True)
    else:
        todo.append((y, H))
if not todo:
    print("沒有要抓的年份，都完成了。")
    sys.exit(0)
print("要抓：" + "、".join(y for y, _ in todo), flush=True)

# ── 先試抓：最新、中間、最舊各一天，收盤價要跟既有資料一致 ──
print("先試抓並核對：", flush=True)
bad = 0
picks = {todo[k][0]: todo[k] for k in (0, len(todo) // 2, -1)}
for y, H in picks.values():
    i = len(H["dates"]) // 2
    a, b = day(H["dates"][i])
    for nm, x in (("上市", a), ("上櫃", b)):
        n, s, o = check(x or {}, H["c"], i)
        good = n >= 300 and s >= .98 and o >= .98
        bad += not good
        print(f"  {H['dates'][i]} {nm}：{len(x or {})} 檔，收盤相同 {s:.1%}，高低價合理 {o:.1%} {'✓' if good else '✗'}", flush=True)
if bad:
    sys.exit("試抓沒通過，先不抓，免得存到錯的資料。可能是暫時被擋（過幾小時再跑），或網站改了欄位（把上面幾行貼給 Claude）。")

tot = sum(len(H["dates"]) for _, H in todo)
cf = lambda y: f"{CACHE}/ohl-{y}.json"
CA = {y: (json.load(open(cf(y))) if os.path.exists(cf(y)) else {}) for y, _ in todo}
n, fresh, streak, t1 = sum(map(len, CA.values())), 0, 0, time.time()
for y, H in todo:
    Y = CA[y]
    save = lambda: json.dump(Y, open(cf(y), "w"), separators=(",", ":"))
    print(f"\n== {y} 年：{len(H['dates'])} 個交易日，已有 {len(Y)} 天", flush=True)
    for i, d in enumerate(H["dates"]):
        if d in Y:
            continue
        if time.time() - T0 > LIMIT:
            save()
            print(f"\n時間到了，{y} 年抓到 {len(Y)} 天，進度已存。再按一次 Run workflow 會接著抓。", flush=True)
            sys.exit(0)
        a, b = day(d)
        got = {**(b or {}), **(a or {})}
        m, s, _ = check(got, H["c"], i)
        if not a or not b or m < 600 or s < .97:
            streak += 1
            print(f"  [略過] {d} 上市 {len(a or {})}、上櫃 {len(b or {})} 檔，收盤相同 {s:.0%}", flush=True)
            if streak >= 8:
                save()
                sys.exit("連續 8 天有問題，可能被暫時擋住。進度已存，過幾小時再按一次 Run workflow。")
            continue
        streak = 0
        Y[d] = {c: v[:3] for c, v in got.items()}
        n += 1
        fresh += 1
        if fresh % 10 == 0:
            p = n / tot
            print(f"[{'█' * int(p * 20)}{'░' * (20 - int(p * 20))}] {p:6.1%}  {n}/{tot} 天  剩約 {hm((time.time() - t1) / fresh * (tot - n))}  {d}", flush=True)
        if fresh % 20 == 0:
            save()
    save()
    D = sorted(Y)
    if len(D) < len(H["dates"]) * .97:
        print(f"  {y} 年只有 {len(D)}/{len(H['dates'])} 天，先不存檔，重跑會補", flush=True)
        continue
    cs = sorted({c for d in D for c in Y[d]})
    g = lambda k: {c: [(Y[d].get(c) or (None, None, None))[k] for d in D] for c in cs}
    raw = json.dumps({"y": y, "dates": D, "o": g(0), "h": g(1), "l": g(2)}, separators=(",", ":")).encode()
    p = f"{OUT}/ohl-{y}.json.gz"
    open(p, "wb").write(gzip.compress(raw, 9, mtime=0))
    print(f"  ✓ {y} 年完成：{len(D)} 天、{len(cs)} 檔、{os.path.getsize(p) / 1e6:.1f} MB", flush=True)
    push(f"歷史開高低價 {y} 年")
left = [y for y, H in todo if not done_file(y, H["dates"])]
print("\n全部完成 🎉" if not left else f"\n還缺 {'、'.join(left)}，再按一次 Run workflow 會補。", flush=True)
