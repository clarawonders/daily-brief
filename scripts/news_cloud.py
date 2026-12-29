#!/usr/bin/env python3
"""新聞風向雲（自動版）：接在盤前新聞清單、盤前速覽後面跑，不需要 Muse。
資料：news/今天.json（標題、合併的同一件事、公司公告內文）＋ brief/今天.json（速覽選中的重點；2026-12-29 起速覽也只看標題）
步驟：
  1 挑出最重要的新聞（速覽選中的、多家報導的、分數高的）和公司公告，整理成逐則清單（格式同 Muse，方便人工重做）
  2 請 Gemini 把同一件事歸成題材，寫結論與 5 點重點、判斷每個題材對台股族群偏多或偏空
  3 檢查數字：結論、重點、題材說明裡的數字都要在清單裡找得到，找不到的句子刪掉
  4 用 scripts/cloud_build.py 產生 日期-news-cloud.html，更新 news-cloud-index.json
清單與題材存在 cloud/news/，之後想用 Muse 資料重做或加上 X 對照，都從這裡開始。
速覽是 NotebookLM 版（brief 的 nb 是 1）時：摘要的事件、個股、風險也放進清單，結論和 5 點重點以摘要為主；清單沒有的事件另外補一則。
  貼上摘要後由 nb-brief.yml 重做（NEWS_CLOUD_HAND=1），標 "src":"hand"，早上的自動版不會再蓋回來。
手動版（news-cloud-index.json 裡標 "src":"muse"）不會被覆蓋。測試：NEWS_CLOUD_TEST=1 → 只產生 cloud/news/test.html"""
import datetime as dt, json, os, re, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brief_auto as A
from story import grams
from brief_v2 import tw

TPE = dt.timezone(dt.timedelta(hours=8))
TEST = os.environ.get("NEWS_CLOUD_TEST") == "1"
HAND = os.environ.get("NEWS_CLOUD_HAND") == "1"
MAX_ITEMS, MAX_MERGED, MAX_MO = 70, 3, 10
FORM = re.compile(r"標的物之名稱|事實發生日|契約種類|董事會決議日期|決議發放股利")      # 公告欄位照抄，不是說明
NOISE = re.compile(r"靈媒|占星|算命|置入廣告|八卦|緋聞|黑幫|商業本票|廠務工程|例行")     # 和股市無關、或例行公告
MAX_TOPICS = 30                              # 題材最多幾個，太多會擠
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
    if h == "gu.qq.com":
        return "騰訊證券"
    return clean((x.get("src") or h or "—").split("・")[0])


def hm(ts):
    return dt.datetime.fromtimestamp(ts, TPE).strftime("%m/%d %H:%M")


def nums(s):
    s = re.sub(r"(?<=\d)[,，](?=\d{3})", "", str(s or ""))
    return [(float(x), len(x.split(".")[1]) if "." in x else 0) for x in re.findall(r"\d+(?:\.\d+)?", s)]


def backed(out, src):
    S = [a for a, _ in nums(src)]
    return all(any(abs(round(b, d) - a) < 1e-9 for b in S) for a, d in nums(out))


def keep_backed(text, src, clause=False):
    """逐句檢查，數字對不上原文的句子拿掉；clause＝再細到逗號，只拿掉有問題的那一小段"""
    ok = []
    for p in re.split(r"(?<=[。；])", text):
        if p.strip() and backed(p, src):
            ok.append(p)
        elif clause and p.strip():
            z = "".join(q for q in re.split(r"(?<=，)", p) if q.strip() and backed(q, src)).strip("，")
            if len(z) >= 8:
                ok.append(z if z[-1] in "。；" else z + "。")
    return "".join(ok).strip()


def big(s):
    """公告寫的是完整數字（1,050,000,000 元），補上換成億、萬的寫法，AI 寫 10.5 億元才對得上"""
    return " ".join(f"{a / k:.4f}".rstrip("0").rstrip(".") for a, _ in nums(s) for k in (1e8, 1e4) if a >= k)


def short(s, n=12):
    """題材名稱太長時，在「與、和」前面截斷，不要切到字中間；英文、數字算半個字"""
    wd = lambda t: sum(.5 if ord(c) < 128 else 1 for c in t)
    if wd(s) <= n:
        return s
    c = [m.start() for m in re.finditer(r"與|、|及|和|／| ", s) if m.start() >= 4 and wd(s[:m.start()]) <= n]
    if c:
        return s[:c[-1]].strip()
    while wd(s) > n:
        s = s[:-1]
    return re.sub(r"(?<=[^A-Za-z])[A-Za-z]{1,2}$", "", s).strip()


