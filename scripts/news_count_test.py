#!/usr/bin/env python3
"""見報則數測試（一次性）：抓一批樣本股票在某段期間每天的新聞則數，看新聞熱度和股價的關係。
樣本是一組股票和期間，沒有標記，不是推薦。資料：FinMind TaiwanStockNews，一次請求只給一檔一天。
輸出 data/news-count-test.json：{"代號|開始|結束": {日期: [全部, 網友貼文, 制式快訊, 媒體新聞, 去掉重複後的媒體新聞]}}，只存則數、不存標題。
進度每 20 次存一次；額度用完會等，時間到就先存檔，再按一次執行會接著抓。
環境變數：FINMIND_TOKEN（可不設，沒設速度減半）、NC_MIN（最多跑幾分鐘，預設 320）"""
import datetime as dt, json, os, re, sys, time

API = "https://api.finmindtrade.com/api/v4/data"
OUT = os.environ.get("NC_FILE", "data/news-count-test.json")
TK = os.environ.get("FINMIND_TOKEN", "")
GAP = float(os.environ.get("NC_GAP", 6.4 if TK else 12.8))
LIMIT = float(os.environ.get("NC_MIN", 320)) * 60
SAMPLE = """6831,2026-03-09,2026-04-16;3583,2025-07-02,2025-08-07;2618,2025-10-21,2025-11-26;2408,2025-08-01,2025-09-10;5274,2025-10-01,2025-11-07;3443,2025-07-01,2025-08-05;6263,2026-11-06,2026-12-11;1605,2025-07-22,2025-08-27;4971,2026-03-11,2026-04-17;1795,2025-12-29,2026-02-04;2485,2025-11-24,2025-12-30;6922,2026-11-06,2026-12-15;4749,2025-10-01,2025-11-10;6188,2025-09-03,2025-10-13;4174,2026-08-17,2026-09-23;3026,2026-02-03,2026-03-19;1476,2026-07-14,2026-08-20;2880,2026-03-23,2026-05-04;3491,2025-10-20,2025-11-27;6498,2026-08-17,2026-09-21;4938,2020-03-03,2020-04-08;2365,2025-08-04,2025-09-10;3533,2025-12-30,2026-02-04;3030,2026-03-09,2026-04-16;3094,2026-11-09,2026-12-16;2606,2025-12-19,2026-01-28;3189,2025-09-03,2025-10-14;8210,2025-07-02,2025-08-07;3707,2026-03-23,2026-05-05;4967,2026-07-15,2026-08-19;2486,2025-12-16,2026-01-23;2417,2020-04-30,2020-06-05;3450,2025-07-10,2025-08-12;2615,2026-07-15,2026-08-19;2885,2026-03-03,2026-04-08;6415,2025-08-29,2025-10-02;6005,2025-06-10,2025-07-14;3234,2020-05-05,2020-06-08;6488,2025-06-09,2025-07-10;6446,2025-12-08,2026-01-13;4168,2023-10-18,2023-11-23;8299,2025-08-04,2025-09-10;2481,2025-08-01,2025-09-09;2049,2026-03-05,2026-04-09;5536,2026-03-06,2026-04-15;6535,2023-10-19,2023-11-23;6505,2026-06-05,2026-07-17;1711,2025-12-15,2026-01-23;3035,2025-12-08,2026-01-12;3587,2026-03-31,2026-05-08;8358,2025-06-10,2025-07-15;1325,2020-03-03,2020-04-06;6739,2026-01-22,2026-03-10;2313,2025-07-10,2025-08-13;3131,2025-11-20,2025-12-30;2427,2026-11-05,2026-12-10;6510,2025-07-03,2025-08-07;8996,2025-08-28,2025-10-01;6683,2025-12-17,2026-01-23;3680,2026-03-10,2026-04-15;8028,2026-03-18,2026-04-27;8046,2025-06-04,2025-07-11;1785,2026-01-26,2026-03-13;6788,2026-06-08,2026-07-15;3260,2025-07-23,2025-08-28;2609,2026-07-15,2026-08-19;2316,2026-04-02,2026-05-12;2059,2026-03-11,2026-04-15;3563,2026-03-16,2026-04-24;2338,2026-01-29,2026-03-18"""
FORUM = re.compile(r"爆料同學會|股市同學會|PTT|Dcard|Mobile01|討論區")
AUTO = re.compile(r"【公告】|【數報】|數報】|營收速報|營收快訊|^營收[：:]|盤中快報|注意股|處置股|資券|融資|融券|三大法人|即時新聞】.{0,20}盤中|個股新聞|股價走勢|技術分析")


