# 亞股的新聞和一句話總結：由 jpkr.py 呼叫，結果併進亞股資料（加密後才存檔，見 seal.py）。
# 2026-12-29 起不再抓 Yahoo Japan 成交值排行、Naver 市值排行與題材（兩邊條款都禁止自動抓取），所以沒有「最熱族群」「成交值排行」「韓國題材」；不要再加回來。
# 新聞：富途新聞搜尋（同 news_collect.py），只留最近 20 小時、標題有提到該公司／市場的，只存標題和連結；有 GEMINI_API_KEY 再寫一句總結。
import json, os, re, time
import requests


# ── 新聞 ──
def news(keys):
    """keys：[(搜尋詞, [標題要包含的字，空＝不限])]；回傳去重後最近 20 小時的標題"""
    try:
        from news_collect import get as fsearch, ts, clean
    except Exception as e:
        print("  [提醒] 新聞模組載入失敗：", e)
        return []
    cut, seen, out = time.time() - 20 * 3600, set(), []
    for kw, must in keys:
        data = fsearch(kw) or []
        for it in data:
            t, title = ts(it.get("publish_time")), clean(it.get("title"))
            if not t or t < cut or not title or title in seen:
                continue
            if must and not any(w.lower() in title.lower() for w in must):
                continue
            seen.add(title)
            out.append({"k": kw, "t": title, "u": it.get("url", ""), "ts": int(t)})
        time.sleep(1)
    out.sort(key=lambda x: -x["ts"])
    print(f"  日韓新聞：{len(out)} 則", flush=True)
    return out[:40]


UPW = r"領漲|帶動|推升|走強|走高|強勢|上漲|大漲|勁揚|收高|飆"
DNW = r"領跌|拖累|走弱|走低|弱勢|下跌|大跌|重挫|收低|收黑|受挫"


WHY = re.compile(r"漲|跌|領升|升逾|買入|賣出|買超|賣超|成交|資金|財報|業績|營收|獲利|盈利|訂單|需求|報價|價格|出口|關稅|制裁|升息|降息|評級|缺貨|短缺|供應|產能|擴產|減產|庫存|併購|收購|合併|補貼")
NOWHY = re.compile(r"人才|大學|獎金|捐|贊助|辦公大樓|信託|運營啟動|運營啓動|典禮|徵才|招聘")


def why_ok(why):
    """族群為什麼熱：只留和股價、供需、財報有關的；人才培養、獎金這類新聞不能當原因，寧可不寫"""
    return {k: v for k, v in (why or {}).items() if WHY.search(v) and not NOWHY.search(v)}


def ai_bad(a, J):
    """AI 摘要和當天漲跌對不上就回傳原因：跌的股票寫成帶動上漲（或相反）、指數有漲有跌卻寫全面。"""
    P = {}
    for r in J.get("st") or []:
        P[r[0]] = r[2]
    for t in [a.get("one", "")] + [f"{k}{v}" for k, v in (a.get("why") or {}).items()]:
        for s in re.split(r"[，。；,;]", re.sub(r"[【】]", "", t)):
            s = s.replace(" ", "")
            for n, p in P.items():
                if n.replace(" ", "") in s:
                    if p < 0 and re.search(UPW, s) and not re.search(DNW, s):
                        return f"{n} 當天 {p:+.1f}%，卻寫「{s}」"
                    if p > 0 and re.search(DNW, s) and not re.search(UPW, s):
                        return f"{n} 當天 {p:+.1f}%，卻寫「{s}」"
    ix = [x[2] for x in J.get("idx") or [] if x[0] in ("日經", "KOSPI", "KOSDAQ")]
    if ix and re.search(r"全面|同步|齊[漲跌]", a.get("one", "")) and min(ix) < 0 < max(ix):
        return "日韓指數有漲有跌，卻寫全面"
    return None


def ai_summary(J):
    """Gemini 寫一句總結＋各熱族群一行原因；只能用材料裡的標題"""
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key or not J.get("news"):
        return None
    G = {}
    for r in J.get("st") or []:
        G.setdefault(r[3].split("（")[0], []).append(r[2])
    mat = {"指數": J.get("idx"), "個股當日漲跌%": {r[0]: r[2] for r in J.get("st") or []},
           "追蹤股的族群平均漲跌%": {g: round(sum(v) / len(v), 2) for g, v in G.items()},
           "新聞標題": [x["t"] for x in J["news"][:30]]}
    prompt = ("你是台股研究助理。以下是今天日股、韓股、陸股的收盤漲跌（只有我們追蹤的股票，不是全市場）與新聞標題。\n"
              "用繁體中文（台灣用語）輸出 JSON：{\"one\":\"一句話總結今天亞股盤勢（50 字內），把 2～3 個漲跌最明顯的族群用【】框起來\","
              "\"why\":{\"族群名稱\":\"這個族群今天漲跌的原因（25 字內）\"}}。\n"
              "規則：只能用材料裡的事實；寫誰帶動漲跌前要先核對它的漲跌%；族群平均只代表追蹤的幾檔，不要寫成整個市場；why 只寫有標題明確提到該族群或其個股的，找不到就不要放；why 必須是會影響股價的事（財報、訂單、報價、供需、政策、資金進出），人才培養、獎金、活動、蓋辦公室不算；不預測走勢、不做買賣建議。\n\n"
              + json.dumps(mat, ensure_ascii=False))
    for model in [os.environ.get("GEMINI_MODEL", "") or "gemini-flash-latest", "gemini-flash-lite-latest"]:
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                              params={"key": key}, timeout=(15, 90),
                              json={"contents": [{"parts": [{"text": prompt}]}],
                                    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}})
            a = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            if isinstance(a, dict) and a.get("one"):
                a = {"one": str(a["one"])[:80], "why": why_ok({k: str(v)[:40] for k, v in (a.get("why") or {}).items()})}
                bad = ai_bad(a, J)
                if bad:
                    print(f"  [提醒] 日韓 AI 摘要不採用（{model}）：{bad}", flush=True)
                    continue
                return a
        except Exception as e:
            print(f"  [提醒] Gemini {model} 失敗：{e}", flush=True)
    return None


def collect(J, live):
    """J＝jpkr.py 的輸出；live＝{'jp':今天有開盤, 'kr':...}。直接把新聞和總結寫進 J"""
    keys = [("日股", []), ("日經", ["日經", "日股", "日本股"]), ("韓股", []), ("KOSPI", ["KOSPI", "韓股", "韓國股"])]
    big = sorted((r for r in J.get("st") or [] if re.search(r"\.(T|KS|KQ)$", r[1])), key=lambda r: -abs(r[2]))[:6]      # 日韓追蹤股裡漲跌最大的 6 檔
    keys += [(r[0], [r[0].replace(" ", ""), r[0]]) for r in big]
    J["news"] = news(keys)
    a = ai_summary(J)
    if a:
        J["ai"] = a
