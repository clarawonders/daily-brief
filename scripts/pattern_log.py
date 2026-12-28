#!/usr/bin/env python3
"""型態篩選紀錄：每天把篩選挑出的股票記下來，並追蹤入選後 5 日、20 日、至今的漲跌（和加權指數比）。
條件和 pattern.html／top100.py／weekly_base.py／pattern_day.py 相同，七組：
  h 核心策略・放量轉強、q 核心策略・量縮等待（頁面預設看到的那份：離季線 10% 內、720 日線上、週線漂亮；從 CS0 補算）
  w 週線大底買點區・已轉強、v 週線大底買點區・還沒轉強（各自記，才看得出「已轉強」有沒有比較好）
  x 盤整後站上均線（均線差距 5% 內、近 120 日區間 25% 內、離一年高 8% 內）
  m 均線糾結後站上（均線差距 9% 內）
  l 低基期轉強（成交值前 100 名內）
同一檔連續入選只算一筆；中斷 5 個交易日以內再出現，仍算同一筆。
輸出 pattern-log.js（用 PAGE_PASSWORD 加密，和型態篩選同一組密碼）。第一次執行會往回補。
收盤價沒有還原除權息；除權息當天的下跌會算進去。"""
import json, os, re, sys, base64
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import top100 as T
from longpx import load

OUT = os.environ.get("LOG_FILE", "pattern-log.js")
GAP = 5
WB0 = "2026-09-01"   # 週線大底往回補到這天
CS0 = "2026-09-01"   # 核心策略往回補到這天
STOP = 0.95          # 週線大底的停損線：收盤跌到入選價的 95% 以下
BASE = 60      # 比近 240 日最低收盤價高超過這個 %，算「基期偏高」（只標示，不排除）


def decrypt(path, pwd):
    import gzip
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    s = open(path, encoding="utf-8").read(); e = json.loads(s[s.index("{"):s.rindex("}") + 1]); b = lambda k: base64.b64decode(e[k])
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=b("s"), iterations=e["n"]).derive(pwd.encode())
    x = AESGCM(key).decrypt(b("i"), b("c"), None)
    return json.loads(gzip.decompress(x) if e.get("z") else x)      # 12/23 以前的舊檔沒有壓縮


