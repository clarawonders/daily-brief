# 盤前速覽（自動版）：拿當天的盤前新聞清單＋美股隔夜漲跌＋台股收盤，請 Gemini 整理成和手動版同樣格式的速覽，存成 brief/YYYY-MM-DD.json
# 頁面 brief.html 會直接顯示。重點追蹤（加密的那一份）不會送給 Gemini。
# 需要 GitHub Secrets：GEMINI_API_KEY。可選：GEMINI_MODEL（預設 gemini-flash-latest）
import json, os, re, sys, time, datetime as dt
import requests

TPE = dt.timezone(dt.timedelta(hours=8))
KEY = os.environ.get("GEMINI_API_KEY", "")
MODELS = [m for m in [os.environ.get("GEMINI_MODEL", ""), "gemini-flash-latest", "gemini-flash-lite-latest"] if m]
US = [("道瓊", "^DJI"), ("標普 500", "^GSPC"), ("那斯達克", "^IXIC"), ("費城半導體", "^SOX"),
      ("台積電 ADR", "TSM"), ("輝達", "NVDA"), ("博通", "AVGO"), ("美光", "MU"), ("超微", "AMD")]

TW = [("加權指數", "^TWII"), ("櫃買指數", "^TWOII")]

def tw_close():
    """台股最近一個交易日收盤：讀網站每天 16:30 更新的 data/index.json（t＝加權、o＝櫃買）"""
    out = []
    try:
        d = json.load(open("data/index.json", encoding="utf-8"))
        for key, n in (("t", "加權指數"), ("o", "櫃買指數")):
            rows = sorted((d.get(key) or {}).items())
            if len(rows) >= 2:
                (d1, c1), (_, c0) = rows[-1], rows[-2]
                day = f"{int(d1[5:7])}/{int(d1[8:10])}"
                out.append({"n": f"{n} {day}", "v": f"{c1:,.2f}", "p": round((c1 / c0 - 1) * 100, 2)})
                print(f"  台股 {out[-1]['n']}: {out[-1]['v']}（{out[-1]['p']:+.2f}%）", flush=True)
    except Exception as e:
        print(f"  台股收盤讀取失敗：{e}", flush=True)
    return out

def us_moves():
    out = []
    for n, sym in US:
        try:
            r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}",
                             params={"range": "5d", "interval": "1d"},
                             headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
            c = [x for x in r.json()["chart"]["result"][0]["indicators"]["quote"][0]["close"] if x]
            if len(c) >= 2:
                out.append([n, round((c[-1] / c[-2] - 1) * 100, 2)])
                print(f"  美股 {n}: {out[-1][1]:+.2f}%", flush=True)
        except Exception as e:
            print(f"  美股 {n} 讀取失敗：{e}", flush=True)
        time.sleep(0.5)
    return out

PROMPT = """你是台股盤前研究助理。以下是今天清晨整理的財經新聞標題（含時間與分類），以及美股隔夜漲跌。
請只根據這些材料，整理成給台股投資人看的「盤前速覽」，用繁體中文（台灣用語：輝達、川普、美光、超微）。

規則：
- 只能用材料裡有的事實，不要自己補數字、日期或公司；材料沒寫的就不要寫。
- 一定要挑滿 10 件對「今天台股開盤」最重要的事，同一件事的多則標題合併成一件。優先：美股與半導體、AI 供應鏈、
  記憶體與零組件漲價缺貨、台積電、川普與關稅、聯準會、馬斯克、黃仁勳、重要公司的訂單與法說、台股盤勢。
- 個股只寫公司名稱，不寫股票代號。gr 的相關公司和 st 的個股都只放台股上市櫃公司，不放美股公司。
- 只是「受邀參加法說會」「召開股東會」這類例行公告、沒有具體營運內容的，不要當成事件或個股消息。
- 觀點只說可能影響哪些族群，不要寫「開盤有望」「具支撐」這類對個股走勢的預測。
- 觀點寫「對台股或哪個族群的可能影響」，用「可能」「留意」這類語氣，不做買賣建議。

輸出 JSON，格式：
{"one": "一句話總結今天盤前重點（45 字內），把 2～3 個主線族群或關鍵字用【】框起來",
 "tiles": {"hot": ["最熱的話題（15 字內）", "一句說明", 對應的事件編號（1～10 的數字）],
           "div": ["看法最分歧的話題", "一句說明兩邊說法", 事件編號],
           "due": ["接下來最該觀察的事", "一句說明", 事件編號]},
 "ev": [{"c": "分類標籤（2～5 字，例如：法遵、AI 基建、總經、記憶體、台股、關稅、AI 模型）",
         "t": "事件標題（25 字內）", "k": "一句結論（30 字內）",
         "f": "事實：材料中的具體內容（2～3 句）", "o": "觀點：對台股／族群的可能影響（1～2 句）"}],
 "gr": [{"n": "可能受影響的台股族群", "d": "偏多、偏空、震盪 或 分化震盪", "w": "一句原因",
         "s": "相關台股公司名稱，用頓號分隔，最多 6 個"}],
 "st": [{"n": "公司名稱（台股為主）", "t": "一句重點", "b": "2～3 句說明"}],
 "rk": [{"t": "風險名稱", "b": "一句說明"}],
 "mf": [{"n": "昨日主流族群或個股名稱", "y": "昨天上榜原因（照抄材料，15 字內）", "t": "今天相關新聞的重點一句；沒有相關新聞就寫「無新消息」"}]}
mf：從「昨日盤後主流」挑 6～10 個，有新消息的排前面；只能用該項目後面列出的相關標題，標題跟它無關就寫「無新消息」。
昨日主流裡有新消息的族群與個股，也優先放進 ev、gr、st。
gr 給 4～5 個，每個至少列 3 家台股；st 給 5～8 個（材料不夠就少給，不要湊數）；rk 給 3 個。

美股隔夜：
{US}

昨日盤後主流（台股盤後整理挑出的主流族群與重點個股，後面附今天搜到的相關新聞標題）：
{MF}

新聞標題（時間｜分類｜標題）：
{NEWS}
"""

