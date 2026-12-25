# 疫情消息分級（2026-12-24）：每天早上跟盤前新聞一起跑，只讀官方來源，結果存 news/epi.json，戰情室讀來顯示。
#   來源：疾管署新聞稿 RSS、WHO 疫情通報（Disease Outbreak News）。不用媒體標題，避免把炒作當成升級。
#   等級：1 有消息｜2 升溫（旅遊建議第二級、有限人傳人、別國首例、新列法定傳染病，任一）
#         3 擴散（呼吸道疾病，且第三級警告、持續人傳人／社區傳播、台灣首例、指揮中心、WHO 緊急事件、封城，至少兩項）
#   早期消息：官方還沒證實前，媒體標題出現「不明原因肺炎」「疑似 SARS」這類寫法就先列在等級 1，註明「媒體先報，疾管署還沒發布」。
#         2019 年的順序：12/30 傍晚武漢醫師微信群、內部通知外流到微博 → 12/31 凌晨 2～3 點 PTT → 9:10 自由時報 → 10:16 第一財經 → 13:38 武漢官方。
#         微信、微博、PTT 程式抓不到，所以接最靠近源頭的公開來源：富途快訊、中新網、香港電台，再加台灣媒體。盤中由 tg_watch.py 每 5 分鐘再掃一次。
#   等級只代表「疫情消息升到哪裡」，不是買賣訊號。單獨執行：python scripts/epi_watch.py
import json, os, re, sys, time, html, datetime as dt
TPE = dt.timezone(dt.timedelta(hours=8))
CDC = "https://www.cdc.gov.tw/RSS/RssXml/Hh094B49-DRwe2RR4eFfrQ?type=1"
WHO = ("https://www.who.int/api/news/diseaseoutbreaknews?sf_culture=en&$orderby=PublicationDateAndTime%20desc"
       "&$top=15&$select=Title,PublicationDateAndTime,ItemDefaultUrl")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}
OUT = "news/epi.json"
EPB = ["1325", "9919", "1732", "3373", "6504", "4121", "4133", "1781", "4142", "6547", "9103"]   # 防疫股，和 live.html 的 EPB 同一份
KEEP = 14                       # 同一種病，看最近 14 天的官方消息合起來算

# (名稱, 比對, 種類)：new＝呼吸道，有官方消息就列；old＝已常見的呼吸道病，有升級跡象才列；oth＝其他，最高只到 2
DIS = [("MERS", r"MERS|中東呼吸症候群|Middle East respiratory", "new"),
       ("SARS", r"(?<!排除)SARS(?!-CoV-2)|嚴重急性呼吸道症候群", "new"),
       ("不明肺炎", r"不明(原因)?(病毒性?)?(肺炎|呼吸道)|嚴重特殊傳染性肺炎|(武漢|新型冠狀病毒).{0,12}肺炎|(肺炎|冠狀病毒).{0,8}武漢|Pneumonia of unknown|unknown (cause|aetiology|etiology)|Novel coronavirus|Undiagnosed", "new"),
       ("新型流感", r"新型A型流感|禽流感|H5N\d|H7N\d|H9N\d|H10N\d|Avian influenza|Influenza A ?\(H", "old"),
       ("新冠", r"新冠|COVID", "old"),
       ("間質肺炎病毒", r"間質肺炎|metapneumovirus", "old"),
       ("立百病毒", r"立百|Nipah", "oth"),
       ("伊波拉", r"伊波拉|Ebola", "oth"),
       ("馬堡病毒", r"馬堡|Marburg", "oth"),
       ("猴痘", r"猴痘|M痘|Mpox|Monkeypox", "oth"),
       ("漢他病毒", r"漢他|Hantavirus", "oth"),
       ("鼠疫", r"鼠疫|Plague", "oth")]
