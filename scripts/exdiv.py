"""歷年除息紀錄 → data/exdiv.json（交易日誌「自動找漏記的股利」用；只有公開資料，沒有任何個人持股）

來源：證交所「除權除息計算結果表」TWT49U、權息同一天的再查明細 TWT49UDetail；櫃買中心同名的表 exDailyQ_result。
每次只抓還沒抓過的月份，最近三個月每次重抓（一個月跑一次，漏跑一次也補得回來）。做不完會存進度，下次接著做。
格式：{"u":更新日, "done":{"T":[月份],"O":[月份]}, "wait":[["代號","日期"]], "r":{"代號":[["2019-07-02",5.0], …]}}
wait 是還沒查到現金部分的權息股票。
"""
import datetime as dt, json, os, re, sys, time
import requests

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "exdiv.json")
START, LIMIT, GAP = (2017, 1), 50 * 60, 3
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
T0 = time.time()
left = lambda: LIMIT - (time.time() - T0)


def num(s):
    m = re.search(r"-?\d[\d,]*\.?\d*", str(s))
    return float(m[0].replace(",", "")) if m else None


def day(s):
    a = re.findall(r"\d+", str(s))
    return f"{int(a[0]) + 1911}-{int(a[1]):02d}-{int(a[2]):02d}"


def get(url, **q):
    for i in range(3):
        try:
            r = requests.get(url, params=q, headers=H, timeout=30)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            print("  重試", i + 1, url.rsplit("/", 1)[-1], q, str(e)[:80])
            time.sleep(8 * (i + 1))
    return None


def twse(a, b):
    """→ ([(代號, 日期, 每股現金)], [(代號, 日期)] 要查明細的)；None＝沒抓到"""
    j = get("https://www.twse.com.tw/rwd/zh/exRight/TWT49U", startDate=f"{a:%Y%m%d}", endDate=f"{b:%Y%m%d}", response="json")
    if j is None:
        return None
    if not j.get("data"):
        return ([], []) if "沒有" in str(j.get("stat", "")) or str(j.get("stat", "")).upper() == "OK" else None
    f = j["fields"]
    D, C, V, K = (f.index(x) for x in ("資料日期", "股票代號", "權值+息值", "權/息"))
    ok, more = [], []
    for r in j["data"]:
        c, d, k = str(r[C]).strip(), day(r[D]), str(r[K]).strip()
        if k == "息":
            ok.append((c, d, num(r[V])))
        elif "息" in k:
            more.append((c, d))
    return ok, more


def detail(c, d):
    j = get("https://www.twse.com.tw/rwd/zh/exRight/TWT49UDetail", STK_NO=c, T1=d.replace("-", ""), response="json")
    if not j or not j.get("data"):
        return None
    i = next((i for i, x in enumerate(j.get("fields") or []) if "現金股利" in x), None)
    return None if i is None else num(j["data"][0][i]) or 0.0


def tpex(a, b):
    z = lambda x: f"{x.year - 1911}/{x:%m/%d}"
    j = get("https://www.tpex.org.tw/web/stock/exright/dailyquo/exDailyQ_result.php", l="zh-tw", d=z(a), ed=z(b), o="json")
    if j is None or not j.get("tables"):
        return None
    t = j["tables"][0]
    if not t.get("data"):
        return [], []
    f = [str(x).strip() for x in t["fields"]]
    D, C, V = f.index("除權息日期"), f.index("代號"), f.index("現金股利")
    R = [(str(r[C]).strip(), day(r[D]), num(r[V]) or 0.0) for r in t["data"]]
    if any(not (f"{a}" <= d <= f"{b}") for _, d, _ in R):       # 網站沒理會日期區間，這份不能用
        return None
    return R, []


def main():
    try:
        o = json.load(open(OUT, encoding="utf8"))
    except Exception:
        o = {}
    done = {k: set((o.get("done") or {}).get(k, [])) for k in "TO"}
    R = {(c, d): v for c, a in (o.get("r") or {}).items() for d, v in a}
    wait = {tuple(x) for x in o.get("wait") or []}
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()

    def save():
        r = {}
        for (c, d), v in sorted(R.items()):
            if v and v > 0:
                r.setdefault(c, []).append([d, round(v, 6)])
        x = {"u": str(now), "done": {k: sorted(v) for k, v in done.items()}, "wait": sorted(wait), "r": r}
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        with open(OUT + ".tmp", "w", encoding="utf8") as w:
            json.dump(x, w, ensure_ascii=False, separators=(",", ":"))
        os.replace(OUT + ".tmp", OUT)
        return sum(map(len, r.values()))

    ms = [(y, m) for y in range(START[0], now.year + 1) for m in range(1, 13) if (y, m) <= (now.year, now.month)][::-1]
    bad = 0
    for i, (y, m) in enumerate(ms):
        k = f"{y}-{m:02d}"
        a = dt.date(y, m, 1)
        b = min(now, (a + dt.timedelta(days=32)).replace(day=1) - dt.timedelta(days=1))
        for s, fn in (("T", twse), ("O", tpex)):
            if k in done[s] and i >= 3 or left() < 60:
                continue
            x = fn(a, b)
            time.sleep(GAP)
            if x is None:
                bad += 1
                print(k, "上市" if s == "T" else "上櫃", "沒抓到，下次再試")
                continue
            for c, d, v in x[0]:
                R[(c, d)] = v
            wait |= {z for z in x[1] if z not in R}
            done[s].add(k)
    save()
    for n, z in enumerate(sorted(wait, key=lambda z: z[1], reverse=True)):
        if left() < 60:
            break
        v = detail(*z)
        time.sleep(GAP)
        if v is None:
            continue
        R[z] = v
        wait.discard(z)
        if n % 50 == 49:
            save()
    # 只有配股的存 0，之後不用再查；寫檔時 0 不列出，所以把它留在 done 的月份裡就好
    n = save()
    print(f"除息 {n} 筆；上市 {len(done['T'])}／上櫃 {len(done['O'])} 個月，共 {len(ms)} 個月；待查 {len(wait)}；失敗 {bad}")
    if not done["T"] and not done["O"]:
        sys.exit("兩邊都沒抓到，請看上面的訊息")


if __name__ == "__main__":
    main()