def ask(prompt):
    last = None
    for m in MODELS:
        for k in range(3):
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                                  params={"key": KEY}, timeout=(15, 180),
                                  json={"contents": [{"parts": [{"text": prompt}]}],
                                        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3}})
                j = r.json()
                if r.status_code != 200:
                    last = f"{m} HTTP {r.status_code}: {str(j.get('error', {}).get('message', ''))[:200]}"
                    print("  " + last, flush=True)
                    if r.status_code in (400, 403, 404):
                        break                      # 模型名稱或金鑰問題：換下一個模型
                    time.sleep(20 * (k + 1)); continue
                txt = j["candidates"][0]["content"]["parts"][0]["text"]
                txt = re.sub(r"^```(json)?|```$", "", txt.strip()).strip()
                print(f"  Gemini 模型：{m}", flush=True)
                return json.loads(txt)
            except Exception as e:
                last = f"{m}: {e}"
                print("  " + last, flush=True)
                time.sleep(10 * (k + 1))
    sys.exit(f"[錯誤] Gemini 沒有回應：{last}")

def write_days():
    """把 AI 速覽整理成首頁用的 brief/days.js：首頁同一天沒有手動版時，就顯示這份"""
    try:
        idx = json.load(open("brief/index.json", encoding="utf-8"))
    except Exception:
        return
    W = "一二三四五六日"
    import offday
    OFF = offday.sync()
    out = []
    for x in idx[:60]:
        try:
            b = json.load(open(f"brief/{x['d']}.json", encoding="utf-8"))
        except Exception:
            continue
        if b.get("src") not in ("auto", "hand", "muse"):     # hand＝人工整理、muse＝Muse 新聞手動整併，一樣放上首頁
            continue
        ev = [{"id": f"E{i + 1:02d}", "t": e.get("t", ""), "k": e.get("t", ""), "c": "",
               "s": "、".join(e.get("s") or []) if isinstance(e.get("s"), list) else str(e.get("s") or "")}
              for i, e in enumerate(b.get("ev", []))]
        out.append({"d": b["d"], "w": "週" + W[dt.date.fromisoformat(b["d"]).weekday()],
                    "title": "休市" if OFF.get(b["d"]) else b.get("title") or "盤前速覽（AI 自動整理）",
                    "url": f"brief{2 if b.get('v', 1) >= 2 else ''}.html?d={b['d']}",
                    "summary": re.sub(r"[【】]", "", b.get("one", "")), "top": [e["id"] for e in ev[:3]], "events": ev,
                    "groups": [{"n": g.get("n", ""), "s": 1 if "多" in g.get("d", "") and "空" not in g.get("d", "") else
                                -1 if "空" in g.get("d", "") and "多" not in g.get("d", "") else 0} for g in b.get("gr", [])[:5]],
                    "focus": [x.get("n", "") for x in b.get("st", [])[:6]]})
    open("brief/days.js", "w", encoding="utf-8").write("window.AIDAYS=" + json.dumps(out, ensure_ascii=False) + ";\n")
    print(f"首頁 AI 速覽清單：{len(out)} 天", flush=True)

def decrypt_secret(box, password):
    """解開新聞清單裡加密的重點追蹤（和 news_collect.encrypt_secret 同一套）"""
    import base64
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    b = lambda x: base64.b64decode(x)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=b(box["s"]), iterations=box["n"]).derive(password.encode("utf-8"))
    return json.loads(AESGCM(key).decrypt(b(box["i"]), b(box["c"]), None))