def day_picks(d, j, C, top, val):
    """某一天的名單。top＝成交值前 100 名代號；val＝{代號: 成交值(億)}，沒有就只看前 100 名"""
    out = {}; P = []
    ts = set(top)
    cand = list(top) + [c for c, v in (val or {}).items() if v >= T.MINVAL and c not in ts and re.fullmatch(r"[1-9]\d{3}", c)]
    for c in cand:
        L = C.get(c)
        if not L or not L[j]:
            continue
        L = L[max(0, j - 249):j + 1]; z = L[-1]
        back = lambda n: (z / L[-1 - n] - 1) * 100 if len(L) > n and L[-1 - n] else None
        hi = max([v for v in L[-240:] if v] or [z]); dd = round((z / hi - 1) * 100, 1); r60, r120, r240 = back(60), back(120), back(240)
        inn = c in ts
        if inn and r240 is not None and r60 is not None:
            P.append((c, round(r240, 1), round(r60, 1), back(5), back(20), dd))
        f = T.ma_feat(L, z)
        if not f or z < T.MINPRICE or r60 is None or r120 is None or (not inn and (f["m240"] is None or len(L) < 245 or not L[-241])):
            continue
        if f["mg"] <= 9 and z > max(f["m20"], f["m60"], f["m120"], f["m240"] or 0) and f["s20"] > 0 and -15 <= round(r120, 1) <= 25 and round(r60, 1) <= 20 and dd >= -40:
            seg = [v for v in L[-120:] if v]; rg = round((max(seg) / min(seg) - 1) * 100, 0)
            out[c] = "x" if f["mg"] <= 5 and rg <= 25 and dd >= -8 else "m"
    q = sorted(p[1] for p in P); mx = q[len(q) // 2] if q else 0
    low = [p[0] for p in P if p[1] <= mx and p[3] is not None and p[4] is not None and round(p[3], 1) > 0 and round(p[4], 1) > 0 and 0 < p[2] <= 30 and p[5] <= -10]
    return {"ma": out, "low": low}


def wbl(x):
    """週線大底存成緊湊字串 "2609+ 1216-"（+ 已轉強、- 還沒轉強）"""
    return [(s[:-1], "w" if s[-1] == "+" else "v") for s in x.get("wb", "").split()]


def csl(x):
    """核心策略存成 "2609h 1216q"（h 放量轉強、q 量縮等待）"""
    return [(s[:-1], s[-1]) for s in x.get("cs", "").split()]


def turnover(TV):
    """每天的成交值（億）：data/hist 有的年份（只讀，不改）＋ data/tv-history.json"""
    import gzip
    out = {}
    try:
        y = json.load(gzip.open(f"data/hist/px-{WB0[:4]}.json.gz", "rt", encoding="utf-8"))
        for i, d in enumerate(y["dates"]):
            if d >= WB0: out[d] = {c: a[i] for c, a in y["v"].items() if a[i]}
    except Exception as e:
        print("[提醒] 沒有長期成交值，週線大底只補得到近幾天：", e)
    out.update(TV); return out


def entries(days, D, C, IX):
    """把每天的名單併成一筆一筆，並算入選後表現"""
    pos = {d: i for i, d in enumerate(D)}; E = []; live = {}
    for d in sorted(days):
        if d not in pos:
            continue
        j = pos[d]
        for c, k in list(days[d].get("ma", {}).items()) + [(c, "l") for c in days[d].get("low", [])] + wbl(days[d]) + csl(days[d]):
            key = (c, k if k in "lwvhq" else "a"); e = live.get(key)
            if e and j - e["_l"] <= GAP:
                e["_l"] = j; e["t"] += 1
            else:
                e = live[key] = {"c": c, "k": k, "d": d, "t": 1, "_j": j, "_l": j}; E.append(e)
    w0 = min((d for d in days if "wb" in days[d]), default="")
    c0 = min((d for d in days if "cs" in days[d]), default="")
    E = [e for e in E if not (e["k"] in "wv" and e["d"] == w0 or e["k"] in "hq" and e["d"] == c0)]      # 紀錄第一天就在名單上的，不知道是哪天進來的，不算
    n = len(D) - 1
    for e in E:
        j = e.pop("_j"); l = e.pop("_l"); L = C[e["c"]]; p = L[j]; e["p"] = p; e["b"] = round((p / min(v for v in L[max(0, j - 239):j + 1] if v) - 1) * 100); e["on"] = int(l == n)
        ix = lambda a: IX.get(D[a])
        def ret(a):
            z = L[a]
            if a == n and not z:
                z = next((v for v in reversed(L[j:n + 1]) if v), None)
            return None if not z else [round((z / p - 1) * 100, 1), None if not ix(a) or not ix(j) else round((z / p - ix(a) / ix(j)) * 100, 1)]
        e["r5"] = ret(j + 5) if j + 5 <= n else None
        e["r20"] = ret(j + 20) if j + 20 <= n else None
        e["now"] = ret(n) if n > j else None
        e["a"] = n - j
        def rs60(t):                         # 到第 t 天為止，近 60 日比加權多漲幾 %（單日超過 10.6% 視為除權息、減資，不計）
            if t < 60 or not ix(t - 60) or not ix(t) or not L[t - 60]: return None
            g = 1.0; v = [x for x in L[t - 60:t + 1] if x]
            for a, b in zip(v, v[1:]): g *= b / a if abs(b / a - 1) <= .106 else 1
            return round((g - ix(t) / ix(t - 60)) * 100, 1)
        if e["on"]: e["rs"] = rs60(n)        # 還在名單上的才需要，給「先看哪些」用今天的數字
        if e["k"] in "wv":
            e["sl"] = next((a for a in range(1, n - j + 1) if L[j + a] and L[j + a] <= p * STOP), 0)   # 第幾天收盤碰到停損，0＝沒有
        if e["k"] in "wvhq":
            m = [IX.get(x) for x in D[max(0, j - 59):j + 1]]; m = [x for x in m if x]
            e["mq"] = int(len(m) >= 54 and ix(j) is not None and ix(j) >= sum(m) / len(m))              # 入選當天大盤在不在季線上
    return sorted(E, key=lambda e: (e["d"], e["k"] != "x", -(e["now"] or [0])[0]), reverse=True)


HOT = 3        # 族群指數近 500 日從低點漲到幾倍以上，算「漲多過的族群」


def theme_states(D, C, G, MK):
    """每個概念股、每一天的狀態 (代碼, 倍數)。G＝{概念股: [代號]}、MK＝{概念股: {日期: 標記}}
      m 主流：近 20 日亮過 ★　h 漲多過：近 500 日高點是之前低點的 HOT 倍以上　t 其他
    回測（2023～2026/12，概念股每 5 日取樣，之後 20 日比加權）：★ 平均 +3.5%、贏 55%；漲多過又從高點跌一成以上、沒 ★ 是 +0.7%、贏 47%，
    沒有比較差，所以 h 只是中性標示，不是警訊。另外試過「漲一倍、跌三成、大盤低點以來仍輸加權」當警訊，之後反而平均贏加權，沒採用。
    概念股名單是現在整理的，成績會偏高。"""
    out = {}; N = len(D)
    for g, cs in G.items():
        cs = [c for c in cs if c in C]
        if len(cs) < 3:
            continue
        lv = [100.0]
        for t in range(1, N):
            r = [C[c][t] / C[c][t - 1] - 1 for c in cs if C[c][t] and C[c][t - 1]]
            r = [max(-.11, min(.11, x)) for x in r if -.7 < x < 3]
            lv.append(lv[-1] * (1 + (sum(r) / len(r) if r else 0)))
        st = [None] * N; mk = MK.get(g, {}); star = [mk.get(d, "0") in "23" for d in D]
        for t in range(250, N):
            w = lv[max(0, t - 500):t + 1]; h = max(range(len(w)), key=w.__getitem__); x = round(w[h] / min(w[:h + 1]), 1)
            st[t] = ("m" if any(star[max(0, t - 19):t + 1]) else "h" if x >= HOT else "t", x)
        out[g] = st
    return out


def tag_of(c, t, BY, ST):
    """一檔股票某天的題材 [狀態, 概念股, 倍數]。屬於多個概念股時，主流優先，其次漲多過。沒有概念股回傳 None（不硬湊大類）"""
    L = [(ST[g][t][0], g, ST[g][t][1]) for g in BY.get(c, []) if g in ST and ST[g][t]]
    return list(min(L, key=lambda x: ("mht".index(x[0]), -x[2]))) if L else None


def add_new(E, today):
    """每筆加上入選當天的新題材 nt；還在名單上的，另記今天的新題材 nn、今天比一年低點高幾 % bn。只用來排序和分組統計，不影響名單"""
    from theme_new import Themes
    D, C = load("2025-06-01"); TN = Themes(D, C); pos = {d: i for i, d in enumerate(D)}; n = len(D) - 1
    if TN.d != today or D[-1] != today:
        print("[提醒] 新題材：主流標記不是", today, "的，這次不標", flush=True); return 0
    for e in E:
        if pos.get(e["d"], 0) >= 240:
            x = TN.new(e["c"], pos[e["d"]])
            if x: e["nt"] = x
        if e.get("on"):
            x = TN.new(e["c"], n)
            if x: e["nn"] = x
            w = [v for v in C[e["c"]][n - 239:] if v]
            if w: e["bn"] = round((w[-1] / min(w) - 1) * 100)
    print("入選當天是新題材：", sum("nt" in e for e in E), "筆", flush=True)
    return 1


def add_themes(E):
    """每筆紀錄加上入選當天的題材 th。只標示、分組統計用，不影響名單"""
    G = json.load(open("groups.json", encoding="utf-8"))["themes"]
    s = open("sector-marks.js", encoding="utf-8").read(); S = json.loads(s[s.index("{"):s.rindex("}") + 1])
    D, C = load("2023-06-01"); BY = {}
    for g, cs in G.items():
        for c in cs: BY.setdefault(c, []).append(g)
    ST = theme_states(D, C, G, {g: dict(zip(S["dates"], a)) for g, a in S["g"].items() if g in G})
    pos = {d: i for i, d in enumerate(D)}
    for e in E:
        th = tag_of(e["c"], pos[e["d"]], BY, ST) if e["d"] in pos else None
        if th: e["th"] = th
        if e.get("on"):                      # 還在名單上的，另外記今天的題材狀態
            tn = tag_of(e["c"], len(D) - 1, BY, ST)
            if tn: e["tn"] = tn
    print("入選當天題材：", {k: sum((e.get("th") or ["n"])[0] == k for e in E) for k in "mhtn"}, "（m 主流、h 漲多過、t 其他、n 沒歸類）", flush=True)


def main():
    pwd = os.environ.get("PAGE_PASSWORD", "")
    if not pwd:
        return print("[提醒] 沒有設定 PAGE_PASSWORD，篩選紀錄不更新")
    TR = T.jsvar(T.TRADE); D, C = load("2025-06-01")
    IX = json.load(open("data/index.json", encoding="utf-8"))["t"]
    H = {x["d"]: x["top"] for x in json.load(open(T.HIST, encoding="utf-8"))["days"]}
    try:
        TV = json.load(open("data/tv-history.json", encoding="utf-8"))
    except Exception:
        TV = {}
    TV[TR["d"]] = {k: x[0] for k, x in TR["v"].items() if x[0]}
    days, names, fs = {}, {}, {}
    if os.path.exists(OUT):
        o = decrypt(OUT, pwd); days, names = o["days"], o["n"]; fs = o.get("fs", {})
    todo = [d for d in sorted(H) if d in D and ("ma" not in days.get(d, {}) or d == TR["d"])]
    print(f"篩選紀錄：已有 {len(days)} 天，這次要算 {len(todo)} 天", flush=True)
    for i, d in enumerate(todo, 1):
        days[d] = {**days.get(d, {}), **day_picks(d, D.index(d), C, H[d], TV.get(d))}
        print(f"[{i}/{len(todo)}] {i * 100 // len(todo)}%  {d}：均線 {len(days[d]['ma'])} 檔、低基期 {len(days[d]['low'])} 檔" + ("" if d in TV else "（只有前 100 名）"), flush=True)
    try:                                    # 週線大底：缺的日子補上，今天的重算
        import weekly_base as W
        TO = turnover(TV); miss = [d for d in sorted(TO) if d >= WB0 and d in D and ("wb" not in days.get(d, {}) or d == TR["d"])]
        if miss:
            D4, C4 = load("2022-06-01"); print(f"週線大底紀錄：這次要算 {len(miss)} 天", flush=True)
            for i, d in enumerate(miss, 1):
                b = W.picks(d, D4, C4, TO[d]); days.setdefault(d, {})["wb"] = " ".join(c + "-+"[u] for c, u in sorted(b.items()))
                if i % 10 == 0 or i == len(miss): print(f"[{i}/{len(miss)}] {i * 100 // len(miss)}%  {d}：買點區 {len(b)} 檔", flush=True)
    except Exception as e:
        print("[提醒] 週線大底紀錄略過：", type(e).__name__, e, flush=True)
    try:                                    # 核心策略：同上
        miss = [d for d in D if d >= CS0 and ("cs" not in days.get(d, {}) or d == TR["d"])]
        if miss:
            import pattern_day as PD
            print(f"核心策略紀錄：這次要算 {len(miss)} 天", flush=True)
            for d, x in PD.core_days(miss).items(): days.setdefault(d, {})["cs"] = x
    except (Exception, SystemExit) as e:
        print("[提醒] 核心策略紀錄略過：", type(e).__name__, e, flush=True)
    names.update({k: x[4] for k, x in TR["v"].items()})
    E = entries(days, D, C, IX); print("各型態筆數：", {k: sum(e["k"] == k for e in E) for k in "hqwvxml"}, flush=True); used = {e["c"] for e in E}
    nt = 0
    try:
        nt = add_new(E, TR["d"])
    except Exception as e:
        print("[提醒] 新題材略過：", type(e).__name__, e, flush=True)
    try:
        add_themes(E)
    except Exception as e:
        print("[提醒] 題材標籤略過：", type(e).__name__, e, flush=True)
    try:                                    # 入選當時最近一季有沒有虧損：第一次看到就記下來，之後不再改
        s = open("funding-data.js", encoding="utf-8").read(); F = json.loads(s[s.index("{"):s.rindex("}") + 1])
    except Exception:
        F = {}
    for e in E:
        k = e["c"] + "|" + e["d"]
        if k not in fs and "ls" in F:
            fs[k] = [F["q"], F["ls"].get(e["c"], 0)]
        if fs.get(k, [0, 0])[1] < 0:
            e["ls"] = fs[k]
    fs = {k: v for k, v in fs.items() if k in {e["c"] + "|" + e["d"] for e in E}}
    print(f"基期偏高 {sum(e['b'] > BASE for e in E)} 筆、入選時最近一季虧損 {sum('ls' in e for e in E)} 筆" + ("" if "ls" in F else "（這次沒有損益資料）"), flush=True)
    body = {"fs": fs, "u": D[-1], "nt": nt, "f": min(d for d in days if "ma" in days[d]), "wf": min((d for d in days if "wb" in days[d]), default=None), "cf": min((d for d in days if "cs" in days[d]), default=None), "full": min(TV), "days": days, "n": {c: names.get(c, c) for c in used}, "e": E}
    open(OUT, "w", encoding="utf-8").write("var PLOG=" + json.dumps(T.encrypt_secret(body, pwd), separators=(",", ":")) + ";\n")
    print(f"完成：{min(days)}～{D[-1]}，共 {len(E)} 筆（已加密）", flush=True)
    return body


if __name__ == "__main__":
    main()