SKIP = r"公費|接種|疫苗|防疫隊"      # 打疫苗、宣導類的稿子不算
NEG = r"無|未|沒有|不構成|排除|是否|避免|防範|若|如有|如出現|不致"
SIG = {"T1": r"第一級.{0,4}注意", "T2": r"第二級.{0,4}警示", "T3": r"第三級.{0,4}警告",
       "H1": r"有限.{0,3}人(傳人|際傳播)",
       "H2": r"持續.{0,3}人(傳人|際傳播)|社區(傳播|感染)",
       "N": r"(今日起|即日起|正式).{0,30}第五類法定傳染病",
       "C": r"(成立|啟動|設立).{0,20}指揮中心|指揮中心.{0,4}[一二三]級開設",
       "P": r"國際(關注|關切).{0,6}公共衛生緊急事件|PHEIC|public health emergency of international concern",
       "F": r"封城|停班停課|禁止.{0,8}入境"}
WHY = {"T1": "旅遊建議第一級", "T2": "旅遊建議第二級", "T3": "旅遊建議第三級", "H1": "有限人傳人", "H2": "持續人傳人或社區傳播",
       "N": "新列法定傳染病", "C": "成立指揮中心", "P": "WHO 緊急事件", "F": "封城或入境管制", "TW": "台灣首例", "AB": "別國首例"}

def signals(text):
    """逐句找升級跡象；同一句裡前面有「無、尚未、是否」這類字就不算"""
    s = set()
    for c in re.split(r"[。；;，,!！?？\n]", text):
        for k, p in SIG.items():
            m = re.search(p, c, re.I)
            if m and (k in ("T1", "T2", "T3") or not re.search(NEG, c[:m.start()])):
                s.add(k)
        m = re.search(r"首例|第1例|首起", c)
        if m and re.search(r"境外移入|確診|確定病例|本土", c) and not re.search(NEG, c[:m.start()]):
            s.add("TW" if re.search(r"國內|我國|台灣|臺灣|自.{1,12}返台", c) and not re.search(r"該國", c) else "AB")
    if "T3" in s: s -= {"T1", "T2"}
    elif "T2" in s: s -= {"T1"}
    return s

def level(kind, s):
    big = s & {"T3", "H2", "TW", "C", "P", "F"}
    if kind == "oth":
        return 2 if s & {"T3", "TW", "P"} else 1
    if kind == "old" and not s & {"T2", "T3", "P", "TW"}:      # 流感、新冠這種常見病，例行公告不算升級
        return 0
    if len(big) >= 2:
        return 3
    if big or s & {"T2", "H1", "N", "AB"}:
        return 2
    return 0 if kind == "old" else 1

# 研判：偏虛驚／還看不出來／可能升級。只看官方公告寫出來的事實，理由一併列出，不給機率
#   「尚未發現明顯人傳人」不算好消息：2019/12/31 和 2020/1/5 官方都這樣寫，後來並不成立
CALM = [("接觸者都正常", r"接觸者.{0,24}(無.{0,6}異常|均無|陰性|未檢出|未驗出|未發現)|(未發現|未見|無)續發"),
        ("沒有新增病例", r"(無|未見|未發現|未有)新增(病例|個案)"),
        ("WHO 評估風險低", r"風險.{0,8}(為|屬|仍)?.{0,2}「?低(?!估)"),
        ("官方查證後沒有病例", r"(並無|無)報告任何.{0,8}病例")]
WORSE = [("感染源還不明", r"(感染(來)?源|來源).{0,14}(尚未釐清|未明|不明|仍待|尚未確認|未釐清)"),
         ("醫護人員感染", r"(醫護|醫療)人員.{0,6}(感染|確診)"),
         ("WHO 評估風險高", r"風險.{0,8}(為|屬|升)?.{0,2}「?(高|很高)")]
KNOWN = {"MERS", "SARS", "立百病毒", "伊波拉", "馬堡病毒", "猴痘", "漢他病毒", "鼠疫", "新冠", "間質肺炎病毒"}

