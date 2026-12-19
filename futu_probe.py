# 一次性測試：GitHub 能不能自動讀到富途「要聞」頁和文章內文（特別是每天的「成交額 TOP20」）
# 結果存成 data/futu-probe.json（只有標題、字數和前 120 字），給之後寫正式程式用。不需要登入或金鑰。
import json, re, sys, time, datetime as dt
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}
MAIN = "https://news.futunn.com/hk/main"
API = "https://ai-news-search.futunn.com/news_search"
T0, N, OUT = time.time(), 5, {"at": dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")}

def step(i, s):
    el = time.time() - T0
    eta = f"，約剩 {el / (i - 1) * (N - i + 1):.0f} 秒" if i > 1 else ""
    print(f"[{i}/{N}] {'█' * i}{'░' * (N - i)} {i * 100 // N}% {s}{eta}", flush=True)

def strip(h):
    h = re.sub(r"<(script|style)\b.*?</\1>", " ", h, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)).strip()

def plain(url):
    try:
        r = requests.get(url, headers=UA, timeout=30)
        x = strip(r.text)
        return {"http": r.status_code, "html": len(r.text), "text": len(x), "posts": len(set(re.findall(r"/(?:post|flash)/(\d+)", r.text))), "head": x[:120]}
    except Exception as e:
        return {"error": str(e)[:200]}

step(1, "用搜尋接口找「成交額 TOP20」")
top = None
try:
    j = requests.get(API, params={"keyword": "成交額 TOP20", "size": 20, "news_type": 1, "lang": "zh-HK", "sort_type": 2},
                     headers={"User-Agent": "futunn-news-search/0.0.2 (Skill)"}, timeout=30).json()
    L = j.get("data") or []
    OUT["search"] = {"n": len(L), "keys": sorted(L[0].keys()) if L else [], "titles": [str(x.get("title"))[:80] for x in L[:10]]}
    hit = [x for x in L if re.search(r"TOP\s*20", str(x.get("title")), re.I)]
    if hit:
        top = next((str(v) for v in hit[0].values() if isinstance(v, str) and v.startswith("http")), None)
        OUT["search"]["top20"] = {"title": hit[0].get("title"), "url": top, "textlen": {k: len(str(v)) for k, v in hit[0].items()}}
    print(f"   找到 {len(L)} 則，TOP20 {len(hit)} 則", flush=True)
except Exception as e:
    OUT["search"] = {"error": str(e)[:200]}
    print("   失敗：", e, flush=True)

step(2, "直接讀要聞頁（不開瀏覽器）")
OUT["main_plain"] = plain(MAIN)
print("  ", {k: v for k, v in OUT["main_plain"].items() if k != "head"}, flush=True)

step(3, "用瀏覽器開要聞頁")
items = []
try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(locale="zh-HK", timezone_id="Asia/Taipei")
        pg.goto(MAIN, timeout=60000, wait_until="domcontentloaded")
        pg.wait_for_selector("a[href*='/post/']", timeout=30000)
        items = pg.evaluate("[...document.querySelectorAll(\"a[href*='/post/'],a[href*='/flash/']\")].map(a=>[(a.querySelector('h2')||a).innerText.trim(),a.href])")
        OUT["main_browser"] = {"n": len(items), "titles": [x[0][:80] for x in items[:40]]}
        print(f"   要聞 {len(items)} 則", flush=True)
        top = next((u for t, u in items if re.search(r"TOP\s*20", t, re.I)), top)
        step(4, "用瀏覽器讀內文")
        OUT["post_browser"] = []
        for u in [x for x in [top] if x] + [u for t, u in items if "/post/" in u and u != top][:2]:
            pg.goto(u, timeout=60000, wait_until="domcontentloaded")
            pg.wait_for_timeout(5000)
            x = " ".join(pg.evaluate("[...document.querySelectorAll('p')].map(e=>e.innerText.trim()).filter(Boolean)"))
            OUT["post_browser"].append({"url": u.split("?")[0], "len": len(x), "ranks": len(re.findall(r"第\s*\d+\s*名", x)), "head": x[:120]})
            print(f"   {len(x)} 字，名次 {OUT['post_browser'][-1]['ranks']} 個", flush=True)
            time.sleep(3)
        b.close()
except Exception as e:
    OUT["browser_error"] = str(e)[:300]
    print("   瀏覽器失敗：", str(e)[:300], flush=True)

step(5, "直接讀 TOP20 內文（不開瀏覽器）")
OUT["post_plain"] = plain(top) if top else {"error": "沒有網址"}
print("  ", {k: v for k, v in OUT["post_plain"].items() if k != "head"}, flush=True)
json.dump(OUT, open("data/futu-probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
ok = any(x.get("ranks", 0) >= 15 for x in OUT.get("post_browser", []))
print("結論：TOP20 內文", "讀得到" if ok else "讀不到，請把 data/futu-probe.json 交給 Claude 看", flush=True)
