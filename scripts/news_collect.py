# 盤前新聞清單：每天早上用關鍵字到富途公開新聞搜尋抓標題，只留最近 30 小時，去重、標訊號詞，存成 news/YYYY-MM-DD.json
# 來源：富途公開的新聞搜尋接口（不需登入、不需 API 金鑰）https://ai-news-search.futunn.com/news_search
# 關鍵字在 data/news-keywords.json，可自行增減。
import json, os, re, sys, time, datetime as dt
import requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import news_mops                    # 公司公告（證交所、櫃買中心重大訊息）
import news_watch                   # 追蹤的字：文字雲、X 風向雲裡新冒出來的題材，連續搜尋找新出現的公司
import news_filter                  # 篩選規則：scripts/news_filter.py＋data/news-filter.json
import story                        # 追蹤主線：還沒結束的大事一定搜尋（data/storylines.json）
import epi_watch                    # 疫情消息分級（疾管署、WHO）→ news/epi.json，戰情室用

API = "https://ai-news-search.futunn.com/news_search"
HDR = {"User-Agent": "futunn-news-search/0.0.2 (Skill)"}
# 用和測試時一樣的瀏覽器標頭（太簡短的會被部分網站當成機器人擋下）
UA_RSS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 daily-brief-rss",
          "Accept": "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.8"}
KEEP_DAYS = 30      # news/ 資料夾只保留最近 30 天，省 repo 空間
TPE = dt.timezone(dt.timedelta(hours=8))
HOURS = {0: 78, 6: 50}.get(dt.datetime.now(TPE).weekday(), 30)   # 只留最近幾小時的新聞；星期一往回看到星期五早上，才不會漏掉週五美股與週末的消息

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

def _items_regex(text):
    """XML 解析失敗時的備援：用規則直接挑出每則的標題、連結、時間（容忍 &nbsp; 之類 HTML 符號、格式小錯）"""
    import html
    out = []
    for blk in re.findall(r"<(?:item|entry)\b.*?</(?:item|entry)>", text, re.S):
        def tag(name):
            m = re.search(rf"<{name}\b[^>]*>(.*?)</{name}>", blk, re.S)
            if not m:
                return ""
            v = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", m.group(1), flags=re.S)
            return html.unescape(re.sub(r"<[^>]+>", "", v)).strip()
        link = tag("link") or (re.search(r'<link[^>]+href="([^"]+)"', blk) or [None, ""])[1]
        out.append((tag("title"), link, tag("pubDate") or tag("dc:date") or tag("published") or tag("updated"), tag("source")))
    return out

def rss(url, kst=False):
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime
    def when(d):
        try:
            return parsedate_to_datetime(d).timestamp()
        except Exception:
            try:
                return dt.datetime.fromisoformat(d.replace("Z", "+00:00")).timestamp()
            except Exception:
                return None
    for k in range(3):
        try:
            r = requests.get(url, headers=UA_RSS, timeout=(10, 30))
            text = r.content.decode(r.encoding or "utf-8", errors="replace") if r.encoding else r.content.decode("utf-8", errors="replace")
            if r.status_code != 200 or not re.search(r"<(rss|feed|rdf:RDF)\b", text[:3000]):
                raise ValueError(f"回應不是 RSS（HTTP {r.status_code}，可能被網站擋下）")
            raw = []
            try:
                root = ET.fromstring(r.content)
                for it in root.iter():
                    if it.tag.split("}")[-1] not in ("item", "entry"):
                        continue
                    kids = {c.tag.split("}")[-1]: c for c in it}
                    txt = lambda n: (kids[n].text or "").strip() if n in kids and kids[n] is not None else ""
                    link = txt("link") or (kids["link"].get("href", "") if "link" in kids else "")
                    raw.append((txt("title"), link, txt("pubDate") or txt("date") or txt("published") or txt("updated"), txt("source"), clean(txt("description") or txt("summary"))[:600]))
            except ET.ParseError:
                raw = _items_regex(text)       # 格式有小錯（例如 &nbsp;）：改用備援方式讀
            out = []
            for title, link, d, src, *de in raw:
                t = when(d) if d else None
                if t is None:
                    continue
                if kst and t > time.time() + 600:      # 韓國網站把韓國時間標成國際時間：往回調 9 小時
                    t -= 9 * 3600
                out.append({"title": title, "url": link, "ts": t, "src": src, "de": de[0] if de else ""})
            return out
        except Exception as e:
            print(f"   RSS 第 {k+1} 次失敗：{str(e)[:120]}", flush=True)
            time.sleep(5 * (k + 1))
    return None

