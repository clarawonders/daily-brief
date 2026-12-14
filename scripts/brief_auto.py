# 盤前速覽（自動版）：拿當天的盤前新聞清單＋美股隔夜漲跌，請 Gemini 整理成省量版速覽，存成 brief/YYYY-MM-DD.json
# 頁面 brief.html 會直接顯示。重點追蹤（加密的那一份）不會送給 Gemini。
# 需要 GitHub Secrets：GEMINI_API_KEY。可選：GEMINI_MODEL（預設 gemini-flash-latest）
import json, os, re, sys, time, datetime as dt
import requests

TPE = dt.timezone(dt.timedelta(hours=8))
KEY = os.environ.get("GEMINI_API_KEY", "")
MODELS = [m for m in [os.environ.get("GEMINI_MODEL", ""), "gemini-flash-latest", "gemini-flash-lite-latest"] if m]
US = [("道瓊", "^DJI"), ("標普 500", "^GSPC"), ("那斯達克", "^IXIC"), ("費城半導體", "^SOX"),
      ("台積電 ADR", "TSM"), ("輝達", "NVDA"), ("博通", "AVGO"), ("美光", "MU"), ("超微", "AMD")]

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
- 挑對「今天台股開盤」最重要的 8～10 件事，同一件事的多則標題合併成一件。優先：美股與半導體、AI 供應鏈、
  記憶體與零組件漲價缺貨、台積電、川普與關稅、聯準會、馬斯克、黃仁勳、重要公司的訂單與法說。
- 個股只寫公司名稱，不寫股票代號。
- 觀點要寫出「對台股或哪個族群的可能影響」，用「可能」「留意」這類語氣，不做買賣建議。

輸出 JSON，格式：
{"one": "一句話總結今天盤前重點（40 字內）",
 "tiles": {"hot": ["最熱的話題（10 字內）", "一句說明"],
           "div": ["看法最分歧的話題", "一句說明兩邊說法"],
           "due": ["近期待公布的事件", "一句說明時間與看點"]},
 "ev": [{"t": "事件標題（25 字內）", "k": "一句結論（30 字內）",
         "f": "事實：材料中的具體內容", "o": "觀點：對台股／族群的可能影響",
         "s": ["相關台股或美股公司名稱，最多 4 個"]}]}

美股隔夜：
{US}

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
    out = []
    for x in idx[:60]:
        try:
            b = json.load(open(f"brief/{x['d']}.json", encoding="utf-8"))
        except Exception:
            continue
        if b.get("src") != "auto":
            continue
        ev = [{"id": f"E{i + 1:02d}", "t": e.get("t", ""), "k": e.get("t", ""), "c": "",
               "s": "、".join(e.get("s") or []) if isinstance(e.get("s"), list) else str(e.get("s") or "")}
              for i, e in enumerate(b.get("ev", []))]
        out.append({"d": b["d"], "w": "週" + W[dt.date.fromisoformat(b["d"]).weekday()],
                    "title": "盤前速覽（AI 自動整理）", "url": f"brief.html?d={b['d']}",
                    "summary": b.get("one", ""), "top": [e["id"] for e in ev[:3]], "events": ev})
    open("brief/days.js", "w", encoding="utf-8").write("window.AIDAYS=" + json.dumps(out, ensure_ascii=False) + ";\n")
    print(f"首頁 AI 速覽清單：{len(out)} 天", flush=True)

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
    items = sorted(news["items"], key=lambda x: (-x.get("sc", 0), -x["ts"]))[:160]   # 只用公開的新聞，重點追蹤不送出
    lines = []
    for x in items:
        t = dt.datetime.fromtimestamp(x["ts"], TPE).strftime("%m/%d %H:%M")
        tag = "、".join((x.get("p") or []) + x.get("g", [])[:2])
        lines.append(f"{t}｜{tag}｜{x['t']}")
    print(f"送給 Gemini：{len(lines)} 則標題", flush=True)
    print("[1/2] 抓美股隔夜漲跌", flush=True)
    us = us_moves()
    print("[2/2] 請 Gemini 整理", flush=True)
    res = ask(PROMPT.replace("{US}", "\n".join(f"{n} {v:+.2f}%" for n, v in us) or "（沒抓到）")
                    .replace("{NEWS}", "\n".join(lines)))
    ev = [e for e in res.get("ev", []) if e.get("t")][:10]
    body = {"d": day, "src": "auto", "at": dt.datetime.now(TPE).strftime("%H:%M"),
            "one": str(res.get("one", ""))[:80], "tiles": res.get("tiles") or {}, "us": us, "ev": ev}
    os.makedirs("brief", exist_ok=True)
    json.dump(body, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    idx = []
    try:
        idx = json.load(open("brief/index.json", encoding="utf-8"))
    except Exception:
        pass
    idx = [x for x in idx if x.get("d") != day]
    idx.insert(0, {"d": day, "one": body["one"]})
    idx.sort(key=lambda x: x["d"], reverse=True)
    json.dump(idx, open("brief/index.json", "w", encoding="utf-8"), ensure_ascii=False)
    write_days()
    print(f"完成：{path}，{len(ev)} 件事件；一句話：{body['one']}")

if __name__ == "__main__":
    main()
