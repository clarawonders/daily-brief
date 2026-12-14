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

def encrypt_secret(payload, password, iters=200000):
    """和型態篩選同一套：AES-256-GCM，金鑰由密碼經 PBKDF2-SHA256 產生，瀏覽器用 WebCrypto 解開"""
    import base64
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    salt, iv = os.urandom(16), os.urandom(12)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=iters).derive(password.encode("utf-8"))
    ct = AESGCM(key).encrypt(iv, json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), None)
    b = lambda x: base64.b64encode(x).decode()
    return {"v": 1, "n": iters, "s": b(salt), "i": b(iv), "c": b(ct)}

# RSS 來源（台灣財經、台灣科技、海外科技、韓國科技）在 data/news-feeds.json，可自行增減
# Yahoo股市 RSS 依其規定：個人非商業使用，保留每則出處

def rss(url, kst=False):
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime
    for k in range(3):
        try:
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=(10, 30))
            root = ET.fromstring(r.content)
            out = []
            for it in root.iter("item"):
                g = lambda tag: (it.findtext(tag) or "").strip()
                d = g("pubDate") or g("{http://purl.org/dc/elements/1.1/}date")
                try:
                    t = parsedate_to_datetime(d).timestamp()
                except Exception:
                    try:
                        t = dt.datetime.fromisoformat(d.replace("Z", "+00:00")).timestamp()
                    except Exception:
                        continue
                if kst and t > time.time() + 600:      # 韓國網站把韓國時間標成國際時間：往回調 9 小時
                    t -= 9 * 3600
                out.append({"title": g("title"), "url": g("link"), "ts": t, "src": g("source")})
            return out
        except Exception as e:
            print(f"   RSS 第 {k+1} 次失敗：{e}", flush=True)
            time.sleep(5 * (k + 1))
    return None

