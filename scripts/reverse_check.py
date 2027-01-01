#!/usr/bin/env python3
"""盤面反查（盤後整理的一段，由 digest.py 呼叫）：收盤後先看哪些族群最強，再回頭對照早上的盤前速覽和新聞。
- a 早上沒寫到，卻最強（前 3 名，要上漲且贏加權）　b 寫偏多，也贏加權　c 寫偏多，卻輸加權　x 寫偏空，卻贏加權
- t 前一日加權跌 1.5% 以上時才有：兩天合計仍上漲的族群
- 用領漲股、重挫股的名字搜新聞（Yahoo股市個股 RSS、富途公開搜尋）。只放標題和出處，不推論原因；沒有就寫沒查到。
- rebound() 反彈後的強勢名單（盤前速覽用）、leaders() 盤前新聞要多搜的領漲股；digest/rebound.json 記錄名單之後 5 天的表現
- digest/score.json：每天盤前速覽寫的方向和當天結果，累積之後才看得出哪類消息有用。
單獨測試：python -u scripts/reverse_check.py 2026-12-24（只印結果，不寫檔；加 --no-news 不搜新聞）"""
import datetime as dt, json, os, re, sys, time

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPE = dt.timezone(dt.timedelta(hours=8))
MAXQ = 10                                              # 一次最多搜幾檔
WHY = re.compile(r"訂單|接單|營收|財測|財報|獲利|EPS|毛利|法說|展望|指引|外資|下修|上修|調升|調降|降評|升評|擴產|擴廠|漲價|降價|報價|缺貨|供應|認證|驗證|量產|出貨|合作|結盟|併購|收購|入股|處置|管制|制裁|關稅|庫存|產能|新產品|客戶|設計|需求|題材|公告")
# 台灣新聞不會這樣寫公司：出現就是同名的陸股、港股或中國國企（2027-01-01：東陽 1319 配到「東陽國資入股 ST 華誼」）
CNX = re.compile(r"(?<![A-Za-z])\*?ST(?=[\u4e00-\u9fff])|國資|國企|央企|證監會|滬深|滬市|深市|上交所|深交所|港交所|財聯社|管委會|[縣市區]政府.{0,6}(?:國資|簽約)|重整.{0,8}(?:進展|投資人)")
# 例行公告：是這家公司沒錯，但跟當天漲跌無關
ROUT = re.compile(r"更正公告|設置.{0,8}主管|主管.{0,4}(?:異動|任命)|股利事宜|發放.{0,6}股利|除權|除息|不動產|使用權資產|背書保證|資金貸與|會計師|股東(?:臨時)?會|召開董事會|人事|內部稽核|補充\d+/")
BAD = re.compile(r"復盤|\d+ ?檔.{0,4}概念股|怎麼看|目標價|投顧|還能追|能追嗎|買點|飆股|存股|上車|抄底|分析師|老師|排行|受邀參加|注意交易資訊|盤後定價|買賣超.*名")


def load(p, d=None):
    try:
        return json.load(open(f"{R}/{p}", encoding="utf-8"))
    except Exception:
        return d


def base():
    t = open(f"{R}/chips-data.js", encoding="utf-8").read()
    S = json.JSONDecoder().raw_decode(t[t.index("=") + 1:].lstrip())[0]["S"]
    P, G = load("data/prices.json"), load("groups.json")
    return {"ds": P["dates"], "C": P["c"], "ix": load("data/index.json")["t"], "T": G["themes"],
            "nm": {**{c: re.sub(r"\*$", "", v[0]) for c, v in S.items()}, **{c: v for c, v in (G.get("names") or {}).items()}}}


def short(k):
    return k.split("（")[0]


def written(b, B):
    """早上寫到的：[族群名, 方向, 說法, 成員代號]，以及內文提到的族群"""
    code = {n: c for c, n in B["nm"].items()}
    L = []
    for g in b.get("gr") or []:
        cs = B["T"].get(g["n"]) or [code[s.rstrip("*")] for s in (g.get("s") or "").split("、") if s.rstrip("*") in code]
        L.append([g["n"], g.get("d", ""), g.get("w", ""), cs])
    tx = json.dumps([b.get("ev"), b.get("gr"), b.get("st")], ensure_ascii=False)
    hit = {k for k, cs in B["T"].items() if k in {x[0] for x in L} or sum(B["nm"].get(c, "??") in tx for c in cs) >= 2}
    return L, hit


