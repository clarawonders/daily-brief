#!/usr/bin/env python3
"""當天收盤後的新聞：給盤後整理的詳情頁 close.html。由 digest.py 呼叫（16:30、21:30、22:30），不另外排程。
只抓 data/news-feeds.json 裡「台灣財經」的 RSS，留當天 13:30 以後的，篩選和合併沿用盤前新聞的 news_filter.py。不用 AI、不用金鑰。
公司公告：Yahoo股市的 RSS 會當天刊出一部分重大訊息（標題是「公司名 主旨」），先挑出來當晚顯示，不保證齊全；
官方開放資料只有前一天的，隔天早上的 news/日期.json 有完整的，close.html 到時改用那份。
不抓公開資訊觀測站網頁：該站 robots.txt 和證交所使用條款都不允許未經同意的自動下載（2026-12-28 查證）。
每次和已存的合併，抓不到就沿用已存的，不會變少。"""
import datetime as dt, json, os, re, sys, time

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
TPE = dt.timezone(dt.timedelta(hours=8))
LIMIT = 240          # 最多花幾秒；某個網站卡住時不拖累後面的更新
KEEP = 30


def names():
    """要看的公司：{名稱: 代號}，範圍和盤前新聞的公司公告一樣（news_mops.watch）"""
    import news_mops
    W, V = news_mops.watch(), news_mops.jsobj("revenue-trade.js").get("v", {})
    return {str(V[c][4]).rstrip("*"): c for c in W if c in V and len(V[c]) > 4 and V[c][4]}


def ann_of(x, NM):
    """「公司名 主旨」格式的標題 → 公告；不是公告回傳 None"""
    import news_mops
    m = re.match(r"([^\s：:]{2,8}?)\*?\s+(.{6,})$", x["t"])
    if not m or m.group(1) not in NM:
        return None
    s = m.group(2)
    if not re.search(r"公告|本公司|董事會|子公司|受邀參加|澄清|說明會", s):
        return None                                    # 一般新聞標題也會用公司名開頭
    y = news_mops.kind(s) or ("重大事件" if re.search(r"復工|勞動檢查|主管機關|指示", s) else None)
    if not y:
        return None
    return {"t": f"{m.group(1)}：" + re.sub(r"^(公告)?本公司", "", s)[:90], "c0": NM[m.group(1)], "ts": x["ts"], "y": y, "u": x["u"], "src": x["src"]}


def run(day, old=None):
    """回傳 {"at": "21:32", "news": [...], "ann": [...]}；不是當天就原封不動回傳已存的"""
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
    try:
        NM = names()
    except Exception as e:
        NM = {}; print(f"[盤後新聞] 公司名單讀取失敗，公告先不挑：{type(e).__name__} {e}", flush=True)
    ann, rest = [], []
    for x in items:
        a = ann_of(x, NM)
        (ann if a else rest).append(a or x)
    k = lambda a: (a["c0"], a["t"][:30])
    got = {k(a) for a in ann}
    ann += [a for a in (old or {}).get("ann", []) if k(a) not in got]
    out, _ = news_filter.run(rest, pick=False)
    new = [{k: x[k] for k in ("t", "u", "ts", "src", "y", "z", "c") if x.get(k)} for x in out]
    have = {x["u"] for x in new}
    new += [x for x in (old or {}).get("news", []) if x["u"] not in have]
    rank = lambda x: -(min(x.get("c", 1), 8) * 2 + len(x.get("z", [])))
    new = sorted(new, key=lambda x: (rank(x), -x["ts"]))[:KEEP]
    print(f"盤後新聞：留 {len(new)} 則，公司公告 {len(ann)} 則", flush=True)
    return {"at": now.strftime("%H:%M"), "news": new, "ann": sorted(ann, key=lambda a: -a["ts"])[:KEEP]}


if __name__ == "__main__":
    r = run(dt.datetime.now(TPE).strftime("%Y-%m-%d"))
    for x in (r or {}).get("news", []):
        print(x.get("y"), x["t"], x["src"])
    for x in (r or {}).get("ann", []):
        print("公告", x["y"], x["t"])