def translate(titles):
    """英文、韓文標題用 Gemini 翻成繁體中文（一次送一批）。沒有金鑰或失敗就回傳空的，保留原文"""
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key or not titles:
        return {}
    out = {}
    for i in range(0, len(titles), 80):
        batch = titles[i:i + 80]
        prompt = ("把下面每一行財經科技新聞標題翻成繁體中文（台灣用語：輝達、台積電、三星、海力士、美光、川普、馬斯克），"
                  "公司名、產品型號（HBM4、GB300、CoWoS…）保留。只輸出 JSON 陣列，順序和行數與原文相同。\n\n" +
                  "\n".join(f"{n+1}. {t}" for n, t in enumerate(batch)))
        for model in [os.environ.get("GEMINI_MODEL", "") or "gemini-flash-latest", "gemini-flash-lite-latest"]:
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                  params={"key": key}, timeout=(15, 120),
                                  json={"contents": [{"parts": [{"text": prompt}]}],
                                        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1}})
                if r.status_code != 200:
                    print(f"   翻譯 {model} HTTP {r.status_code}", flush=True); continue
                arr = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
                if isinstance(arr, list) and len(arr) == len(batch):
                    out.update({o: str(t).strip() for o, t in zip(batch, arr) if str(t).strip()})
                    break
                print(f"   翻譯行數不符（{len(arr) if isinstance(arr, list) else '?'}／{len(batch)}）", flush=True)
            except Exception as e:
                print(f"   翻譯失敗：{e}", flush=True)
        print(f"   翻譯 {min(i + 80, len(titles))}/{len(titles)}", flush=True)
    return out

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
    # 重點追蹤的個股放在 GitHub Secrets（NEWS_FOCUS，逗號分隔），不寫進公開的倉庫和紀錄
    focus = [w.strip() for w in os.environ.get("NEWS_FOCUS", "").split(",") if w.strip()]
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
        shown = "（隱藏）" if g == "重點追蹤" else kw   # Actions 紀錄是公開的，重點追蹤的詞不印出來
        print(f"[{n}/{len(jobs)}] {n*100//len(jobs)}%  {g}｜{shown}：{len(data or [])} 則（累計 {len(items)} 則）ETA {eta:.0f}s", flush=True)
        time.sleep(1)
    # RSS：中文標題比對關鍵字分組；英文、韓文網站只收標題有 kw_en／kw_kr 的（太雜）
    FD = json.load(open("data/news-feeds.json", encoding="utf-8"))
    kwmap = [(g, kw) for g, kws in groups for kw in kws]
    ken = FD.get("kw_en", []); kkr = FD.get("kw_kr", [])
    for n, f in enumerate(FD["feeds"], 1):
        data = rss(f["url"], f.get("kst", False))
        cnt = 0
        for it in data or []:
            if it["ts"] < cut or not it["title"]:
                continue
            title = clean(it["title"])
            low = title.replace(" ", "").lower()
            hit = [(g, kw) for g, kw in kwmap if kw.replace(" ", "").lower() in low]
            fk = [w for w in ken if w.replace(" ", "").lower() in low] + [w for w in kkr if w.replace(" ", "") in title.replace(" ", "")]
            if f.get("filter") == "kw" and not hit and not fk:
                continue
            key = it["url"] or title
            x = items.setdefault(key, {"t": title, "u": it["url"], "ts": int(it["ts"]), "g": [], "k": [], "src": f["name"]})
            for g, kw in hit + [(f.get("group", "台灣財經"), w) for w in fk[:2]] or [(f.get("group", "台灣財經"), f["name"])]:
                if g not in x["g"]: x["g"].append(g)
                if kw not in x["k"]: x["k"].append(kw)
            if not x["g"]:
                x["g"].append(f.get("group", "台灣財經"))
            cnt += 1
        print(f"[RSS {n}/{len(FD['feeds'])}] {f['name']}：{cnt} 則（累計 {len(items)} 則）", flush=True)
        if data is None:
            fail += 1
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
    # 英文、韓文標題翻成中文（提到重點追蹤個股的標題不送出去翻譯）
    foreign = [x for x in out if re.search(r"[가-힣]", x["t"]) or not re.search(r"[\u4e00-\u9fff]", x["t"])]
    send = [x["t"] for x in foreign if not any(w.lower() in x["t"].lower() for w in focus)]
    print(f"翻譯：外文標題 {len(foreign)} 則", flush=True)
    tr = translate(send)
    for x in foreign:
        if x["t"] in tr:
            x["o"] = x["t"]; x["t"] = tr[x["o"]]
    for x in out:
        x["s"] = [w for w in tags if w in x["t"]]                     # 標題裡出現的訊號詞
        x["f"] = bool(focus) and any(w.lower() in x["t"].lower() for w in focus)   # 標題真的提到重點個股才算
        x["p"] = [name for name, ws in voices.items() if any(w.lower() in x["t"].lower() for w in ws)]   # 標題提到的特別人物
        x["sc"] = (5 if x["f"] else 0) + (4 if x["p"] else 0) + 2 * len(x["s"]) + len(x["k"])  # 排序分數
    day = dt.datetime.now(TPE).strftime("%Y-%m-%d")
    if len(jobs) and fail > len(jobs) * 0.6:
        sys.exit(f"[錯誤] {fail}/{len(jobs)} 個關鍵字都抓不到，今天先不覆蓋")
    os.makedirs("news", exist_ok=True)
    # 重點追蹤：從公開資料拿掉，加密後另外放（密碼＝PAGE_PASSWORD，和型態篩選同一組）
    fx = [x for x in out if x["f"]]
    pub = []
    for x in out:
        if x["f"]:
            continue
        x["k"] = [k for k in x["k"] if k not in focus]
        x["g"] = [g for g in x["g"] if g != "重點追蹤"]
        if not x["k"] and not x["g"]:
            continue                      # 只被重點詞搜到、標題又沒提到的，不公開
        pub.append(x)
    body = {"d": day, "at": dt.datetime.now(TPE).strftime("%H:%M"), "h": HOURS, "n": len(pub), "items": pub}
    pwd = os.environ.get("PAGE_PASSWORD", "")
    if fx and pwd:
        body["fx"] = encrypt_secret(fx, pwd)
        body["fn"] = len(fx)
    json.dump(body, open(f"news/{day}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    days = sorted(f[:-5] for f in os.listdir("news") if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", f))
    for d in days[:-KEEP_DAYS]:
        os.remove(f"news/{d}.json")
    days = days[-KEEP_DAYS:]
    json.dump({"days": days[::-1]}, open("news/index.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(f"完成：{day} 公開 {len(pub)} 則（最近 {HOURS} 小時），重點追蹤 {len(fx)} 則（{'已加密' if pwd else '沒設密碼，不發佈'}），川普・馬斯克・黃仁勳 {sum(bool(x['p']) for x in out)} 則，有訊號詞 {sum(bool(x['s']) for x in out)} 則，失敗關鍵字 {fail} 個")

if __name__ == "__main__":
    main()