def translate(titles):
    """英文、韓文標題用 Gemini 翻成繁體中文（一次送一批）。沒有金鑰或失敗就回傳空的，保留原文"""
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key or not titles:
        return {}
    out = {}
    t0 = time.time()
    B = 25                                           # 一批 25 則：回得快，也不容易逾時
    for i in range(0, len(titles), B):
        if time.time() - t0 > 360:                   # 翻譯最多花 6 分鐘，剩下的保留原文
            print("   翻譯超過 6 分鐘，剩下的先保留原文", flush=True); break
        batch = titles[i:i + B]
        prompt = ("把下面每一行財經科技新聞標題翻成繁體中文（台灣用語：輝達、台積電、三星、海力士、美光、川普、馬斯克），"
                  "公司名、產品型號（HBM4、GB300、CoWoS…）保留。只輸出 JSON 陣列，順序和行數與原文相同。\n\n" +
                  "\n".join(f"{n+1}. {t}" for n, t in enumerate(batch)))
        done = False
        for model in ["gemini-flash-lite-latest", "gemini-flash-latest"]:   # 翻標題用輕量版就夠，快很多
            for k in range(2):                       # 503／429＝Gemini 一時太忙：等一下再試
                try:
                    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                      params={"key": key}, timeout=(15, 60),
                                      json={"contents": [{"parts": [{"text": prompt}]}],
                                            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1}})
                    if r.status_code in (429, 500, 503):
                        print(f"   翻譯 {model} HTTP {r.status_code}（忙碌，{20 * (k + 1)} 秒後重試）", flush=True)
                        time.sleep(20 * (k + 1)); continue
                    if r.status_code != 200:
                        print(f"   翻譯 {model} HTTP {r.status_code}", flush=True); break
                    arr = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
                    if isinstance(arr, list) and len(arr) == len(batch):
                        out.update({o: str(t).strip() for o, t in zip(batch, arr) if str(t).strip()})
                        done = True; break
                    print(f"   翻譯行數不符（{len(arr) if isinstance(arr, list) else '?'}／{len(batch)}），重試", flush=True)
                except Exception as e:
                    print(f"   翻譯 {model} 失敗：{'逾時（超過 60 秒沒回應）' if 'timed out' in str(e) else str(e)[:100]}", flush=True)
                    time.sleep(5)
            if done:
                print(f"   翻譯成功（{model}）", flush=True)
                break
        print(f"   翻譯進度 {min(i + B, len(titles))}/{len(titles)}，目前成功 {len(out)} 則", flush=True)
    return out

