#!/usr/bin/env python3
"""當天收盤後的新聞：給盤後整理的詳情頁 close.html。由 digest.py 呼叫（16:30、21:30、22:30），不另外排程。
只抓 data/news-feeds.json 裡「台灣財經」的 RSS，留當天 13:30 以後的，篩選和合併沿用盤前新聞的 news_filter.py。不用 AI、不用金鑰。
公司公告不在這裡抓：官方開放資料隔天早上才給齊，close.html 直接讀隔天早上的 news/日期.json。
每次和已存的合併，抓不到就沿用已存的，不會變少。"""
import datetime as dt, json, os, re, sys, time

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
TPE = dt.timezone(dt.timedelta(hours=8))
LIMIT = 240          # 最多花幾秒；某個網站卡住時不拖累後面的更新
KEEP = 30


def run(day, old=None):
    """回傳 {"at": "21:32", "news": [...]}；不是當天就原封不動回傳已存的"""
    now = dt.datetime.now(TPE)
    if day != now.strftime("%Y-%m-%d"):
        return old
    from news_collect import rss, clean
    import news_filter
    cut = dt.datetime.strptime(day + " 13:30", "%Y-%m-%d %H:%M").replace(tzinfo=TPE).timestamp()
    feeds = [f for f in json.load(open(f"{R}/data/news-feeds.json", encoding="utf-8"))["feeds"] if f.get("group") == "台灣財經"]
    items, seen, t0, ok = [], set(), time.time(), 0
    for n, f in enumerate(feeds, 1):
        if time.time() - t0 > LIMIT:
            print(f"[盤後新聞] 超過 {LIMIT} 秒，後面 {len(feeds) - n + 1} 個來源先跳過", flush=True)
            break
        data = rss(f["url"], f.get("kst", False)); cnt = 0
        ok += data is not None
        for x in data or []:
            t = clean(x["title"]); key = re.sub(r"[\s\W_]+", "", t)[:24]
            if not t or x["ts"] < cut or x["ts"] > now.timestamp() + 600 or key in seen or not re.match(r"https?://", x["url"] or ""):
                continue
            seen.add(key); cnt += 1
            items.append({"t": t, "u": x["url"], "ts": int(x["ts"]), "g": ["台灣財經"], "k": [], "s": [], "p": [], "f": False, "sc": 0, "src": f["name"]})
        print(f"[盤後新聞 {n}/{len(feeds)}] {n * 100 // len(feeds)}%  {f['name']}：{cnt} 則", flush=True)
    if not ok:
        return old
    out, _ = news_filter.run(items, pick=False)
    new = [{k: x[k] for k in ("t", "u", "ts", "src", "y", "z", "c") if x.get(k)} for x in out]
    have = {x["u"] for x in new}
    new += [x for x in (old or {}).get("news", []) if x["u"] not in have]
    rank = lambda x: -(min(x.get("c", 1), 8) * 2 + len(x.get("z", [])))
    new = sorted(new, key=lambda x: (rank(x), -x["ts"]))[:KEEP]
    print(f"盤後新聞：留 {len(new)} 則", flush=True)
    return {"at": now.strftime("%H:%M"), "news": new}


if __name__ == "__main__":
    r = run(dt.datetime.now(TPE).strftime("%Y-%m-%d"))
    for x in (r or {}).get("news", []):
        print(x.get("y"), x["t"], x["src"])
