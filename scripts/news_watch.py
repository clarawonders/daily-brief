#!/usr/bin/env python3
"""盤前新聞「追蹤的字」：把文字雲、X 風向雲、速覽裡新冒出來又連續出現的題材詞，拿去連續搜尋，找出新聞裡新出現的台股公司。

為什麼：PQC 12/4 就進了文字雲，但「網通」從沒進榜；要拿 PQC 去搜尋，才會連到合勤控、普萊德（12/7）和智邦、中磊、啟碁（12/12）。
怎麼挑字：近 NEW 天內才第一次出現、LOOK 天內至少 2 天上榜；扣掉輝達、台積電這類天天都在的，最多 MAX 個；最後一次上榜後再追 KEEP 天。
狀態存在 news/watch-words.json（跟著 news 資料夾一起提交）。要固定追或不要追哪個字：data/news-keywords.json 的 watch.pin／watch.mute。
公司是新聞標題或摘要裡直接寫到的，不是推論；出現不代表會漲。
試跑：python scripts/news_watch.py --replay（用現有存檔從頭模擬一遍，只印出結果）"""
import datetime as dt, glob, json, os, re, sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FP = f"{R}/news/watch-words.json"
NEW, LOOK, KEEP, MAX = 10, 5, 14, 8
# 同一件事的不同寫法；第一個是顯示用的名稱，全部都會拿去搜尋和比對
SAME = [["PQC", "後量子", "抗量子", "量子抗性"], ["CPO", "共同封裝"], ["矽光子", "矽光"], ["磷化銦", "InP"], ["玻璃基板", "TGV"], ["低軌衛星", "星鏈", "Starlink"], ["人形機器人", "Optimus"], ["液冷", "水冷"]]
# 天天都在或太籠統，追了不會有新發現
STOP = r"輝達|NVIDIA|英偉達|台積電|TSMC|OpenAI|Anthropic|ANT$|Meta|Google|Alphabet|微軟|MSFT|蘋果|Apple|亞馬遜|AWS|特斯拉|TSLA|Tesla|SpaceX|鴻海|博通|AVGO|AMD|美光|Micron|MU$|三星|Samsung|海力士|hynix|英特爾|Intel|甲骨文|Oracle|高通|聯發科|ASML|Marvell|MRVL|Broadcom|馬斯克|Musk|川普|Trump|黃仁勳|聯準會|美聯儲|Fed|FOMC|CPI|PCE|GDP|ETF|IPO|EPS|ADR|CEO|CFO|DOJ|SEC|VIX|WTI|USD|NASDAQ|Nasdaq|那斯達克|費半|費城|道瓊|標普|台股|美股|日股|韓股|加權|櫃買|比特幣|以色列|美中|中國|美國|台灣|日本|韓國|歐盟|白宮|國會|聽證|證詞|法說|財報|營收|獲利|指引|目標價|財測|人工智慧|伺服器|半導體|晶片|記憶體|資料中心|供應鏈|概念股|資本支出|出口管制|10-Q|GPU|CPU|TPU|LLM|API|App|DRAM|NAND|HBM|SSD|HDD|PCB|ASIC|CoWoS|Rubin|Vera|Blackwell|GPT|Grok|Gemini|Claude|Muse|DeepSeek|xAI|NEWS|THE|AND|FOR|NEW|LTD|INC|與台|無關|股價|漲|跌|創高|新高|恐慌|拋售|疑慮|風險|成長|下修|上修|需求|市場|產業|公司|投資|分析|觀點|討論|競爭|爭議|融資|增資|併購|收購|合作|擴產|訂單|出貨|報價|價格|供給|產能|董事|訴訟|調查|升息|降息|利率|關稅|停火|海峽|總統|司法部|主管|執行長|用戶|平台|軟體$|模型|代理|應用$|安全$|新創|第\d|\d月|\d季|魏哲家|蘇姿丰|晶圓代工|先進封裝|先進製程|奈米|交期|長約|審查|合規|合併|終止|分歧|供電|供不|延遲|延後|停產|停工|認證|量產|上市|處置|禁令|制裁|法案|政策|計畫|聲明|傳聞|Teter|日月光|TrendForce|集邦|NSA|CXMT|YMTC|NVL|Trainium|華為|SLT$|AIDC|^AI|DSX|CSP|TW"
# 三個字以上的中文詞才追；兩個字的只收這些產業詞
OK2 = {"網通", "資安", "軍工", "重電", "核電", "儲能", "銅箔", "載板", "液冷", "機器", "光纖", "封測", "矽光", "航太", "無人"}
G2 = {"機器", "無人"}


