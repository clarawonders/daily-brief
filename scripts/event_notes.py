#!/usr/bin/env python3
"""事件結果：事件日曆裡剛過的事件（法說會、數據、會議…），找事後的報導，寫一句結果＋最多 3 個連結。
由 news.yml 每天早上在盤前速覽之後執行；calendar_build.py 把結果放進 calendar-auto.js，calendar.html 顯示。
  1 挑：4 天內剛過、還沒有結果的事件（watch.js 已手動寫 res 的、手動補的 man=1 都不動）
  2 找：法說會用 Yahoo 股市的個股 RSS；其他用富途搜尋＋本站盤前新聞。只看事件開始之後的標題
  3 請 Gemini 挑出真的在講「結果」的標題，再只依標題寫一句（2026-12-29 起不讀新聞內文）。數字要在標題找得到，否則只留連結
  龍頭、成交值大、營收爆發的公司（named.py 的 watch()），法說會優先找，結果多記 nm＝順序（1 營收爆發、2 龍頭、3 成交值大），盤前速覽「今天重點」上方會列一行（brief2.html 的 calls()）
  找不到就先空著，隔天再找，過了 4 天就不找了。
輸出：data/event-notes.json {"日期|事件": {"s": 一句結果, "l": [[來源, 標題, 網址]…], "at": 日期, "man": 1＝手動}}"""
import datetime as dt, glob, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calendar_build as B

R, OUT = B.R, "data/event-notes.json"
TPE = dt.timezone(dt.timedelta(hours=8))
DAYS, MAXN, SLEN = 4, 20, 64
SKIP = ("休市", "重大事件", "月營收", "台指期結算")
INVITE = re.compile(r"受邀|參加.{0,14}(舉辦|座談|法說)|將?於?.{0,6}召開.{0,8}(法說|法人說明)|法人說明會相關|注意交易資訊|庫藏股")
QUERY = {"FOMC": ["聯準會 利率決議", "FOMC"], "美國 CPI": ["美國 CPI", "通膨 CPI"], "美國非農": ["美國 非農", "非農就業"]}
DATE = re.compile(r"(?<!\d)(\d{1,2})\s*月\s*(\d{1,2})\s*日")


def start(e):
    h, m = map(int, (e.get("tm") or "00:00").split(":"))
    return dt.datetime.combine(dt.date.fromisoformat(e["d"]), dt.time(h, m), TPE)


def todo(evs, notes, now, first=()):
    """剛過、還沒有結果的事件，新的排前面；要標的公司（first）的法說會最先"""
    out = []
    for e in evs:
        if e.get("p", "d") != "d" or e.get("k") in SKIP or e.get("res"):
            continue
        end = max(start(e), start({"d": e["e"]}) if e.get("e") else start(e))
        n = notes.get(B.eid(e)) or {}
        if start(e) < now and now - end < dt.timedelta(days=DAYS + 1) and not n.get("man") and (not n.get("s") or n.get("at", "") <= e.get("e", "")):
            out.append(e)
    out.sort(key=lambda e: e["d"], reverse=True)
    return sorted(out, key=lambda e: first[e["c0"]] if call(e, first) else 9)[:MAXN]


def call(e, first):
    return e.get("k") == "法說會" and e.get("c0") in first


def local():
    """本站近幾天的盤前新聞（公開部分）"""
    out = []
    for f in sorted(glob.glob(f"{R}/news/20*.json"))[-5:]:
        for x in (B.jload(os.path.relpath(f, R)) or {}).get("items") or []:
            for y in [x] + (x.get("m") or []):
                out.append({"t": y["t"], "u": y["u"], "ts": x["ts"], "src": y.get("src")})
    return out