def view(name, lv, s, items):
    """回傳 {v, dn 往虛驚的理由, up 往升級的理由}；v：calm 偏虛驚、open 還看不出來、up 可能升級、now 已經升級"""
    text = [c for it in items for c in re.split(r"[。；;！!？?\n]", it["t"] + "。" + it.get("x", ""))]
    hit = lambda L, neg: [k for k, p in L if any((m := re.search(p, c)) and not (neg and re.search(NEG, c[:m.start() + 1])) for c in text)]
    dn, up = hit(CALM, False), hit(WORSE[1:], True) + hit(WORSE[:1], False)
    up = [WHY[k] for k in ("H2", "TW", "C", "P", "F", "T3", "H1", "T2", "AB", "N") if k in s] + up
    if name in KNOWN: dn.insert(0, "已知病毒")
    else: up.insert(0, "病因還不明")
    v = "now" if lv >= 3 else "up" if lv == 2 and name not in ("立百病毒", "伊波拉", "馬堡病毒", "猴痘", "漢他病毒", "鼠疫") else "calm" if len(dn) >= 2 and lv < 2 else "open"
    if not any(it.get("x") for it in items) and v != "calm": up.append("官方細節還沒出來")
    return {"v": v, "dn": dn, "up": up}

def judge(items, now):
    """items＝[{t 標題, x 內文, u, ts, src}]；回傳各種病的等級，最高的排前面"""
    R = {}
    for it in items:
        if now - it["ts"] > KEEP * 86400 or it["ts"] > now + 3600 or re.search(SKIP, it["t"]):
            continue
        for name, pat, kind in DIS:
            if re.search(pat, it["t"], re.I):
                R.setdefault(name, {"k": kind, "s": set(), "i": []})
                R[name]["s"] |= signals(it["t"] + "。" + it.get("x", ""))
                R[name]["i"].append(it)
                break
    out = []
    for name, r in R.items():
        s = set(r["s"])
        if "T3" in s: s -= {"T1", "T2"}
        elif "T2" in s: s -= {"T1"}
        lv = level(r["k"], s)
        if lv:
            r["i"].sort(key=lambda z: -z["ts"])
            out.append({"n": name, "lv": lv, "j": view(name, lv, s, r["i"]), "resp": r["k"] != "oth", "why": [WHY[k] for k in WHY if k in s],
                        "ts": r["i"][0]["ts"], "f": r["i"][-1]["ts"], "i": [{"t": z["t"], "u": z["u"], "ts": z["ts"], "src": z["src"]} for z in r["i"][:3]]})
    return sorted(out, key=lambda z: (-z["lv"], not z["resp"], -z["ts"]))

FEEDS = [("自由時報", "https://news.ltn.com.tw/rss/world.xml"), ("自由時報", "https://news.ltn.com.tw/rss/life.xml"),
         ("中央社", "https://feeds.feedburner.com/rsscna/mainland"), ("中央社", "https://feeds.feedburner.com/rsscna/lifehealth"),
         ("中新網", "https://www.chinanews.com.cn/rss/society.xml"), ("香港電台", "https://rthk9.rthk.hk/rthk/news/rss/c_expressnews_greaterchina.xml")]
# 富途快訊（和 news_collect.py 同一個接口）：2026/10/6 22:31 就有俄羅斯不明肺炎，台股防疫股 10/7 才漲
FUTU = "https://ai-news-search.futunn.com/news_search?size=20&news_type=1&lang=zh-HK&sort_type=2&keyword="
FUTU_KW = ["不明肺炎", "人傳人"]
S2T = str.maketrans("确诊现传惊惧忧东综岁质当", "確診現傳驚懼憂東綜歲質當")     # 簡體標題先換成規則用得到的繁體字
# 早期消息的寫法。「不明病毒」太常被拿來下標題，不收
EARLY = [("不明肺炎", r"(肺炎|病毒|疫情|流感).{0,12}人傳人|(不明|未知|未明).{0,6}(肺炎|呼吸道)|肺炎.{0,6}(原因不明|群聚|聚集性|病因不明)|非典型肺炎|新型冠狀病毒"),
         ("SARS", r"(爆|疑|傳|現|染|驚|憂).{0,10}(SARS|沙士|非典(?!型))|(SARS|沙士|非典(?!型)).{0,8}(爆|疑|重現|再現|確診|疫情|病例|重來)"),
         ("MERS", r"(MERS|中東呼吸).{0,14}(確診|首例|群聚|人傳人|死|病例|爆)|(確診|首例|群聚|人傳人|死|現|爆|增).{0,12}(MERS|中東呼吸)"),
         ("新型流感", r"(H5N\d|H7N\d|H9N\d|禽流感).{0,12}(人傳人|人類|確診|死亡)|(人類|確診).{0,10}(H5N\d|H7N\d|H9N\d|禽流感)")]