def ai_top(items):
    """讓 Gemini 從規則分數最高的 40 則裡，挑出對台股盤勢展望影響最大的 5 件，附一句影響說明。失敗就回傳 None，改用規則排名"""
    key = os.environ.get("GEMINI_API_KEY", "")
    C = sorted(items, key=lambda x: (-news_filter.impact(x)[0], -x.get("sc", 0)))[:40]
    if not key or len(C) < 5:
        return None
    prompt = ("你是台股盤前新聞編輯。從下面的標題挑出對「台股接下來盤勢展望」影響最大的 5 件事，依影響大小排序。\n"
              "優先：會改變整個市場或大族群看法的事，例如央行利率決議、出口管制與黑名單、龍頭公司（台積電、輝達、美光、博通、雲端大廠）的財報指引與資本支出、需求或報價轉向、重大地緣事件。\n"
              "不要挑：單純的漲跌收盤行情、除權息、喊盤與預測、名嘴或券商看法、市占排名、小公司訂單、舊事重提、人物八卦。\n"
              "同一件事只挑一則，選事實最清楚的標題。真正重要的不到 5 件就少挑，不要湊數。\n"
              "why：25 字內，只寫這件事牽動哪個族群或哪個面向，根據標題寫，不可加入標題沒有的數字或事實，不可預測漲跌，不可給買賣建議。\n"
              '只輸出 JSON 陣列：[{"n": 編號, "why": "…"}]\n\n' +
              "\n".join(f"{i+1}. {x['t']}" + (f"（{x['c']} 則報導）" if x.get("c") else "") for i, x in enumerate(C)))
    for model in ["gemini-flash-latest", "gemini-flash-lite-latest"]:
        for k in range(2):
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                  params={"key": key}, timeout=(15, 90),
                                  json={"contents": [{"parts": [{"text": prompt}]}],
                                        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1}})
                if r.status_code != 200:
                    print(f"   挑重點 {model} HTTP {r.status_code}", flush=True)
                    if r.status_code in (429, 500, 503):
                        time.sleep(20 * (k + 1)); continue
                    break
                arr = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
                out, used = [], set()
                for a in arr:
                    n = int(a["n"]) - 1
                    if 0 <= n < len(C) and n not in used:
                        used.add(n)
                        w = str(a.get("why", "")).strip()[:40]
                        out.append((C[n], "" if re.search(r"買進|賣出|加碼|減碼|布局|佈局|看好|看壞|進場|避開|建議|上漲|下跌", w) else w))
                if len(out) >= 3:
                    print(f"挑重點：{model} 挑出 {len(out[:5])} 件", flush=True)
                    return out
                print("   挑重點：回覆不足 3 件，重試", flush=True)
            except Exception as e:
                print(f"   挑重點 {model} 失敗：{type(e).__name__}", flush=True)
                time.sleep(5)
    return None

def ts(t):
    try:
        t = float(t)
        return t / 1000 if t > 1e12 else t
    except Exception:
        return None

