#!/usr/bin/env python3
"""新聞風向雲（自動版）：接在盤前新聞清單、盤前速覽後面跑，不需要 Muse。
資料：news/今天.json（標題、合併的同一件事、公司公告內文）＋ brief/今天.json（速覽選中的重點；2026-12-29 起速覽也只看標題）
步驟：
  1 挑出最重要的新聞（速覽選中的、多家報導的、分數高的）和公司公告，整理成逐則清單（格式同 Muse，方便人工重做）
  2 請 Gemini 把同一件事歸成題材，寫結論與 5 點重點、判斷每個題材對台股族群偏多或偏空
  3 檢查數字：結論、重點、題材說明裡的數字都要在清單裡找得到，找不到的句子刪掉
  4 用 scripts/cloud_build.py 產生 日期-news-cloud.html，更新 news-cloud-index.json
清單與題材存在 cloud/news/，之後想用 Muse 資料重做或加上 X 對照，都從這裡開始。
手動版（news-cloud-index.json 裡標 "src":"muse"）不會被覆蓋。測試：NEWS_CLOUD_TEST=1 → 只產生 cloud/news/test.html"""
import datetime as dt, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brief_auto as A

TPE = dt.timezone(dt.timedelta(hours=8))
TEST = os.environ.get("NEWS_CLOUD_TEST") == "1"
MAX_ITEMS, MAX_MERGED, MAX_MO = 70, 3, 10
CATS = ["巨頭與核心", "半導體與製造", "台股供應鏈", "網通與材料", "個股催化劑", "政經與政策", "新興題材", "總經與市場"]