def search(e, pool):
    import news_collect as N
    L = []
    if e.get("c0"):
        for sfx in ("TW", "TWO"):                         # 上市／上櫃，有一個會有資料
            r = N.rss(f"https://tw.stock.yahoo.com/rss?s={e['c0']}.{sfx}") or []
            L += [{"t": N.clean(x["title"]), "u": x["url"], "ts": x["ts"], "src": "Yahoo股市"} for x in r]
            if r:
                break
        L += [x for x in pool if e["g"].rstrip("*") in x["t"]]
    else:
        base = re.sub(r"（[^）]*）", "", e["t"])
        g0 = e.get("n") or ""
        qs = [f"{g0} 財報", f"{g0} 業績"] if e.get("k") == "美股財報" else [g0, base[:16]] if e.get("k") == "展會" else None
        for q in QUERY.get(e.get("k")) or qs or [base[:16], (e.get("g") or "").split("、")[0]]:
            if q and q not in ("全市場", "美股", "美股大盤", "多族群"):
                L += [{"t": N.clean(x.get("title")), "u": x.get("url", ""), "ts": N.ts(x.get("publish_time")) or 0, "src": "富途"} for x in N.get(q) or []]
                time.sleep(1)
        w = B.words(base + " " + (e.get("g") or ""))
        L += [x for x in pool if len(w & B.words(x["t"])) >= 3]
    return L


def cands(e, L):
    """事件開始後、4 天內、不是「將參加法說會」這種預告；標題相同的只留一則"""
    a = start(e).timestamp(); b = (start({"d": e["e"]}).timestamp() if e.get("e") else a) + (DAYS + 1) * 86400
    out, seen = [], set()
    for x in sorted(L, key=lambda x: x["ts"]):
        k = re.sub(r"[\s\W_]+", "", x["t"])[:24]
        if a <= x["ts"] <= b and str(x["u"]).startswith("https://") and k and k not in seen and not INVITE.search(x["t"]):
            seen.add(k); out.append(x)
    w = B.words(e["t"] + " " + (e.get("g") or ""))
    return sorted(out, key=lambda x: ("法說" not in x["t"], -len(w & B.words(x["t"])), x["ts"]))[:14]


P1 = """下面是幾個剛發生過的事件，每個事件後面列出事後的新聞標題。請挑出標題明確在講「這個事件的結果或內容」的新聞，每個事件最多 3 則，最具體的放前面。
法說會：要是公司在這場法說會講了什麼；只是股價、營收公告、籌碼、別家公司的新聞都不要挑。
數據、會議：要有公布的數字或決議；事前預測不要挑。沒有合適的就給空陣列，不要勉強。
只輸出 JSON：{{"r":[{{"i":事件編號,"n":[新聞編號]}}]}}

{BLK}"""
P2 = """下面每個事件附上事後報導的標題（你沒有看到內文，標題沒寫的不要補）。請各寫一句「結果」，55 字內，繁體中文、台灣用語。
- 只寫標題有的事實，數字照原文，不要計算；寫公司或官方說了什麼、公布了什麼，優先寫展望或最重要的數字。
- 用自己的話寫，不要照抄。不預測股價，不給買賣建議。不要用「會中表示」這種空話，也不要重複事件名稱。
- 標題沒有講到這個事件的結果，s 就給空字串。
只輸出 JSON：{{"r":[{{"i":事件編號,"s":""}}]}}

{BLK}"""


