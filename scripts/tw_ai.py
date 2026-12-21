#!/usr/bin/env python3
"""台股盤後 AI 總結：由 digest.py 呼叫，把當天整理好的盤後資料交給 Gemini 寫標題、總結、重點、明日觀察。
- 只用 digest 裡的數據，不上網找資料；語氣照「以眼，不斷言」：描述、對照，不做買賣建議。
- 輸出裡的每個數字都要能在原始資料找到，對不上或出現建議字眼就整份不用（首頁改顯示規則版摘要）。
- 金鑰、模型和 jpkr_hot.py 共用：GEMINI_API_KEY、GEMINI_MODEL（選填）。"""
import json, os, re
import requests

BAN = re.compile(r"建議|買進|賣出|加碼|減碼|目標價|必漲|必跌|保證|穩賺|進場|出場|停損|停利")


def material(o):
    """從 digest 挑出要給 AI 的資料，欄位用中文名，AI 比較不會讀錯。"""
    M, mk, ch = {}, o.get("mkt") or {}, o.get("chip") or {}
    if o.get("sec"):
        M["族群摘要（規則產生）"] = o["sec"]
    if o.get("mk"):
        M["大類族群漲跌家數"] = {"加權漲跌%": o["mk"].get("t0"), "上漲族群": o["mk"].get("up"), "下跌族群": o["mk"].get("dn"), "族群總數": o["mk"].get("n")}
    if mk.get("spot"):
        s = mk["spot"]; M["三大法人現貨（上市，億元）"] = {"資料日": s["d"], "外資": s["f"], "投信": s["t"], "自營商": s["dl"]}
    if mk.get("fut"):
        M["外資台指期淨部位（口）"] = {"淨口數": mk["fut"]["n"], "較前日": mk["fut"].get("chg")}
    if mk.get("mg"):
        g = mk["mg"]; M["融資"] = {"資料日（可能不是今天）": g["d"], "餘額億元": g["loan"], "增減億元": g["chg"], "維持率%": g["r"], "維持率變化點": g["rc"]}
    if mk.get("br"):
        b = mk["br"]; M["市場寬度"] = {"一年新高家數": b["h1"], "一年新低家數": b["l1"], "站上月線%": b["m20"], "站上季線%": b["m60"]}
    if ch:
        M["個股法人（億元）"] = {"外資買超前3": ch.get("fb"), "外資賣超前3": ch.get("fs"), "投信買超前3": ch.get("tb"), "投信賣超前3": ch.get("ts"), "外資投信同買家數": ch.get("both")}
    W = o.get("war") or {}
    if W:
        M["戰情室收盤"] = {"加權%": W.get("tw"), "櫃買%": W.get("ot"), "上漲家數": W.get("up"), "下跌家數": W.get("dn"),
                        "盤型": (W.get("pt") or {}).get("nm"),
                        "主流族群": [[x["k"], x["r"], [s[1] for s in x["s"]]] for x in (W.get("main") or [])],
                        "弱勢族群": [[x["k"], x["r"], [s[1] for s in x["s"]]] for x in (W.get("bad") or [])],
                        "強族群裡逆勢下跌的股": [[s[1], s[2], s[3]] for s in ((W.get("sd") or {}).get("s") or [])],
                        "弱族群裡逆勢上漲的股": [[s[1], s[2], s[3]] for s in ((W.get("su") or {}).get("s") or [])]}
    P = o.get("pan") or {}
    if P:
        M["盤中軌跡"] = {"盤中異動族群數": P.get("n"), "撐到收盤": [a[0] for a in P.get("held") or []], "盤中強但回落": [a[0] for a in P.get("fade") or []],
                     "上漲家數比例%": P.get("up"), "尾盤": {"拉": "拉高", "殺": "殺低", "平": "持平"}.get(P.get("tail"))}
    nm = o.get("nm") or {}
    if nm:
        M["新主流（族群指數）"] = {"近20日亮大星": [[x["k"], x["d"], x.get("g")] for x in nm.get("big", [])[:5]], "醞釀中": [x["k"] for x in nm.get("brew", [])[:5]]}
    if o.get("ev"):
        M["今日事件"] = [[e["k"], e["n"], e["t"]] for e in o["ev"][:16]]
    jk = o.get("jk") or {}
    if jk.get("idx"):
        M["亞股"] = {"指數": jk["idx"], "落差最大": jk.get("big")}
    return M