def load(p, d=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def clean(s):
    return re.sub(r"\s+", " ", str(s or "")).replace("｜", "／").strip()


def site(x):
    h = re.sub(r"^https?://(www\.)?", "", x.get("u") or "").split("/")[0]
    if "futunn" in h:
        return "富途"
    return clean((x.get("src") or h or "—").split("・")[0])


def hm(ts):
    return dt.datetime.fromtimestamp(ts, TPE).strftime("%m/%d %H:%M")


def nums(s):
    s = re.sub(r"(?<=\d)[,，](?=\d{3})", "", str(s or ""))
    return [(float(x), len(x.split(".")[1]) if "." in x else 0) for x in re.findall(r"\d+(?:\.\d+)?", s)]


def backed(out, src):
    S = [a for a, _ in nums(src)]
    return all(any(abs(round(b, d) - a) < 1e-9 for b in S) for a, d in nums(out))


def keep_backed(text, src):
    """逐句檢查，數字對不上原文的句子拿掉"""
    parts = re.split(r"(?<=[。；])", text)
    ok = [p for p in parts if p.strip() and backed(p, src)]
    return "".join(ok).strip()


def main():
    day = dt.datetime.now(TPE).strftime("%Y-%m-%d")
    N = load(f"news/{day}.json")
    if not N or not N.get("items"):
        sys.exit(f"[略過] news/{day}.json 不存在或沒有新聞")
    B = load(f"brief/{day}.json", {}) or {}
    IX = load("news-cloud-index.json", []) or []
    if not TEST and any(x.get("d") == day and x.get("src") == "muse" for x in IX):
        print(f"{day} 已有手動版（Muse），不覆蓋"); return

    # 速覽選中的重點：網址 → 整理過的說明
    full = {}
    for e in B.get("ev") or []:
        body = "；".join([e.get("t", ""), e.get("k", "")] + (e.get("b") or []))
        for _, u in e.get("src") or []:
            if u:
                full[u] = clean(body)

    # 1. 挑新聞：速覽選中的 → 今天最重要 → 多家報導 → 分數
    it = N["items"]
    rank = sorted(it, key=lambda x: (-(x.get("u") in full), -(1 if x.get("top") else 0), -(x.get("c") or 1), -(x.get("sc") or 0), -x["ts"]))[:MAX_ITEMS]
    lines, src_text = [], []
    for x in rank:
        reps = [x] + [dict(m, ts=x["ts"], _merged=1) for m in (x.get("m") or [])[:MAX_MERGED]]
        for r in reps:
            body = full.get(r.get("u"), "")
            point = body[:220] if body else clean(r.get("t"))
            note = "—" if body and not B.get("tl") else "僅標題"
            if r.get("_merged"):
                note = "同一件事的其他報導" + ("" if body and not B.get("tl") else "；僅標題")
            prec = "估算" if r.get("_merged") else "精確"
            lines.append([site(r), hm(r["ts"]), prec, "新聞", "、".join(x.get("z") or []) or (x.get("y") or "—"), "事實",
                          point, "本站", "—", "—", note, r.get("u") or "—"])
            src_text.append(clean(r.get("t")) + " " + body)
    for x in (N.get("mo") or [])[:MAX_MO]:
        dx = clean(x.get("dx"))[:220]
        lines.append([clean(x.get("src") or "公司公告"), hm(x["ts"]), "精確", "公司公告", x.get("y") or "—", "事實",
                      clean(x["t"]) + ("：" + dx if dx else ""), "公司公告", "—", "是", "—", x.get("u") or "—"])
        src_text.append(clean(x["t"]) + " " + dx)

    head = f"新聞風向雲自動版｜盤前新聞清單 {N.get('at')} 整理、最近 {N.get('h')} 小時｜選入 {len(lines)} 則"
    rows = ["｜".join(head.split("｜"))] + ["｜".join(r) for r in lines]      # 第 1 行是說明，新聞從第 2 行開始
    allsrc = "\n".join(src_text)

    # 2. Gemini 歸組
    listing = "\n".join(f"{i}｜{l[0]}｜{l[1]}｜{l[6][:160]}" for i, l in enumerate(lines, 2))
    brief_one = clean(B.get("one"))
    P = f"""你是台股盤前新聞分析師。下面是今天的新聞清單（編號｜網站｜時間｜內容），請把同一件事的新聞歸成題材，做成「新聞風向雲」的資料。用繁體中文、台灣用語。

規則：
1. 歸成 25～30 個題材。同一件事（不同網站報導、不同角度）放同一個題材，ids 列出所有編號。只收對台股有意義的；單純漲跌播報、喊盤、跟台股無關的可以不收。
2. text：題材名稱，8 個字以內，具體（例：出口管制法案、環球晶漲價、DRAM價格上修），公司寫名稱不寫代號。
3. cat 只能用這 8 個：{"、".join(CATS)}。台灣公司的個別消息放「台股供應鏈」。
4. s：這件事對相關台股族群的方向，只能是 up（偏多）、dn（偏空）、mix（分歧）、neu（中性）。是你的判斷，不是照抄媒體語氣。
5. tw：題材是否牽涉台灣公司、台灣廠區或台股族群（true／false）。
6. sum：一句重點，60 字內，數字只能用清單裡出現過的，不要自己計算。
7. cf：同一題材裡說法不一、數字不同或還沒證實時寫出來，沒有就空字串。
8. concl：結論 2～3 句、120 字內，第一句講今天新聞面最大的事，接著講台股面偏多、偏空的題材。
9. pts：5 點重點摘要，每點 [標題（6 字內）, 內容（90 字內，附數字與出處）]。
10. q：消息性質不是「已發生的事實」的編號，寫 預估、傳聞 或 評論，例如 {{"12":"傳聞"}}。
11. 不預測股價，不給買賣建議。
參考（今天的 AI 盤前速覽一句話）：{brief_one or "無"}

只輸出 JSON：{{"concl":"","pts":[["",""]],"topics":[{{"text":"","cat":"","s":"","tw":true,"ids":[2,3],"sum":"","cf":""}}],"q":{{}}}}

新聞清單：
{listing}"""
    if os.environ.get("NEWS_CLOUD_MOCK"):
        G = json.load(open(os.environ["NEWS_CLOUD_MOCK"], encoding="utf-8"))
    else:
        G = A.ask(P)

    # 3. 檢查與清理
    valid = set(range(2, len(lines) + 2))
    topics, seen = [], set()
    for t in G.get("topics") or []:
        ids = [int(i) for i in t.get("ids") or [] if str(i).isdigit() and int(i) in valid]
        name = clean(t.get("text"))[:12]
        if not ids or not name or name in seen:
            continue
        seen.add(name)
        tsrc = "\n".join(src_text[i - 2] for i in ids)
        summ = keep_backed(clean(t.get("sum")), tsrc) or clean(lines[ids[0] - 2][6])[:60]
        topics.append({"text": name, "cat": t.get("cat") if t.get("cat") in CATS else "新興題材",
                       "s": t.get("s") if t.get("s") in ("up", "dn", "mix", "neu") else "neu",
                       "tw": bool(t.get("tw")), "ids": ids, "sum": summ, "cf": keep_backed(clean(t.get("cf")), tsrc)})
    if len(topics) < 8:
        sys.exit(f"[錯誤] 題材太少（{len(topics)} 個），今天不產生新聞風向雲")
    for k, v in (G.get("q") or {}).items():
        if str(k).isdigit() and int(k) in valid and v in ("預估", "傳聞", "評論"):
            lines[int(k) - 2][5] = v
    rows = [rows[0]] + ["｜".join(r) for r in lines]
    concl = keep_backed(clean(G.get("concl")), allsrc)
    pts = [[clean(a)[:8], keep_backed(clean(b), allsrc)] for a, b in (G.get("pts") or [])[:5] if clean(a)]
    pts = [p for p in pts if p[1]]

    # 4. 產生頁面
    os.makedirs("cloud/news", exist_ok=True)
    tag = "test" if TEST else day
    open(f"cloud/news/{tag}.txt", "w", encoding="utf-8").write("\n".join(rows) + "\n")
    json.dump({"concl": concl, "pts": pts, "topics": topics}, open(f"cloud/news/{tag}.topics.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    out = "cloud/news/test.html" if TEST else f"{day}-news-cloud.html"
    since = dt.datetime.fromtimestamp(max(x["ts"] for x in it), TPE) - dt.timedelta(hours=N.get("h") or 30)
    win = since.strftime("%m/%d %H:%M") + "–" + day[5:].replace("-", "/") + " " + (N.get("at") or "")
    subprocess.run([sys.executable, "scripts/cloud_build.py", "--kind", "news", "--list", f"cloud/news/{tag}.txt", "--topics", f"cloud/news/{tag}.topics.json",
                    "--out", out, "--day", day, "--win", win, "--dump", f"cloud/news/{tag}.words.json"], check=True)
    if TEST:
        print("測試完成：", out); return
    IX = [x for x in IX if x.get("d") != day]
    IX.insert(0, {"d": day, "s": "早", "f": out, "src": "auto"})
    json.dump(IX[:60], open("news-cloud-index.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"完成：{out}，{len(topics)} 個題材")


if __name__ == "__main__":
    main()