def about(name, summ):
    """說明有沒有在講這個詞：中文字有重疊，或英文名稱（OpenAI、HBM4E）有出現"""
    en = re.findall(r"[A-Za-z][A-Za-z0-9.]{2,}", name); z = re.sub(r"\s", "", summ).lower()
    return any(w.lower() in z for w in en) if en else bool(grams(name) & grams(summ)) or len(grams(name)) < 2


def main():
    day = os.environ.get("NB_DAY") or dt.datetime.now(TPE).strftime("%Y-%m-%d")
    N = load(f"news/{day}.json")
    if not N or not N.get("items"):
        sys.exit(f"[略過] news/{day}.json 不存在或沒有新聞")
    B = load("brief/test.json" if TEST and HAND else f"brief/{day}.json", {}) or {}
    nb = bool(B.get("nb"))
    IX = load("news-cloud-index.json", []) or []
    if not TEST and any(x.get("d") == day and x.get("src") == "muse" for x in IX):
        print(f"{day} 已有手動版（Muse），不覆蓋"); return
    if not TEST and not HAND and any(x.get("d") == day and x.get("src") == "hand" for x in IX):
        print(f"{day} 已有 NotebookLM 版，不覆蓋"); return

    # 速覽選中的重點：網址 → 整理過的說明
    full = {}
    for e in B.get("ev") or []:
        body = "；".join([e.get("t", ""), e.get("k", "")] + (e.get("b") or []))
        for _, u in e.get("src") or []:
            if u:
                full[u] = clean(body)
    if nb:
        for x in B.get("st") or []:
            for _, u in x.get("src") or []:
                if u:
                    full.setdefault(u, clean("；".join([x["n"] + "：" + x["t"], x.get("b") or ""])))
    LONG = 420 if nb else 220                    # NotebookLM 版的細節多留一點

    # 1. 挑新聞：速覽選中的 → 今天最重要 → 多家報導 → 分數
    it = N["items"]
    rank = sorted(it, key=lambda x: (-(x.get("u") in full), -(1 if x.get("top") else 0), -(x.get("c") or 1), -(x.get("sc") or 0), -x["ts"]))[:MAX_ITEMS]
    lines, src_text, key = [], [], set()              # key＝你摘要裡 10 件事所在的行號，字會放大
    evu = {u for e in B.get("ev") or [] for _, u in e.get("src") or [] if u} if nb else set()
    for x in rank:
        reps = [x] + [dict(m, ts=x["ts"], _merged=1) for m in (x.get("m") or [])[:MAX_MERGED]]
        for r in reps:
            body = full.get(r.get("u"), "")
            point = body[:LONG] if body else clean(r.get("t"))
            note = "—" if body and not B.get("tl") else "僅標題"
            if r.get("_merged"):
                note = "同一件事的其他報導" + ("" if body and not B.get("tl") else "；僅標題")
            prec = "估算" if r.get("_merged") else "精確"
            lines.append([site(r), hm(r["ts"]), prec, "新聞", "、".join(x.get("z") or []) or (x.get("y") or "—"), "事實",
                          point, "本站", "—", "—", note, r.get("u") or "—"])
            src_text.append(clean(r.get("t")) + " " + body)
            if r.get("u") in evu:
                key.add(len(lines) + 1)
    if nb:                                       # 摘要有、新聞清單沒有連結的，各補一則
        used = {r[11] for r in lines}
        for x in [dict(e, _p="；".join(y for y in [e.get("t"), e.get("k")] + (e.get("b") or []) if y)) for e in B.get("ev") or []] + [dict(e, _p=e["n"] + "：" + e["t"] + "；" + (e.get("b") or "")) for e in B.get("st") or []]:
            if any(u in used for _, u in x.get("src") or []):
                continue
            s0 = (x.get("src") or [["", ""]])[0]; m = re.search(r"(\d{1,2})/(\d{1,2})$", s0[0]); p = clean(x["_p"])
            who = clean(re.sub(r"\s*\d{1,2}/\d{1,2}$", "", s0[0])) or "NotebookLM"      # 摘要有寫原網站就用原網站
            lines.append([who, f"{int(m[1]):02}/{int(m[2]):02}" if m else day[5:].replace("-", "/"), "估算", "新聞",
                          clean(x.get("c")) or "—", "預估" if x.get("c") in ("預估", "法人預估") or re.search(r"FactSet|目標價", p) else "事實", p[:LONG], "本站" if who != "NotebookLM" else "未註明", "—", "—", "NotebookLM 摘要", s0[1] or "—"])
            src_text.append(p)
            if "k" in x:                         # 10 件事才有 k，個股沒有
                key.add(len(lines) + 1)
    # 早上自動版的台股題材（偏多、偏空、分歧），新聞可能沒進這次的清單，補進來
    base = f"cloud/news/auto-{day}" if os.path.exists(f"cloud/news/auto-{day}.topics.json") else f"cloud/news/{day}" if any(x.get("d") == day and x.get("src") == "auto" for x in IX) else ""
    old = []
    if HAND and nb and base:
        try:
            OL = [l.split("｜") for l in open(base + ".txt", encoding="utf-8").read().splitlines()]
        except OSError:
            OL = []
        at = {r[11]: i for i, r in enumerate(lines, 2) if r[11] != "—"}
        for t in (load(base + ".topics.json", {}) or {}).get("topics") or []:
            R = [OL[i - 1] for i in t["ids"] if 0 < i <= len(OL) and len(OL[i - 1]) >= 12 and OL[i - 1][3] != "公司公告"][:3]
            if not (t.get("tw") and t.get("s") != "neu" and R):
                continue
            for r in R:
                if r[11] not in at:
                    lines.append(r[:12]); src_text.append(r[6]); at[r[11]] = len(lines) + 1
            old.append(dict(t, ids=sorted({at[r[11]] for r in R}), _s=" ".join(r[6] for r in R)))
    for x in (N.get("mo") or [])[:MAX_MO]:
        dx = clean(x.get("dx"))[:220]
        lines.append([clean(x.get("src") or "公司公告"), hm(x["ts"]), "精確", "公司公告", x.get("y") or "—", "事實",
                      clean(x["t"]) + ("：" + dx if dx else ""), "公司公告", "—", "是", "—", x.get("u") or "—"])
        src_text.append(clean(x["t"]) + " " + dx + " " + big(dx))

    head = f"新聞風向雲{'NotebookLM 版' if nb else '自動版'}｜盤前新聞清單 {N.get('at')} 整理、最近 {N.get('h')} 小時｜選入 {len(lines)} 則"
    rows = ["｜".join(head.split("｜"))] + ["｜".join(r) for r in lines]      # 第 1 行是說明，新聞從第 2 行開始
    rk = "\n".join(f"- {clean(a)}：{clean(b)}" for a, b in B.get("rk") or []) if nb else ""
    allsrc = "\n".join(src_text + [rk])

    # 2. Gemini 歸組
    listing = "\n".join(f"{i}｜{l[0]}｜{l[1]}｜{l[6][:LONG if nb else 160]}" for i, l in enumerate(lines, 2))
    brief_one = clean(B.get("one"))
    EXTRA = ("\n今天有使用者整理好的重點摘要：清單裡內容較長的就是。concl 和 pts 以這些重點為主，寫出其中的具體數字；它們都要歸進題材。市場風險：\n" + rk) if nb else ""
    P = f"""你是台股盤前新聞分析師。下面是今天的新聞清單（編號｜網站｜時間｜內容），請把同一件事的新聞歸成題材，做成「新聞風向雲」的資料。用繁體中文、台灣用語。

規則：
1. 歸成 25～30 個題材。同一件事（不同網站報導、不同角度）放同一個題材，ids 列出所有編號。只收對台股有意義的；單純漲跌播報、喊盤不收；跟台股無關的（名人軼事、犯罪新聞、廣告、娛樂、國外個別公司的瑣事）一律不收。
   r：和台股的關係，2＝直接影響台灣公司或族群，1＝透過供應鏈或大盤間接影響，0＝幾乎無關。
2. text：題材名稱，8 個字以內，具體（例：出口管制法案、環球晶漲價、DRAM價格上修），公司寫名稱不寫代號。
3. cat 只能用這 8 個：{"、".join(CATS)}。台灣公司的個別消息放「台股供應鏈」。
4. s：這件事對相關台股族群的方向，只能是 up（偏多）、dn（偏空）、mix（分歧）、neu（中性）。是你的判斷，不是照抄媒體語氣。
5. tw：題材是否牽涉台灣公司、台灣廠區或台股族群（true／false）。
6. sum：一句重點，60 字內，數字只能用清單裡出現過的，不要自己計算。
   sum 要講 text 寫的那件事，開頭就點出來。公司公告要說明買什麼、多少錢、做什麼用，不要照抄公告欄位；例行公告（發放股利、一般設備採購）不用收。
7. cf：同一題材裡說法不一、數字不同或還沒證實時寫出來，沒有就空字串。
8. concl：結論 2～3 句、120 字內，第一句講今天新聞面最大的事，接著講台股面偏多、偏空的題材。
9. pts：5 點重點摘要，還沒發生的事標題要寫「將」。每點 [標題（6 字內）, 內容（90 字內，附數字與出處）]。
10. q：消息性質不是「已發生的事實」的編號，寫 預估、傳聞 或 評論，例如 {{"12":"傳聞"}}。
11. 不預測股價，不給買賣建議。
參考（今天的 AI 盤前速覽一句話）：{brief_one or "無"}{EXTRA}

只輸出 JSON：{{"concl":"","pts":[["",""]],"topics":[{{"text":"","cat":"","s":"","tw":true,"ids":[2,3],"r":2,"sum":"","cf":""}}],"q":{{}}}}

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
        name = short(clean(t.get("text")))
        if not ids or not name or name in seen:
            continue
        if not key & set(ids) and (str(t.get("r")) == "0" or NOISE.search(name + clean(t.get("sum")))):      # 你摘要的 10 件事不濾
            print(f"   不放：{name}（和台股無關或例行公告）", flush=True); continue
        seen.add(name)
        tsrc = "\n".join(src_text[i - 2] for i in ids)
        raw = clean(t.get("sum")); summ = keep_backed(raw, tsrc, True)
        en = re.search(r"[A-Za-z]{3}", name)          # 說明被刪過、或詞裡有英文名稱時，才檢查有沒有對題
        if len(summ) < 8 or FORM.search(summ) or ((summ != raw or en) and not about(name, summ)):    # 沒有可用的說明：改用清單裡講這件事的新聞標題；只有公告原文的就不放
            c = [lines[i - 2] for i in ids if lines[i - 2][3] != "公司公告" and about(name, lines[i - 2][6])]
            if not c:
                print(f"   不放：{name}（沒有抓到重點）", flush=True); continue
            summ = tw(re.split(r"；", max(c, key=lambda r: len(grams(name) & grams(r[6])))[6])[0])[:70]
        topics.append({"text": name, "cat": t.get("cat") if t.get("cat") in CATS else "新興題材",
                       "s": t.get("s") if t.get("s") in ("up", "dn", "mix", "neu") else "neu",
                       "tw": bool(t.get("tw")), "ids": ids, **({"key": 1} if key & set(ids) else {}), "sum": summ, "cf": keep_backed(clean(t.get("cf")), tsrc), "_r": 1 if str(t.get("r")) == "1" else 2})
    used, back = {i for t in topics for i in t["ids"]}, 0
    for t in old:                                # 重做時漏掉的早上題材，最多補 4 個
        n = grams(t["text"])
        if back < 4 and not NOISE.search(t["text"] + t["sum"]) and not used & set(t["ids"]) and not any(len(n & grams(x["text"] + x["sum"])) >= max(2, .5 * len(n)) for x in topics):
            topics.append({k: t[k] for k in ("text", "cat", "s", "tw", "ids", "sum", "cf") if k in t}); back += 1
            print(f"   保留早上的題材：{t['text']}", flush=True)
    if len(topics) > MAX_TOPICS:                 # 太多時留：摘要的 10 件事 → 台股 → 關係近的 → 報導多的
        keep = sorted(topics, key=lambda t: (-(t.get("key") or 0), -int(bool(t.get("tw"))), -t.get("_r", 2), -len(t["ids"])))[:MAX_TOPICS]
        print("   題材太多，拿掉：" + "、".join(t["text"] for t in topics if t not in keep), flush=True); topics = [t for t in topics if t in keep]
    for t in topics:
        t.pop("_r", None)
    if len(topics) < 8:
        sys.exit(f"[錯誤] 題材太少（{len(topics)} 個），今天不產生新聞風向雲")
    for k, v in (G.get("q") or {}).items():
        if str(k).isdigit() and int(k) in valid and v in ("預估", "傳聞", "評論"):
            lines[int(k) - 2][5] = v
    rows = [rows[0]] + ["｜".join(r) for r in lines]
    concl = keep_backed(clean(G.get("concl")), allsrc)
    pts = [[clean(a)[:8], keep_backed(clean(b), allsrc)] for a, b in (G.get("pts") or [])[:5] if clean(a)]
    pts = [[re.sub(r"(?<!將)生效$", "將生效", a) if re.search(r"預計|將於|將在|尚未", b) else a, b] for a, b in pts if b]

    # 4. 產生頁面
    os.makedirs("cloud/news", exist_ok=True)
    tag = "test" if TEST else day
    if HAND and not TEST and base == f"cloud/news/{day}":      # 早上的自動版留一份，再貼一次時還用得到
        for e in (".txt", ".topics.json"):
            shutil.copy(base + e, f"cloud/news/auto-{day}{e}")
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
    IX.insert(0, {"d": day, "s": "早", "f": out, "src": "hand" if nb else "auto"})
    json.dump(IX[:60], open("news-cloud-index.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"完成：{out}，{len(topics)} 個題材")


if __name__ == "__main__":
    main()