OLD = r"SARS-CoV|貴公司|軟件|軟體|漲價|藥物|療法|疫苗|研究|論文|回顧|週年|周年|溯源|電影|小說|當年|年前|豬|雞|鴨|禽場|養殖"

def early(titles):
    """titles＝[{t, u, ts, src}] → {病名: [符合的標題]}，新的在前"""
    out = {}
    for z in sorted(titles, key=lambda z: -z["ts"]):
        t = z["t"].translate(S2T)
        if re.search(OLD, t):
            continue
        for name, p in EARLY:
            if re.search(p, t, re.I):
                out.setdefault(name, []).append(z); break
    return out

def headlines(hours=None):
    """抓媒體 RSS 標題；只用內建套件，tg_watch 也能用"""
    import urllib.request, urllib.parse
    from email.utils import parsedate_to_datetime
    hours = hours or (72 if dt.datetime.now(TPE).weekday() == 0 else 20)      # 星期一往回看整個週末
    out, seen, now = [], set(), time.time()
    for kw in FUTU_KW:
        try:
            with urllib.request.urlopen(urllib.request.Request(FUTU + urllib.parse.quote(kw), headers={"User-Agent": "futunn-news-search/0.0.2 (Skill)"}), timeout=20) as r:
                for z in json.loads(r.read().decode("utf-8")).get("data") or []:
                    t, ts = html.unescape(re.sub(r"<[^>]+>", "", z.get("title", ""))).strip(), int(z.get("publish_time") or 0)
                    if t and t not in seen and now - hours * 3600 < ts < now + 3600:
                        seen.add(t); out.append({"t": t, "u": z.get("url", ""), "ts": ts, "src": "富途快訊"})
        except Exception as e:
            print(f"   富途「{kw}」失敗：{type(e).__name__}", flush=True)
    for src, url in FEEDS:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
                text = r.read().decode("utf-8", "replace")
        except Exception as e:
            print(f"   {src} RSS 失敗：{type(e).__name__}", flush=True); continue
        for b in re.findall(r"<item\b.*?</item>", text, re.S):
            def tag(n):
                m = re.search(rf"<{n}\b[^>]*>(.*?)</{n}>", b, re.S)
                return html.unescape(re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", m.group(1), flags=re.S)).strip() if m else ""
            try:
                ts = int(parsedate_to_datetime(tag("pubDate")).timestamp())
            except Exception:
                continue
            t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", tag("title")))
            if t and t not in seen and now - hours * 3600 < ts < now + 3600:
                seen.add(t); out.append({"t": t, "u": tag("link"), "ts": ts, "src": src})
    return out

def _ts(s):
    d = dt.datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
    return int((d if d.tzinfo else d.replace(tzinfo=TPE)).timestamp())

class _R:                       # 沒有 requests 時用內建套件，長得一樣就好
    def __init__(self, r): self.status_code, self.content = r.status, r.read()
    def json(self): return json.loads(self.content.decode("utf-8"))

def _get(url, tries=3):
    try: import requests
    except ImportError: requests = None
    for k in range(tries):
        try:
            if requests is None:
                import urllib.request
                with urllib.request.urlopen(urllib.request.Request(url.replace(" ", "%20"), headers=UA), timeout=20) as f:
                    return _R(f)
            r = requests.get(url, headers=UA, timeout=(10, 30))
            if r.status_code == 200:
                return r
            print(f"   HTTP {r.status_code}", flush=True)
        except Exception as e:
            print(f"   第 {k+1} 次失敗：{str(e)[:120]}", flush=True)
        if k + 1 < tries: time.sleep(3 * (k + 1))
    return None

def parse_cdc(text):
    out = []
    for b in re.findall(r"<item\b.*?</item>", text, re.S):
        def tag(n):
            m = re.search(rf"<{n}\b[^>]*>(.*?)</{n}>", b, re.S)
            v = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", m.group(1), flags=re.S) if m else ""
            return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html.unescape(v))).strip()
        try:
            out.append({"t": tag("title"), "x": tag("description")[:6000], "u": tag("link"), "ts": _ts(tag("a10:updated") or tag("updated")), "src": "疾管署"})
        except Exception:
            continue
    return out