def jload(p, d=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def topics():
    """{日期: [題材詞]}：所有文字雲頁面、X 熱詞、速覽標題"""
    T = {}
    add = lambda d, w: w and T.setdefault(d, []).append(re.sub(r"\s+", " ", w).strip())
    for f in glob.glob(f"{R}/2???-??-??-*.html"):
        b = os.path.basename(f)
        if not re.search(r"cloud|-x\.html", b):
            continue
        t = open(f, encoding="utf-8", errors="ignore").read()
        m = re.search(r"const DATA = (\[)", t)
        if m:
            try:
                for x in json.JSONDecoder().raw_decode(t[m.start(1):])[0]:
                    add(b[:10], x.get("text"))
                continue
            except Exception:
                pass
        for w, _ in re.findall(r'"?(?:text|t|w|k)"?\s*:\s*"([^"]{2,24})"[^{}]*?"?(?:weight|w|v|s)"?\s*:\s*(\d+)', t):
            add(b[:10], w)
    for f in glob.glob(f"{R}/xhot/2???-??-??-*.json"):
        for x in (jload(f, {}) or {}).get("d", []):
            add(os.path.basename(f)[:10], x.get("t"))
    for f in glob.glob(f"{R}/cloud/news/2???-??-??*.topics.json"):
        for x in (jload(f, {}) or {}).get("topics", []):
            add(os.path.basename(f)[:10], x.get("text"))
    for f in glob.glob(f"{R}/brief/2???-??-??.json"):
        for x in (jload(f, {}) or {}).get("ev", []):
            add(os.path.basename(f)[:10], x.get("c")); add(os.path.basename(f)[:10], x.get("t"))
    return T


_CO = None


def company():
    """上市櫃公司名稱（三個字以上，加上族群裡兩個字的）"""
    global _CO
    if _CO is None:
        try:
            sys.path.insert(0, f"{R}/scripts")
            import news_filter as F
            fl = F.Filter(); _CO = fl.tw | fl.tw2
        except Exception:
            _CO = set()
    return _CO


def tokens(w):
    """題材詞拆出候選字：只取完整的詞（用斜線、括號、空白隔開的一段），不切碎片，避免湊出沒有意義的字"""
    out = set()
    for g in SAME:
        if any(a.lower() in w.lower() for a in g):
            out.add(g[0])
            for a in g:
                w = re.sub(re.escape(a) + r"(加密|密碼學?|計算|電腦)?", " ", w, flags=re.I)
    w = re.sub(r"(概念股?|題材|族群|防禦|商機|需求|市場|產業|缺貨|漲價|報價|大漲|爆發|升級|短缺|吃緊|展望|材料|設備|業績|轉單|外溢|擴產|續漲|疑慮|供應.*|供電.*|供給.*)", " ", w)
    for a in re.findall(r"(?<![A-Za-z])[A-Z][A-Za-z]*[A-Z0-9][A-Za-z0-9.\-]*", w):      # CPO、InP、SOFC 這種縮寫；一般英文單字不收
        if len(a) >= 3:
            out.add(a)
    for t in re.findall(r"[\u4e00-\u9fff]{2,6}(?![\u4e00-\u9fff])", re.sub(r"[A-Za-z0-9.%\-+−]+", " ", w)):
        if re.search(r"(?<![\u4e00-\u9fff])" + t, w) and (len(t) >= 3 or t in OK2):
            out.add(t)
    out = {'核電' if t.startswith('核電') else t for t in out}
    return {t for t in out if not re.search(STOP, t) and not re.fullmatch(r"[A-Z]?\d+[A-Z]?", t)}


def names(R0=R):
    """公司名 → 代號；沿用新聞篩選的名單（兩個字的只收族群裡的）"""
    ok = company(); n = {}
    try:
        t = open(f"{R}/chips-data.js", encoding="utf-8").read()
        S = json.JSONDecoder().raw_decode(t[t.index("=") + 1:].lstrip())[0]["S"]
        for c, v in S.items():
            k = re.sub(r"[-*].*$", "", v[0])
            if k in ok and re.fullmatch(r"[1-9]\d{3}", c):
                n[k] = c
        for c, k in (jload(f"{R}/groups.json", {}).get("names") or {}).items():
            k = re.sub(r"[-*].*$", "", k)
            if k in ok:
                n.setdefault(k, c)
    except Exception:
        pass
    if "啟碁" in n:
        n["啓碁"] = n["啟碁"]
    for k in ("台積電", "鴻海", "聯發科", "台達電"):        # 什麼新聞都會提到，列出來沒有意義
        n.pop(k, None)
    return n


def old_theme(codes):
    """舊題材：一年內漲到 3 倍以上，又從高點跌 30% 以上"""
    P = (jload(f"{R}/data/prices.json", {}) or {}).get("c", {}); out = set()
    for c in codes:
        a = [x for x in P.get(c, []) if x]
        if len(a) > 60:
            j = max(range(len(a)), key=a.__getitem__)
            if a[j] / min(a[:j + 1]) >= 3 and a[-1] / a[j] <= .7:
                out.add(c)
    return out


def pick(T, day, st, cfg):
    """每天重排：近 LOOK 天上榜天數多、名次前面的優先，最多 MAX 個。只用 day 以前（含）的題材"""
    ago = lambda n: (dt.date.fromisoformat(day) - dt.timedelta(days=n)).isoformat()
    ds = sorted(d for d in T if d <= day)
    W = st.setdefault("w", {})
    if len(ds) < 3:
        return []
    rank = {}                                                # {字: {日期: 0～1，越大越前面}}
    for d in ds:
        L = T[d]
        for i, x in enumerate(L):
            for w in tokens(x):
                r = rank.setdefault(w, {}); r[d] = max(r.get(d, 0), 1 - (i % 60) / 60)
    for w, r in rank.items():                                # 別的題材詞裡提到也算上榜（PQC資安、加密與後量子）
        for d in ds:
            if d not in r and any(a.lower() in x.lower() for x in T[d] for a in alias(w)):
                r[d] = .3
    mute, pin = cfg.get("mute", []), cfg.get("pin", [])
    co = company()
    rank = {w: r for w, r in rank.items() if not any(n in w for n in co)}      # 公司名不當題材追
    # 新＝第一次上榜在追蹤開始之後，而且從第一次到現在不超過 NEW 天才能入選；入選後只要還在上榜就一直追
    sc = {}
    for w, r in rank.items():
        f, last = min(r), max(r); near = [r[d] for d in r if d > ago(LOOK)]
        if w in mute or f <= ds[0]:
            continue
        if w in W and not W[w].get("off"):
            if last > ago(KEEP):
                sc[w] = .5 + sum(near) + len(near)
        elif f > ago(NEW) and len(near) >= 2:
            sc[w] = sum(near) + len(near)
    best = []
    for w in sorted(sc, key=lambda w: (-sc[w], min(rank[w]))):
        if not any(w in u or u in w for u in best):
            best.append(w)
    on = list(dict.fromkeys([w for w in pin if w not in mute] + best))[:max(MAX, len(pin))]
    for w in W:
        if w not in on and not W[w].get("off"):
            W[w]["off"] = day
    for w in on:
        r = rank.get(w, {day: 1}); v = W.setdefault(w, {"co": {}}); v.pop("off", None)
        v["first"], v["last"] = min(v.get("first", min(r)), min(r)), max(r)
    return on


def alias(w):
    return next((g for g in SAME if g[0] == w), [w])


def words(day):
    """今天要搜尋的字：[(顯示名稱, [搜尋用的寫法])]。失敗就回空的，不影響新聞清單"""
    try:
        cfg = (jload(f"{R}/data/news-keywords.json", {}) or {}).get("watch", {})
        st = jload(FP, {}) or {}
        T = topics()
        if not st.get("w"):                                  # 第一次執行：從最早的存檔補跑到昨天，還在熱的題材才不會漏
            for d in sorted(x for x in T if x < day):
                pick(T, d, st, cfg)
        on = pick(T, day, st, cfg)
        st["d"] = day
        return st, [(w, alias(w)[:2]) for w in on]
    except Exception as e:
        print(f"追蹤的字失敗（不影響新聞）：{type(e).__name__} {e}", flush=True)
        return {}, []


def match(day, st, W, items, focus=()):
    """items＝篩選前的新聞（t 標題、de 摘要、u 連結、src）。回傳今天有新公司的字，並把公司記進狀態"""
    N = names(); rx = re.compile("|".join(sorted(map(re.escape, N), key=len, reverse=True))) if N else None
    out, new = [], set()
    for w, _ in W:
        v = st["w"][w]; co = v["co"]; al = alias(w); hit = {}; n = 0
        for x in items:
            t = f"{x.get('t', '')} {x.get('o', '')} {x.get('de', '')}"
            if not any(a.lower() in t.lower() for a in al):
                continue
            n += 1
            fs = {N[k] for k in rx.findall(t)} if rx else set()
            if len(fs) > 12:                                  # 一篇列十幾家的多半是盤勢總覽，不算
                continue
            for k in rx.findall(t) if rx else []:
                if any(f and f in (k, N[k]) for f in focus):   # 重點追蹤的個股不公開
                    continue
                hit.setdefault(N[k], (k.replace("啓", "啟"), x.get("t", ""), x.get("u", ""), x.get("src") or "富途"))
        fresh = {c: h for c, h in hit.items() if co.get(c, day) == day}
        for c in fresh:
            co[c] = day
        if fresh:
            new |= set(fresh)
            out.append({"w": w, "f": v["first"], "k": n, "n": [[c, h[0], h[1], h[2], h[3]] for c, h in fresh.items()], "b": len([1 for d in co.values() if d < day])})
    O = old_theme(new)
    for x in out:
        for r in x["n"]:
            r.append(1 if r[0] in O else 0)
        x["n"].sort(key=lambda r: r[5]); x["n"] = x["n"][:8]
    out.sort(key=lambda x: (-len([1 for r in x["n"] if not r[5]]), x["f"]))
    done, res = set(), []
    for x in out:                                             # 同一家公司只列在第一個字底下
        x["n"] = [r for r in x["n"] if r[0] not in done]
        done |= {r[0] for r in x["n"]}
        if x["n"]:
            res.append(x)
    return res


def save(st):
    os.makedirs(f"{R}/news", exist_ok=True)
    W = st.get("w", {})
    for w in sorted((w for w in W if W[w].get("off")), key=lambda w: W[w]["off"])[:-60]:
        W.pop(w)
    json.dump(st, open(FP, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    T, st = topics(), {}
    ds = sorted(T); d = dt.date.fromisoformat(ds[0]); end = dt.date.fromisoformat(ds[-1])
    while d <= end:
        k = d.isoformat(); b = set(w for w, v in st.get("w", {}).items() if not v.get("off")); on = pick(T, k, st, {})
        print(k, len(T.get(k, [])), "詞｜新加入", [w for w in on if w not in b], "｜停止", [w for w in b if w not in on], "｜共", len(on)); d += dt.timedelta(days=1)
    print("現在追：", on)
