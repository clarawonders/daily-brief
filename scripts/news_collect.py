# 盤前新聞清單：每天早上用關鍵字到富途公開新聞搜尋抓標題，只留最近 30 小時，去重、標訊號詞，存成 news/YYYY-MM-DD.json
# 來源：富途公開的新聞搜尋接口（不需登入、不需 API 金鑰）https://ai-news-search.futunn.com/news_search
# 關鍵字在 data/news-keywords.json，可自行增減。
import json, os, re, sys, time, datetime as dt
import requests

API = "https://ai-news-search.futunn.com/news_search"
HDR = {"User-Agent": "futunn-news-search/0.0.2 (Skill)"}
HOURS = 30          # 只留最近幾小時的新聞
KEEP_DAYS = 30      # news/ 資料夾只保留最近 30 天，省 repo 空間
TPE = dt.timezone(dt.timedelta(hours=8))

def get(kw):
    for k in range(3):
        try:
            r = requests.get(API, params={"keyword": kw, "size": 20, "news_type": 1, "lang": "zh-HK", "sort_type": 2},
                             headers=HDR, timeout=(10, 30))
            j = r.json()
            if j.get("code") == 0:
                return j.get("data") or []
            print(f"   [{kw}] 回應錯誤：{j.get('message')}", flush=True)
        except Exception as e:
            print(f"   [{kw}] 第 {k+1} 次失敗：{e}", flush=True)
        time.sleep(3 * (k + 1))
    return None

def ts(t):
    try:
        t = float(t)
        return t / 1000 if t > 1e12 else t
    except Exception:
        return None

def clean(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()

def main():
    K = json.load(open("data/news-keywords.json", encoding="utf-8"))
    focus = K.get("focus", [])
    voices = K.get("voices", {})        # 特別注意的人物：{"川普": ["川普","特朗普","Trump"], ...}
    groups = [("重點追蹤", focus), ("川普・馬斯克・黃仁勳", [w for ws in voices.values() for w in ws])] + list(K["search"].items())
    tags = sorted(set(K.get("tag_only", [])), key=len, reverse=True)
    jobs = [(g, kw) for g, kws in groups for kw in kws]
    now = time.time(); cut = now - HOURS * 3600
    items = {}; fail = 0; t0 = time.time()
    for n, (g, kw) in enumerate(jobs, 1):
        data = get(kw)
        if data is None:
            fail += 1
        for it in data or []:
            t = ts(it.get("publish_time"))
            if not t or t < cut:
                continue
            title = clean(it.get("title"))
            if not title:
                continue
            key = str(it.get("news_id") or it.get("url") or title)
            x = items.setdefault(key, {"t": title, "u": it.get("url", ""), "ts": int(t), "g": [], "k": []})
            if g not in x["g"]: x["g"].append(g)
            if kw not in x["k"]: x["k"].append(kw)
        el = time.time() - t0
        eta = el / n * (len(jobs) - n)
        print(f"[{n}/{len(jobs)}] {n*100//len(jobs)}%  {g}｜{kw}：{len(data or [])} 則（累計 {len(items)} 則）ETA {eta:.0f}s", flush=True)
        time.sleep(1)
    # 標題幾乎一樣的（同一則新聞不同來源／簡繁）只留一則
    seen = {}; out = []
    for x in sorted(items.values(), key=lambda x: -x["ts"]):
        norm = re.sub(r"[\s\W_]+", "", x["t"])[:24]
        if norm in seen:
            y = seen[norm]
            for f in ("g", "k"):
                y[f] += [v for v in x[f] if v not in y[f]]
            continue
        seen[norm] = x; out.append(x)
    for x in out:
        x["s"] = [w for w in tags if w in x["t"]]                     # 標題裡出現的訊號詞
        x["f"] = any(w.lower() in x["t"].lower() for w in focus + ["3661"])   # 標題真的提到世芯才算重點
        x["p"] = [name for name, ws in voices.items() if any(w.lower() in x["t"].lower() for w in ws)]   # 標題提到的特別人物
        x["sc"] = (5 if x["f"] else 0) + (4 if x["p"] else 0) + 2 * len(x["s"]) + len(x["k"])  # 排序分數
    day = dt.datetime.now(TPE).strftime("%Y-%m-%d")
    if len(jobs) and fail > len(jobs) * 0.6:
        sys.exit(f"[錯誤] {fail}/{len(jobs)} 個關鍵字都抓不到，今天先不覆蓋")
    os.makedirs("news", exist_ok=True)
    body = {"d": day, "at": dt.datetime.now(TPE).strftime("%H:%M"), "h": HOURS, "n": len(out), "items": out}
    json.dump(body, open(f"news/{day}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    days = sorted(f[:-5] for f in os.listdir("news") if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", f))
    for d in days[:-KEEP_DAYS]:
        os.remove(f"news/{d}.json")
    days = days[-KEEP_DAYS:]
    json.dump({"days": days[::-1]}, open("news/index.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(f"完成：{day} 共 {len(out)} 則（最近 {HOURS} 小時），重點追蹤 {sum(x['f'] for x in out)} 則，川普・馬斯克・黃仁勳 {sum(bool(x['p']) for x in out)} 則，有訊號詞 {sum(bool(x['s']) for x in out)} 則，失敗關鍵字 {fail} 個")

if __name__ == "__main__":
    main()