def kind(rows):
    """[全部, 網友貼文, 制式快訊, 媒體新聞, 去重後媒體新聞]"""
    f = a = 0; med = []
    for r in rows:
        t = str(r.get("title") or "")
        if FORUM.search(t): f += 1
        elif AUTO.search(t): a += 1
        else: med.append(re.sub(r"[\W_]", "", re.sub(r"\s[-|｜–]\s?[^-|｜–]{1,30}$", "", t))[:16])
    return [len(rows), f, a, len(med), len(set(med))]


def days(a, b):
    x, e = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
    while x <= e:
        if x.weekday() < 5: yield x.isoformat()
        x += dt.timedelta(days=1)


def save(o):
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    json.dump(o, open(OUT + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); os.replace(OUT + ".tmp", OUT)


def fetch(c, d):
    import requests
    r = requests.get(API, params={"dataset": "TaiwanStockNews", "data_id": c, "start_date": d}, headers={"Authorization": f"Bearer {TK}"} if TK else {}, timeout=(15, 60))
    if r.status_code in (402, 429): return "wait"
    if r.status_code in (401, 403): raise SystemExit(f"[停止] FinMind 回應 {r.status_code}，可能是金鑰失效或被擋：{r.text[:120]}")
    r.raise_for_status(); j = r.json()
    if j.get("status") != 200: raise RuntimeError(str(j.get("msg"))[:120])
    return [x for x in j.get("data") or [] if str(x.get("date", ""))[:10] == d]


def main(fetch=fetch):
    try: o = json.load(open(OUT, encoding="utf-8"))
    except Exception: o = {}
    todo = [("|".join([c, a, b]), c, d) for c, a, b in (x.split(",") for x in SAMPLE.split(";")) for d in days(a, b)]
    n = len(todo); left = [x for x in todo if x[2] not in o.get(x[0], {})]; done = n - len(left); t0 = last = time.time(); bad = got = 0
    print(f"見報則數測試：共 {n} 次請求，已完成 {done}，這次要抓 {len(left)}；金鑰{'有' if TK else '沒有'}設定，每次間隔 {GAP} 秒，約需 {len(left) * GAP / 3600:.1f} 小時", flush=True)
    for i, (k, c, d) in enumerate(left, 1):
        if time.time() - t0 > LIMIT:
            print("[時間到] 已存檔，再執行一次會接著抓", flush=True); break
        for tr in range(8):
            try: r = fetch(c, d)
            except (RuntimeError, OSError) as e:
                print(f"   [重試 {tr + 1}] {c} {d}：{type(e).__name__} {str(e)[:80]}", flush=True); time.sleep(min(60, GAP * 2 * (tr + 1))); r = None; continue
            if r == "wait":
                if time.time() - t0 + 600 > LIMIT: break
                print("   [額度用完] 等 10 分鐘再試", flush=True); time.sleep(GAP and 600); r = None; continue
            break
        if not isinstance(r, list):
            bad += 1
            if bad >= 15: print("[停止] 連續失敗太多次，先存檔", flush=True); break
            continue
        bad = 0; got += 1; o.setdefault(k, {})[d] = kind(r)
        if i % 20 == 0 or i == len(left):
            save(o); p = done + i; el = time.time() - t0
            print(f"[{p}/{n}] {'█' * (p * 20 // n):<20} {p * 100 // n:3}%　約剩 {el / i * (len(left) - i) / 60:.0f} 分鐘", flush=True)
        time.sleep(max(0, last + GAP - time.time())); last = time.time()
    save(o); m = sum(len(v) for v in o.values())
    print(f"{'全部完成' if m >= n else '還沒抓完，請再執行一次'}：{m}/{n}（這次 {got}）", flush=True)


if __name__ == "__main__":
    main()