def us_dates(now):
    """美股財報還沒公布日期的，45 天內要到的才找：新聞標題寫明「某月某日公布」才算，寫預計、可能的不算"""
    import news_collect as N
    p = "data/us-earnings.json"; K = B.jload(p, {}) or {}; new = 0
    for n, (_, rx, _, pre) in B.USE.items():
        c = B.us_window(n, now.date())
        if (c - now.date()).days > 45 or any(abs((dt.date.fromisoformat(d) - c).days) <= 14 for d in K.get(n) or []):
            continue
        got = {}
        for q in (f"{n} 財報 日期", f"{n} 公佈 業績 日期"):
            for x in N.get(q) or []:
                t = N.clean(x.get("title"))
                if (N.ts(x.get("publish_time")) or 0) < now.timestamp() - 60 * 86400 or not re.search(rx, t) or not re.search(r"財報|業績|财报|业绩", t) \
                        or not re.search(r"將|定於|宣布|宣佈", t) or re.search(r"預計|預期|或於|可能|有望|料", t):
                    continue
                for m in DATE.findall(t):
                    try:
                        d = min((dt.date(y, int(m[0]), int(m[1])) for y in (c.year - 1, c.year, c.year + 1)), key=lambda d: abs((d - c).days))
                    except ValueError:
                        continue
                    if abs((d - c).days) <= 14 and d > now.date():
                        d += dt.timedelta(days=0 if pre else 1)     # 美股盤後公布 → 台北隔天
                        got[str(d)] = got.get(str(d), 0) + 1
            time.sleep(1)
        if len(got) == 1:                                    # 說法不一致就先不寫
            K.setdefault(n, []).append(next(iter(got))); new += 1
            print(f"   美股財報日期：{n} {K[n][-1]}", flush=True)
    if new:
        json.dump(K, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def ids(v, n):
    return [int(x) for x in v or [] if str(x).isdigit() and 1 <= int(x) <= n]


def run(T, C, ask, V):
    """T 事件、C 每個事件的候選新聞；回傳 {事件: {s, l}}"""
    blk = "\n\n".join(f"事件 {i}：{e['d']} {e['t']}\n" + "\n".join(f"{j}. {V.tw(x['t'])}" for j, x in enumerate(c, 1)) for i, (e, c) in enumerate(zip(T, C), 1) if c)
    pick = {}
    for z in (ask(P1.format(BLK=blk), "挑選事件報導") or {}).get("r") or [] if blk else []:
        for i in ids([z.get("i")], len(T)):
            pick[i] = [C[i - 1][j - 1] for j in dict.fromkeys(ids(z.get("n"), len(C[i - 1])))][:3]
    txt = {}
    for i, L in pick.items():
        if L:
            txt[i] = ["- " + V.tw(x["t"]) for x in L]
    S = {}
    if txt:
        blk = "\n\n".join(f"===== 事件 {i}：{T[i - 1]['d']} {T[i - 1]['t']} =====\n" + "\n".join(v) for i, v in txt.items())
        for z in (ask(P2.format(BLK=blk), "寫事件結果") or {}).get("r") or []:
            for i in ids([z.get("i")], len(T)):
                s, src = V.txt(z.get("s"), 200), " ".join(txt.get(i, []))
                if s and len(s) <= SLEN + 16 and src and V.backed(s, src + " " + V.units(src)) and not V.ADV.search(s):
                    S[i] = s.rstrip("。")
                elif s:
                    print(f"   事件 {i} 這句不採用（數字對不上、太長或有建議字眼），只留連結", flush=True)
    return {B.eid(T[i - 1]): {**({"s": S[i]} if i in S else {}), "l": [[x.get("src") or "新聞", V.tw(x["t"])[:60], x["u"]] for x in L]} for i, L in pick.items() if L}


def main():
    now = dt.datetime.now(TPE)
    os.chdir(R)
    try:
        us_dates(now)
    except Exception as err:
        print(f"美股財報日期沒找到（不影響其他）：{str(err)[:100]}", flush=True)
    notes = B.jload(OUT, {}) or {}
    C = B.jsobj("calendar-auto.js")
    evs = [{**e, "k": C["k"].get(B.eid(e), "其他")} for e in B.watch()] + C["e"]
    have = {B.eid(e) for e in evs}                        # 今天早上才收到的公告，日曆還沒重建，先補進來
    evs += [e for e in B.collect() if e["k"] == "法說會" and e.get("c0") and B.eid(e) not in have and not have.add(B.eid(e))]
    try:
        import named
        first = named.watch()
    except Exception as err:
        print(f"法說會名單讀不到（不影響其他）：{str(err)[:80]}", flush=True); first = {}
    T = todo(evs, notes, now, first)
    print(f"要找結果的事件：{len(T)} 件", flush=True)
    if not T:
        return
    import brief_v2 as V
    pool, L = local(), []
    for i, e in enumerate(T, 1):
        try:
            L.append(cands(e, search(e, pool)))
        except Exception as err:
            print(f"   搜尋失敗：{str(err)[:100]}", flush=True); L.append([])
        print(f"   [{i}/{len(T)}] {e['d']} {e['t'][:30]}：候選 {len(L[-1])} 則", flush=True)
    def ask(p, tag):
        try:
            return V.ask(p, tag)
        except SystemExit as err:                         # Gemini 沒回應：這次不寫，明天再找
            print(f"   {err}", flush=True)
    got = run(T, L, ask, V)
    nm = {B.eid(e): first[e["c0"]] for e in T if call(e, first)}
    for k, v in got.items():
        notes[k] = {**v, "at": now.strftime("%Y-%m-%d"), **({"nm": nm[k]} if k in nm else {})}
        print(f"   ✓ {k}：{v.get('s', '（只有連結）')}", flush=True)
    json.dump(notes, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"完成：這次補了 {len(got)} 件", flush=True)


if __name__ == "__main__":
    main()
