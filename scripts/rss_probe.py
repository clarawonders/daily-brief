# 一次性測試：找出各新聞網站實際能用的 RSS 網址，回報每個抓到幾則、最新一則多久前、範例標題
# 結果會寫在 Actions 這次執行的「Summary」頁面（表格），也印在紀錄裡
import os, re, time, datetime as dt
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
import requests

TPE = dt.timezone(dt.timedelta(hours=8))
UA = {"User-Agent": "Mozilla/5.0 (compatible; daily-brief-rss-probe)"}

# (名稱, 首頁（找 RSS 連結用）, 候選 RSS 網址…)
SOURCES = [
    ("Yahoo股市・台股動態", "", ["https://tw.stock.yahoo.com/rss?category=tw-market"]),
    ("TechNews 科技新報", "https://technews.tw/", ["https://technews.tw/feed/"]),
    ("EE Times Taiwan", "https://www.eettaiwan.com/", ["https://www.eettaiwan.com/feed/"]),
    ("mashdigi", "https://mashdigi.com/", ["https://mashdigi.com/feed/"]),
    ("TrendForce 中文", "https://www.trendforce.com.tw/presscenter/news", ["https://www.trendforce.com.tw/feed/", "https://www.trendforce.com.tw/presscenter/rss"]),
    ("TrendForce 英文", "https://www.trendforce.com/news/", ["https://www.trendforce.com/news/feed/"]),
    ("自由時報財經", "https://ec.ltn.com.tw/", ["https://news.ltn.com.tw/rss/business.xml", "https://ec.ltn.com.tw/rss/all.xml"]),
    ("Tom's Hardware", "https://www.tomshardware.com/", ["https://www.tomshardware.com/feeds/all", "https://www.tomshardware.com/feeds.xml"]),
    ("Wccftech", "https://wccftech.com/", ["https://wccftech.com/feed/"]),
    ("ServeTheHome", "https://www.servethehome.com/", ["https://www.servethehome.com/feed/"]),
    ("The Next Platform", "https://www.nextplatform.com/", ["https://www.nextplatform.com/feed/"]),
    ("MacRumors", "https://www.macrumors.com/", ["https://feeds.macrumors.com/MacRumors-All"]),
    ("SCMP 科技", "https://www.scmp.com/tech", ["https://www.scmp.com/rss/36/feed", "https://www.scmp.com/rss/320663/feed"]),
    ("NVIDIA 新聞室", "https://nvidianews.nvidia.com/", ["https://nvidianews.nvidia.com/releases.xml", "https://nvidianews.nvidia.com/rss", "https://blogs.nvidia.com/feed/"]),
    ("THE ELEC（韓）", "https://www.thelec.kr/", ["https://www.thelec.kr/rss/allArticle.xml", "https://www.thelec.net/rss/allArticle.xml"]),
    ("ETNews（韓）", "https://www.etnews.com/", ["https://rss.etnews.com/Section901.xml", "https://rss.etnews.com/06.xml"]),
    ("BusinessKorea", "https://www.businesskorea.co.kr/", ["https://www.businesskorea.co.kr/rss/allArticle.xml"]),
    ("韓國經濟 IT", "https://www.hankyung.com/tech", ["https://www.hankyung.com/feed/it", "https://www.hankyung.com/feed/all-news"]),
    ("The Public（韓）", "https://www.thepublic.kr/", ["https://www.thepublic.kr/rss/allArticle.xml"]),
]

def parse(content):
    root = ET.fromstring(content)
    out = []
    for it in root.iter():
        tag = it.tag.split("}")[-1]
        if tag not in ("item", "entry"):
            continue
        get = lambda name: next((c for c in it if c.tag.split("}")[-1] == name), None)
        t = get("title"); title = (t.text or "").strip() if t is not None else ""
        d = next((x for x in (get("pubDate"), get("published"), get("updated"), get("date")) if x is not None), None)  # Element 沒有子節點時布林值是 False，不能用 or
        ts = None
        if d is not None and d.text:
            try:
                ts = parsedate_to_datetime(d.text.strip()).timestamp()
            except Exception:
                try:
                    ts = dt.datetime.fromisoformat(d.text.strip().replace("Z", "+00:00")).timestamp()
                except Exception:
                    pass
        out.append((title, ts))
    return out

def try_url(url):
    try:
        r = requests.get(url, headers=UA, timeout=(10, 25))
        if r.status_code != 200:
            return None, f"HTTP {r.status_code}"
        items = parse(r.content)
        if not items:
            return None, "不是 RSS／沒有文章"
        return items, ""
    except Exception as e:
        return None, str(e)[:60]

def discover(home):
    if not home:
        return []
    try:
        h = requests.get(home, headers=UA, timeout=(10, 25)).text
        urls = re.findall(r'<link[^>]+type="application/(?:rss|atom)\+xml"[^>]*href="([^"]+)"', h)
        urls += re.findall(r'<link[^>]+href="([^"]+)"[^>]*type="application/(?:rss|atom)\+xml"', h)
        return [requests.compat.urljoin(home, u) for u in dict.fromkeys(urls)]
    except Exception:
        return []

rows = []; now = time.time()
for n, (name, home, cands) in enumerate(SOURCES, 1):
    ok = None; why = []
    for u in cands + [x for x in discover(home) if x not in cands]:
        items, err = try_url(u)
        if items:
            ok = (u, items); break
        why.append(err)
        time.sleep(1)
    if ok:
        u, items = ok
        ts = [t for _, t in items if t]
        latest = max(ts) if ts else None
        age = f"{(now - latest) / 3600:.1f} 小時前" if latest else "沒有日期"
        day = sum(1 for t in ts if now - t < 30 * 3600)
        rows.append((name, "✅", u, len(items), day, age, items[0][0][:40]))
    else:
        rows.append((name, "❌", "；".join(dict.fromkeys(why))[:80] or "找不到 RSS", 0, 0, "", ""))
    print(f"[{n}/{len(SOURCES)}] {rows[-1][1]} {name}：{rows[-1][2]}（{rows[-1][3]} 則，30 小時內 {rows[-1][4]} 則，最新 {rows[-1][5]}）", flush=True)

md = ["| 來源 | 結果 | RSS 網址／原因 | 則數 | 30 小時內 | 最新 | 範例標題 |", "| --- | --- | --- | --- | --- | --- | --- |"]
md += ["| " + " | ".join(str(c).replace("|", "／") for c in r) + " |" for r in rows]
ok = sum(1 for r in rows if r[1] == "✅")
md.insert(0, f"### RSS 測試結果：{ok}／{len(rows)} 個可用（{dt.datetime.now(TPE):%m/%d %H:%M}）\n")
print("\n".join(md))
if os.environ.get("GITHUB_STEP_SUMMARY"):
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