def nums_in(x):
    """字串裡所有數字（去掉千分位），回傳 float 集合"""
    return {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", x)}


def allowed(M):
    """原始資料裡的數字，加上常見的四捨五入、絕對值寫法"""
    raw = json.dumps(M, ensure_ascii=False)
    ok = set()
    for v in nums_in(raw):
        for d in (0, 1, 2):
            ok.add(round(v, d))
    return ok


def check(a, M):
    txt = " ".join([a.get("h", ""), a.get("s", "")] + [p.get("t", "") for p in a.get("pts", [])] + list(a.get("watch", [])))
    if BAN.search(txt):
        return "出現建議字眼：" + BAN.search(txt).group(0)
    ok = allowed(M)
    bad = [n for n in nums_in(txt) if n not in ok and not (n <= 20 and n == int(n))]   # 20 以內的整數（家數、名次、天數）放行
    return "數字對不上：" + "、".join(str(b) for b in bad[:5]) if bad else None


def tw_summary(o):
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        return None
    M = material(o)
    if len(M) < 3:
        return None
    prompt = ("你是台股盤後研究助理。以下是今天台股收盤後整理好的資料（JSON）。\n"
              "用繁體中文（台灣用語）輸出 JSON：\n"
              "{\"h\":\"標題，一句話抓今天最重要的盤勢特徵（30 字內）\","
              "\"s\":\"總結 2～3 句（120 字內）：大盤怎麼走、錢往哪去、有什麼矛盾或背離\","
              "\"pts\":[{\"k\":\"資金|族群|籌碼|風險 其中之一\",\"t\":\"一條重點（45 字內）\"}]（剛好 3 條，類別不重複）,"
              "\"watch\":[\"明日觀察，寫成要看什麼現象，不寫結論（30 字內）\"]（1～2 條）}\n"
              "規則：\n"
              "1. 只能用資料裡的事實與數字，數字照抄、不要自己換算或加總；資料沒有的就不寫。\n"
              "2. 融資資料日不是今天時，要寫成「融資（某月某日）」或乾脆不提，不可說成今天。\n"
              "3. 特別點出背離：例如現貨買超但期貨空單增加、指數漲但新低家數多、族群盤中強但收盤回落。\n"
              "4. 只描述與對照，不預測漲跌、不做任何買賣或操作建議，不用「建議、買進、賣出、加碼、目標價」等字。\n\n"
              + json.dumps(M, ensure_ascii=False))
    for model in [os.environ.get("GEMINI_MODEL", "") or "gemini-flash-latest", "gemini-flash-lite-latest"]:
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                              params={"key": key}, timeout=(15, 90),
                              json={"contents": [{"parts": [{"text": prompt}]}],
                                    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}})
            a = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            if not (isinstance(a, dict) and a.get("h") and a.get("s")):
                continue
            a = {"h": str(a["h"])[:40], "s": str(a["s"])[:160],
                 "pts": [{"k": str(p.get("k", ""))[:4], "t": str(p.get("t", ""))[:60]} for p in (a.get("pts") or [])[:3] if isinstance(p, dict) and p.get("t")],
                 "watch": [str(w)[:40] for w in (a.get("watch") or [])[:2]]}
            why = check(a, M)
            if why:
                print(f"  [提醒] 台股 AI 總結不採用（{model}）：{why}", flush=True)
                continue
            a["m"] = model
            return a
        except Exception as e:
            print(f"  [提醒] Gemini {model} 失敗：{e}", flush=True)
    return None