def calc(day, B):
    ds, C, ix = B["ds"], B["C"], B["ix"]
    b = load(f"brief/{day}.json")
    if day not in ds or day not in ix or not b or not b.get("gr"):
        return None
    i = ds.index(day)
    if i < 2 or ds[i - 1] not in ix or ds[i - 2] not in ix:
        return None

    def r(c, x, y):
        v = C.get(c)
        return (v[y] / v[x] - 1) * 100 if v and v[x] and v[y] else None

    def avg(cs, x, y):
        a = [z for z in (r(c, x, y) for c in cs) if z is not None]
        return sum(a) / len(a) if a else None
    t0, t1 = (ix[day] / ix[ds[i - 1]] - 1) * 100, (ix[ds[i - 1]] / ix[ds[i - 2]] - 1) * 100

    def row(k, cs, w=""):
        s = sorted(((c, r(c, i - 1, i)) for c in cs if r(c, i - 1, i) is not None), key=lambda z: -z[1])
        if not s:
            return None
        s8 = s if len(s) <= 8 else s[:5] + s[-3:]
        return {"k": short(k), "c": round(avg(cs, i - 1, i), 1), "p": round(avg(cs, i - 2, i - 1) or 0, 1), "w": round(avg(cs, i - 2, i) or 0, 1),
                "u": [sum(v > 0 for _, v in s), len(s)], "s": [[c, B["nm"].get(c, c), round(v, 1)] for c, v in s8], **({"m": w} if w else {})}
    L, hit = written(b, B)
    TH = {k: cs for k, cs in B["T"].items() if sum(r(c, i - 1, i) is not None for c in cs) >= 3}
    A = {k: avg(cs, i - 1, i) for k, cs in TH.items()}
    top = sorted(A, key=lambda k: -A[k])[:3]
    o = {"d": day, "i": [round(t0, 1), round(t1, 1)], "a": [row(k, TH[k]) for k in top if k not in hit and A[k] > max(t0, 0)], "b": [], "c": [], "x": []}
    sc = []
    for k, d, w, cs in L:
        v = avg(cs, i - 1, i)
        if v is None:
            continue
        sc.append([k, d, round(v, 1)])
        if d == "偏多":
            o["b" if v > t0 else "c"].append(row(k, cs, w))
        elif d == "偏空" and v > t0:
            o["x"].append(row(k, cs, w))
    if t1 <= -1.5:
        W = {k: avg(cs, i - 2, i) for k, cs in TH.items()}
        o["t"] = [[short(k), round(W[k], 1)] for k in sorted(W, key=lambda k: -W[k]) if W[k] > 0.05][:8]
        o["tn"] = [sum(v > 0.05 for v in W.values()), len(W), round((ix[day] / ix[ds[i - 2]] - 1) * 100, 1)]
    return o, {"i": round(t0, 1), "g": sc, "t": [[short(k), round(A[k], 1), int(k in hit)] for k in top]}