def focus_mf():
    """重點追蹤的股票如果昨天也在盤後主流名單裡，加回昨日主流追蹤（只用在速覽，不出現在搜尋紀錄）"""
    focus = [w.strip() for w in os.environ.get("NEWS_FOCUS", "").split(",") if w.strip()]
    if not focus:
        return []
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import news_collect
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            full = news_collect.digest_kw([])
        return [x for x in (full or {}).get("s", []) if any(w.lower() in (x["n"] + x.get("c", "")).lower() for w in focus)]
    except Exception:
        return []

def main():
    if not KEY:
        sys.exit("[錯誤] 沒有設定 GEMINI_API_KEY")
    day = dt.datetime.now(TPE).strftime("%Y-%m-%d")
    path = f"brief/{day}.json"
    if os.path.exists(path):
        try:
            if json.load(open(path, encoding="utf-8")).get("src") != "auto":
                print(f"{path} 是手動版，不覆蓋"); write_days(); return
        except Exception:
            pass
    news = json.load(open(f"news/{day}.json", encoding="utf-8"))
    fx = []                                     # 重點追蹤的新聞：解密後也交給速覽（py 同意速覽可以寫）
    if news.get("fx") and os.environ.get("PAGE_PASSWORD"):
        try:
            fx = decrypt_secret(news["fx"], os.environ["PAGE_PASSWORD"])
            print(f"重點追蹤新聞：{len(fx)} 則一起整理", flush=True)
        except Exception:
            print("重點追蹤新聞解不開（略過）", flush=True)
    allx = sorted(news["items"] + fx, key=lambda x: (-x.get("sc", 0), -x["ts"]))
    items = allx[:160]
    mf = dict(news.get("mf") or {})
    if mf:
        mf["s"] = mf.get("s", []) + focus_mf()
    mk_items = [x for x in allx if "昨日主流" in x.get("g", []) or x.get("f")][:150]
    mlines = []
    if mf:
        mlines.append(f"（盤後整理 {mf.get('d')}）")
        isg = {id(g) for g in mf.get("g", [])}
        for x in mf.get("g", []) + mf.get("s", []):
            hits = [y["t"] for y in mk_items if x["n"] in y.get("k", []) or (id(x) not in isg and x["n"] in y["t"])]
            if id(x) not in isg:                 # 個股：標題要真的提到公司名稱才算（搜尋結果常混進無關新聞）
                hits = [t for t in hits if x["n"] in t or (x.get("c") and x["c"] in t)]
            hits = hits[:6]
            mlines.append(f"■ {x['n']}｜{x['y']}｜今天相關標題：" + ("；".join(hits) if hits else "無"))
    lines = []
    for x in items:
        t = dt.datetime.fromtimestamp(x["ts"], TPE).strftime("%m/%d %H:%M")
        tag = "、".join((x.get("p") or []) + [("台股個股" if g == "重點追蹤" else g) for g in x.get("g", [])[:2]])
        lines.append(f"{t}｜{tag}｜{x['t']}")
    print(f"送給 Gemini：{len(lines)} 則標題", flush=True)
    print("[1/3] 抓美股隔夜漲跌", flush=True)
    us = us_moves()
    print("[2/3] 抓台股最近收盤", flush=True)
    mk = tw_close()
    print("[3/3] 請 Gemini 整理", flush=True)
    res = ask(PROMPT.replace("{US}", "\n".join(f"{n} {v:+.2f}%" for n, v in us) or "（沒抓到）")
                    .replace("{MF}", "\n".join(mlines) or "（沒有資料）")
                    .replace("{NEWS}", "\n".join(lines)))
    ev = [e for e in res.get("ev", []) if e.get("t")][:10]
    body = {"d": day, "src": "auto", "at": dt.datetime.now(TPE).strftime("%H:%M"),
            "one": str(res.get("one", ""))[:90], "tiles": res.get("tiles") or {}, "mk": mk, "us": us, "ev": ev,
            "gr": (res.get("gr") or [])[:6], "mf": (res.get("mf") or [])[:12], "mfd": mf.get("d", ""), "st": (res.get("st") or [])[:8], "rk": (res.get("rk") or [])[:4]}
    os.makedirs("brief", exist_ok=True)
    json.dump(body, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    idx = []
    try:
        idx = json.load(open("brief/index.json", encoding="utf-8"))
    except Exception:
        pass
    idx = [x for x in idx if x.get("d") != day]
    idx.insert(0, {"d": day, "one": re.sub(r"[【】]", "", body["one"])})
    idx.sort(key=lambda x: x["d"], reverse=True)
    json.dump(idx, open("brief/index.json", "w", encoding="utf-8"), ensure_ascii=False)
    write_days()
    print(f"完成：{path}，{len(ev)} 件事件；一句話：{body['one']}")

if __name__ == "__main__":
    main()