def clean(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()

def digest_kw(focus):
    """從最近一次盤後整理（digest/日期.json）挑出主流族群和重點股票，當成今天額外搜尋的關鍵字"""
    try:
        days = sorted(f[:-5] for f in os.listdir("digest") if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", f))
        D = json.load(open(f"digest/{days[-1]}.json", encoding="utf-8"))
    except Exception as e:
        print(f"盤後整理讀取失敗（略過昨日主流）：{e}", flush=True)
        return None
    hide = lambda *v: any(w.lower() in str(x).lower() for w in focus for x in v if x)   # 重點追蹤的股票不放進公開搜尋
    G, S = [], []
    nm = D.get("nm") or {}
    for g in nm.get("big", []):                       # 只追新主流／主流族群和領頭股
        if g.get("n", 0) < 2:
            continue                                  # 只有 1 檔撐著的族群太薄，不追
        G.append({"n": g["k"], "y": ("新主流" if g.get("now") else "主流") + f"（{g.get('t', '')}）"})
        for w in (g.get("who") or [])[:3]:
            S.append({"n": w, "y": f"{g['k']}領頭股"})
    for e in D.get("ev", []):                         # 爆量新進成交值前 100、法人大買超
        if e.get("c") and (e["k"] == "爆量" or (e["k"] == "法人" and (e.get("v") or 0) > 0)):
            S.append({"n": e["n"], "c": e["c"], "y": f"{e['k']}：{e['t']}"})
    ch = D.get("chip") or {}
    for key, lab in (("fb", "外資買超"), ("tb", "投信買超")):
        for c, n, v in (ch.get(key) or [])[:3]:
            S.append({"n": n, "c": c, "y": f"{lab} {abs(v):.1f} 億"})
    out, names = [], set()
    for x in S:
        if x["n"] in names or hide(x["n"], x.get("c")):
            continue
        names.add(x["n"]); out.append(x)
    G = [g for g in G if not hide(g["n"])]
    out = out[:15]
    print(f"昨日主流（盤後整理 {D.get('d')}）：族群 {len(G)} 個、個股 {len(out)} 檔", flush=True)
    return {"d": D.get("d"), "g": G, "s": out}

def main():
    try:
        epi_watch.run()
    except Exception as e:
        print(f"疫情消息失敗（不影響新聞）：{type(e).__name__} {e}", flush=True)
    K = json.load(open("data/news-keywords.json", encoding="utf-8"))
    # 重點追蹤的個股放在 GitHub Secrets（NEWS_FOCUS，逗號分隔），不寫進公開的倉庫和紀錄
    focus = [w.strip() for w in os.environ.get("NEWS_FOCUS", "").split(",") if w.strip()]
    voices = K.get("voices", {})        # 特別注意的人物：{"川普": ["川普","特朗普","Trump"], ...}
    mf = digest_kw(focus)
    mkw = [x["n"] for x in (mf["g"] + mf["s"])] if mf else []
    groups = [("重點追蹤", focus), ("昨日主流", mkw), ("川普・馬斯克・黃仁勳", [w for ws in voices.values() for w in ws])] + list(K["search"].items())
    wst, watch = news_watch.words(dt.datetime.now(TPE).strftime("%Y-%m-%d"))
    print("追蹤的字：", [w for w, _ in watch], flush=True)
    groups.append(("追蹤的字", [q for _, qs in watch for q in qs]))
    try:
        SL = story.active(dt.datetime.now(TPE).strftime("%Y-%m-%d"))
    except Exception as e:
        SL = []; print(f"追蹤主線讀取失敗（不影響新聞）：{type(e).__name__} {e}", flush=True)
    print("追蹤主線：", [s["n"] for s in SL], flush=True)
    groups.append(("追蹤主線", [q for s in SL for q in s["q"]]))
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
            sl = story.hit(title, SL)
            if sl:
                hit.append(("追蹤主線", sl["n"]))
            if f.get("filter") == "kw" and not hit and not fk:
                continue
            key = it["url"] or title
            x = items.setdefault(key, {"t": title, "u": it["url"], "ts": int(it["ts"]), "g": [], "k": [], "src": f["name"]})
            if it.get("de"):
                x["de"] = it["de"]                      # 摘要只拿來找公司名，存檔前拿掉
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

    # 昨日強勢族群的領漲股：Yahoo股市個股 RSS（個人非商業使用，保留出處）。補台股個股新聞；失敗不影響其他
    try:
        from reverse_check import leaders
        LD = leaders(focus); bad = 0
        for n, (c, nm) in enumerate(LD, 1):
            data = None
            for sfx in ("TW", "TWO"):                   # 上市 .TW、上櫃 .TWO
                d = rss(f"https://tw.stock.yahoo.com/rss?s={c}.{sfx}")
                data = d if d is not None else data
                if d:
                    break
            cnt = 0
            for it in data or []:
                title = clean(it["title"])
                if it["ts"] < cut or nm not in title:
                    continue
                x = items.setdefault(it["url"] or title, {"t": title, "u": it["url"], "ts": int(it["ts"]), "g": [], "k": [], "src": "Yahoo股市・個股"})
                if "昨日強勢股" not in x["g"]: x["g"].append("昨日強勢股")
                if nm not in x["k"]: x["k"].append(nm)
                cnt += 1
            print(f"[昨日強勢股 {n}/{len(LD)}] {n*100//len(LD)}%  {nm}：{'連不上' if data is None else str(cnt) + ' 則'}（累計 {len(items)} 則）", flush=True)
            bad += data is None
            if bad >= 2 and bad == n:
                print("Yahoo股市個股 RSS 連不上，先停", flush=True); break
            time.sleep(1)
    except Exception as e:
        print(f"昨日強勢股新聞失敗（不影響其他）：{type(e).__name__} {e}", flush=True)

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
        x["sc"] = (5 if x["f"] else 0) + (4 if x["p"] else 0) + (3 if "昨日主流" in x["g"] else 0) + 2 * len(x["s"]) + len(x["k"])  # 排序分數
    day = dt.datetime.now(TPE).strftime("%Y-%m-%d")
    ww = []
    if watch:
        try:
            ww = news_watch.match(day, wst, watch, out, focus)
            for w in ww:
                print(f"   {w['w']}（{w['f']} 起）：{w['k']} 則，新出現 {[r[1] + ('（舊題材）' if r[5] else '') for r in w['n']]}", flush=True)
        except Exception as e:
            print(f"追蹤的字比對失敗（不影響新聞）：{type(e).__name__} {e}", flush=True)
    for x in out:
        x.pop("de", None)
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
    # 公司公告：重點追蹤的公司一樣加密，不放進公開資料
    mo, mf_ = [], []
    try:
        isf = lambda x: any(w == x["c0"] or w.lower() in (x["t"] + x.get("dx", "")).lower() for w in focus)
        for x in news_mops.run(focus) or []:
            if isf(x) or any(w.lower() in m["t"].lower() for m in x.get("m", []) for w in focus):
                mf_.append({**x, "f": True, "g": ["公司公告"], "k": [], "s": [], "p": [], "sc": 99})
            else:
                mo.append(x)
    except Exception as e:
        print(f"公司公告失敗（不影響新聞）：{e}", flush=True)
    raw = len(pub)
    pub, _ = news_filter.run(pub, pick=False, story=SL)                  # 擋雜訊、無關陸股港股、純政治、喊盤；同一件事合併成一則
    fx, _ = news_filter.run(fx, log=False)         # 重點追蹤分開處理（不會混進公開清單）
    order = ai_top(pub)
    news_filter.top5(pub, order)
    print("今天最重要（" + ("AI 挑選" if order else "規則挑選") + "）：", flush=True)
    for x in sorted((x for x in pub if x.get("top")), key=lambda x: x["top"]):
        print(f"   {x['top']}. [{x.get('im') or '其他'}] {x['t'][:60]}", flush=True)
    fx = mf_ + fx                                  # 重點追蹤公司的公告排最前面
    body = {"d": day, "v": 2, "raw": raw, "at": dt.datetime.now(TPE).strftime("%H:%M"), "h": HOURS, "n": len(pub), "items": pub, "mo": mo, "pick": "ai" if order else "rule"}
    if ww:
        body["ww"] = ww                     # 追蹤的字今天新出現的公司
    if mf:
        body["mf"] = mf                     # 昨日主流族群與個股（盤前速覽用）
    pwd = os.environ.get("PAGE_PASSWORD", "")
    if fx and pwd:
        body["fx"] = encrypt_secret(fx, pwd)
        body["fn"] = len(fx)
    json.dump(body, open(f"news/{day}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    if wst:
        news_watch.save(wst)
    days = sorted(f[:-5] for f in os.listdir("news") if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", f))
    for d in days[:-1]:                             # 以前存的舊檔也套用新規則一次（已處理過的有 v=2，會跳過）
        o = json.load(open(f"news/{d}.json", encoding="utf-8"))
        if o.get("v") == 2 and not any(x.get("im") for x in o["items"]):
            news_filter.top5(o["items"])           # 已篩過、還沒挑重點的：只補「最重要的 5 件事」
            json.dump(o, open(f"news/{d}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        elif o.get("v") != 2:
            o["raw"] = len(o["items"])
            o["items"], _ = news_filter.run(o["items"], log=False)
            o["v"], o["n"] = 2, len(o["items"])
            json.dump(o, open(f"news/{d}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            print(f"舊檔 {d}：{o['raw']} → {o['n']} 則", flush=True)
    for d in days[:-KEEP_DAYS]:
        os.remove(f"news/{d}.json")
    days = days[-KEEP_DAYS:]
    json.dump({"days": days[::-1]}, open("news/index.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(f"完成：{day} 公開 {len(pub)} 則（最近 {HOURS} 小時），重點追蹤 {len(fx)} 則（{'已加密' if pwd else '沒設密碼，不發佈'}），川普・馬斯克・黃仁勳 {sum(bool(x['p']) for x in out)} 則，有訊號詞 {sum(bool(x['s']) for x in out)} 則，失敗關鍵字 {fail} 個")

if __name__ == "__main__":
    main()