def news(day, prev, todo):
    """todo＝[(代號, 名稱)]；回傳 {代號: 新聞或 None}；整個來源都連不上的不放進去"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import news_collect as N
    t0 = dt.datetime.fromisoformat(prev + "T13:30:00+08:00").timestamp()
    t1 = dt.datetime.fromisoformat(day + "T23:59:59+08:00").timestamp()
    out, st = {}, time.time()
    for j, (c, n) in enumerate(todo, 1):
        L, ok = [], False
        for sfx in ("TW", "TWO"):                      # 上市 .TW、上櫃 .TWO
            a = N.rss(f"https://tw.stock.yahoo.com/rss?s={c}.{sfx}")
            if a is not None:
                ok = True
            if a:
                L += [(x["title"], x["url"], x["ts"], "Yahoo股市") for x in a]
                break
        a = N.get(n)
        if a is not None:
            ok = True
            L += [(N.clean(x.get("title")), x.get("url") or x.get("news_url") or "", N.ts(x.get("publish_time") or x.get("time")), "富途") for x in a]
        S = [z for z in L if z[1].startswith("http") and z[2] and t0 <= z[2] <= t1 and about(c, n, z[0], z[3])]
        S.sort(key=lambda z: (-len(set(WHY.findall(z[0]))), -z[2]))
        if ok:
            out[c] = {"n": n, "t": S[0][0][:90], "u": S[0][1], "o": S[0][3]} if S else None
        el = time.time() - st
        print(f"[反查新聞] {j}/{len(todo)}（{j * 100 // len(todo)}%）{n}：{'有' if S else '沒查到' if ok else '連不上'}　剩約 {el / j * (len(todo) - j):.0f} 秒", flush=True)
        if not out and j >= 2 or el > 420:
            print("[反查新聞] 來源連不上或太慢，先停，其他照常", flush=True); break
        time.sleep(1)
    return out


def about(c, n, t, src=""):
    """這則標題是不是真的在講台股這家公司、而且不是例行公告。富途是用名字搜的，同名的中國公司最多，查得比較嚴"""
    import news_filter as F
    if n not in t or BAD.search(t) or not WHY.search(t) or ("公告" in t[:5] and ROUT.search(t)):
        return False
    tw = re.search(rf"(?<!\d){c}(?!\d)|台股|台廠|台灣|臺灣|上櫃|上市櫃", t)
    if CNX.search(t) or re.search(F.CN1, t) and not tw or re.search(F.CN2, t):
        return False
    return not (src == "富途" and n in F.AMB and not tw)       # 兩個字又容易撞名的，要有股號或「台股」這類字才算


def groups_ret(B):
    """(取某幾天報酬的函式, 可用的族群)：族群報酬＝成員平均，至少 3 檔有價"""
    C = B["C"]

    def r(c, x, y):
        v = C.get(c)
        return (v[y] / v[x] - 1) * 100 if v and v[x] and v[y] else None

    def g(cs, x, y):
        a = [z for z in (r(c, x, y) for c in cs) if z is not None]
        return sum(a) / len(a) if len(a) >= 3 else None
    return r, g


def rebound(B=None, i=None):
    """反彈後的強勢名單：前一日加權跌 1.5% 以上、當天收紅時，兩天合計最強的 3 個族群；條件不符回傳 None。
    預設看最近一個交易日。只列事實，不是買賣訊號。"""
    B = B or base(); ds, ix = B["ds"], B["ix"]; r, g = groups_ret(B)
    i = len(ds) - 1 if i is None else i
    if i < 2 or any(d not in ix for d in ds[i - 2:i + 1]):
        return None
    ch = lambda a, b: (ix[ds[b]] / ix[ds[a]] - 1) * 100
    if ch(i - 2, i - 1) > -1.5 or ch(i - 1, i) <= 0:
        return None
    W = {k: g(cs, i - 2, i) for k, cs in B["T"].items()}
    top = sorted((k for k in W if W[k] is not None), key=lambda k: -W[k])[:3]
    out = []
    for k in top:
        cs = sorted((c for c in B["T"][k] if r(c, i - 2, i) is not None), key=lambda c: -r(c, i - 2, i))[:3]
        out.append({"k": short(k), "w": round(W[k], 1), "p": round(g(B["T"][k], i - 2, i - 1) or 0, 1), "c": round(g(B["T"][k], i - 1, i) or 0, 1),
                    "s": [[B["nm"].get(c, c), round(r(c, i - 2, i), 1)] for c in cs]})
    return {"d": [ds[i - 1], ds[i]], "i": [round(ch(i - 2, i - 1), 1), round(ch(i - 1, i), 1), round(ch(i - 2, i), 1)], "g": out}


def rebound_log():
    """digest/rebound.json：每次反彈名單和之後 5 個交易日的表現（v＝比族群平均多漲幾個百分點，還沒滿 5 天是 null）"""
    B, S = base(), load("digest/rebound.json", {}); r, g = groups_ret(B); n = len(B["ds"])
    for i in range(2, n):
        z = rebound(B, i)
        if not z:
            continue
        o = S.setdefault(z["d"][1], {"g": [x["k"] for x in z["g"]], "v": None})
        if o["v"] is None and i + 5 < n:
            F = {short(k): g(cs, i, i + 5) for k, cs in B["T"].items()}; F = {k: v for k, v in F.items() if v is not None}
            t = [F[k] for k in o["g"] if k in F]
            if t:
                o["v"] = round(sum(t) / len(t) - sum(F.values()) / len(F), 2)
    json.dump(S, open(f"{R}/digest/rebound.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    v = [o["v"] for o in S.values() if o["v"] is not None]
    print(f"反彈名單紀錄 {len(S)} 次，滿 5 天 {len(v)} 次，贏族群平均 {sum(x > 0 for x in v)} 次")


def leaders(hide=()):
    """盤前新聞要多搜的台股：最近一個交易日最強 3 個族群的領漲股各 2 檔，加上反彈名單的第一檔。[(代號, 名稱)]"""
    B = base(); r, g = groups_ret(B); i = len(B["ds"]) - 1
    A = {k: g(cs, i - 1, i) for k, cs in B["T"].items()}
    code = {n: c for c, n in B["nm"].items()}; L = []
    for k in sorted((k for k in A if A[k] is not None), key=lambda k: -A[k])[:3]:
        L += sorted((c for c in B["T"][k] if r(c, i - 1, i) is not None), key=lambda c: -r(c, i - 1, i))[:2]
    L += [code[x["s"][0][0]] for x in (rebound(B) or {"g": []})["g"] if x["s"]]
    return [(c, B["nm"].get(c, c)) for c in dict.fromkeys(L) if not any(w and w.lower() in (c, B["nm"].get(c, "").lower()) for w in hide)][:9]


def reverse_part(day, search=True, old=None):
    """回傳盤面反查；old＝同一天上一次的結果（21:30、22:30 重跑時，這次沒查到就沿用）"""
    B = base()
    z = calc(day, B)
    if not z:
        return None
    o = z[0]
    if search:
        P = [(g, x) for g in o["a"] + o["x"] for x in g["s"][:2]] + [(g, g["s"][-1]) for g in o["c"] if g["s"][-1][2] <= -5]
        todo = list(dict.fromkeys((x[0], x[1]) for _, x in P))[:MAXQ]
        try:
            F = news(day, B["ds"][B["ds"].index(day) - 2], todo)   # 從前兩個交易日收盤後找起，法說隔天才大跌的才找得到
        except Exception as e:
            print("[提醒] 反查新聞失敗：", type(e).__name__, e); F = {}
        K = {x["c"]: x for g in (old or {}).get("a", []) + (old or {}).get("x", []) + (old or {}).get("c", []) for x in g.get("n", []) if about(x["c"], x["n"], x["t"], x.get("o"))}   # 已存的也用現在的規則再看一次
        for g, x in P:
            c = x[0]
            v = F.get(c) or K.get(c)
            if v:
                g.setdefault("n", []).append({"c": c, **{k: v[k] for k in ("n", "t", "u", "o")}} if "c" not in v else v)
            elif c in F:
                g.setdefault("q", []).append(x[1])     # 查過、沒有相關消息
    return o


def score():
    """把有速覽、有收盤價的日子都記進 digest/score.json（舊的不改）"""
    B, S = base(), load("digest/score.json", {})
    for f in sorted(os.listdir(f"{R}/brief")):
        d = f[:-5]
        if re.fullmatch(r"\d{4}-\d\d-\d\d\.json", f) and d not in S:
            z = calc(d, B)
            if z:
                S[d] = z[1]
    json.dump(S, open(f"{R}/digest/score.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    L = [(g[1], g[2] > v["i"]) for v in S.values() for g in v["g"]]
    n = [w for d, w in L if d == "偏多"]
    print(f"盤前速覽紀錄 {len(S)} 天：寫偏多 {len(n)} 次、贏加權 {sum(n)} 次；最強前三 {sum(len(v['t']) for v in S.values())} 個、早上有寫到 {sum(t[2] for v in S.values() for t in v['t'])} 個")
    rebound_log()


if __name__ == "__main__":
    print(json.dumps(reverse_part(sys.argv[1], "--no-news" not in sys.argv), ensure_ascii=False, indent=1))