def quiet():
    """每檔前 60 個交易日最高收盤比最低收盤高多少；15% 以內算沉寂（2019/12/31 就是沉寂後突然一起動）"""
    try:
        P = json.load(open("data/prices.json", encoding="utf-8"))["c"]
    except Exception as e:
        print("   日收盤讀不到：", e, flush=True); return {}
    out = {}
    for c in EPB:
        h = [x for x in P.get(c, [])[-60:] if x]
        if len(h) >= 40:
            out[c] = round(max(h) / min(h) - 1, 3)
    return out

def official(raw, now, tries=3):
    """抓疾管署、WHO，和之前留著的 raw 合起來；回傳 (全部項目, 各來源幾則)。早上 run() 和盤中 tg_watch 共用"""
    items = []; ok = {}
    r = _get(CDC, tries); got = parse_cdc(r.content.decode("utf-8", "replace")) if r else []
    ok["cdc"] = len(got); items += got
    r = _get(WHO, tries); got = []
    try:
        for z in (r.json()["value"] if r else []):
            got.append({"t": z["Title"], "x": "", "u": "https://www.who.int/emergencies/disease-outbreak-news/item" + z["ItemDefaultUrl"],
                        "ts": _ts(z["PublicationDateAndTime"]), "src": "WHO"})
    except Exception as e:
        print("   WHO 格式不符：", e, flush=True)
    ok["who"] = len(got); items += got
    # 疾管署一次只給最近 10 則，把前幾天抓到的留著一起算
    seen = {z["u"] for z in items}
    return items + [z for z in raw if z["u"] not in seen and now - z["ts"] < KEEP * 86400], ok

def risen(A, base):
    """盤中要通知的：等級比 base（{病名: 官方等級}）高，或呼吸道疾病第一次出現在官方消息"""
    return [z for z in A if z["lv"] > base.get(z["n"], 0) and (z["lv"] >= 2 or z["resp"])]

def run():
    now = int(time.time()); old = {}
    try: old = json.load(open(OUT, encoding="utf-8"))
    except Exception: pass
    items, ok = official(old.get("raw", []), now)
    A = judge(items, now)
    try:                                    # 早期消息：官方已經列的病不重複
        hl = headlines(); ok["media"] = len(hl); have = {z["n"] for z in A}
        for name, L in early(hl).items():
            if name not in have:
                A.append({"n": name, "lv": 1, "resp": True, "why": ["媒體先報，疾管署還沒發布"], "j": view(name, 1, set(), [{"t": ""}]), "ts": L[0]["ts"], "f": L[-1]["ts"], "i": L[:3]})
        A.sort(key=lambda z: (-z["lv"], not z["resp"], -z["ts"]))
    except Exception as e:
        print("   早期消息失敗：", e, flush=True)
    raw = [z for z in items if any(re.search(p, z["t"], re.I) for _, p, _ in DIS)]
    body = {"at": dt.datetime.now(TPE).strftime("%Y-%m-%d %H:%M"), "ok": ok, "lv": A[0]["lv"] if A else 0, "a": A, "rg": quiet(), "raw": raw}
    os.makedirs("news", exist_ok=True)
    json.dump(body, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"疫情消息：疾管署 {ok['cdc']} 則、WHO {ok['who']} 則；" + ("、".join(f"{z['n']} 等級 {z['lv']}（{'、'.join(z['why']) or '官方通報'}）" for z in A) or "目前沒有"), flush=True)

if __name__ == "__main__":
    run()
