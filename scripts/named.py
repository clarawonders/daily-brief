#!/usr/bin/env python3
"""速覽點名過的股票。三個用途：
  1 names()：近 N 天盤前速覽寫到的公司（代號 → 哪幾天），給下面 3 的紀錄用。
  2 watch()：龍頭、成交值大、營收爆發的公司。盤前速覽「今天法說會」標這些公司（calendar_build.py 的 w，brief2.html 的 today()），公告和事後結果也用同一份。
  3 直接執行：點名後追蹤的背景紀錄 data/named-log.json（daily-trade.yml 收盤後跑）。只記錄，不顯示在任何頁面（py 2026-12-31 決定）。
紀錄規則（看結果之前先定好，不要事後改；要改就把 RULE 加 1、重新累計）：
  - 名單：速覽「偏多」族群列出的個股，點名當天起算 5 個交易日內。
  - 抗跌 k：加權當天跌 1.5% 以上，個股跌不到 0.2%。
  - 站回 m／h／y：收盤從下往上站回季線（60 日）／半年線（120 日）／年線（240 日），而且離那條線 6% 以內。
  - 同一檔 5 個交易日內只記一次。
  - 結果：之後 5、20 個交易日的漲跌，和同期加權比。對照組 b＝同一天在名單內、但沒有出現訊號的股票，5、20 日贏加權的平均點數和檔數。
事前用較寬的名單（含沒標偏多的）試算 12/14 以來 29 次，5 日贏加權 13 次，沒有優勢，累積約 20 個交易日後（2027 年 2 月初）再和 py 看。收盤價沒有還原除權息。
格式：{"rule":1,"at":日期,"s":[[日期,代號,名稱,原因,收盤,5日%,加權5日%,20日%,加權20日%]…],"b":{日期:[5日平均贏幾點,檔數,20日平均贏幾點,檔數]}}"""
import datetime as dt, glob, json, os, re

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT, RULE, START = "data/named-log.json", 1, "2026-12-14"


def jload(p, d=None):
    try:
        return json.load(open(f"{R}/{p}", encoding="utf-8"))
    except Exception:
        return d


def codes():
    """公司名 → 代號（revenue-trade.js）；世芯-KY 也認「世芯」"""
    try:
        t = open(f"{R}/revenue-trade.js", encoding="utf-8").read()
        V = json.JSONDecoder().raw_decode(t[t.index("=") + 1:].lstrip())[0]["v"]
    except Exception:
        return {}
    M = {}
    for c, v in V.items():
        if re.fullmatch(r"[1-9]\d{3}", c) and len(v) > 4 and v[4]:
            n = str(v[4]).rstrip("*")
            M[n] = c
            M.setdefault(re.sub(r"-KY.*$", "", n), c)
    return M


def briefs(since):
    for f in sorted(glob.glob(f"{R}/brief/20*.json")):
        d = os.path.basename(f)[:10]
        if d >= since:
            yield d, jload(os.path.relpath(f, R), {}) or {}


def split(s):
    return [x for x in (re.sub(r"\s*\d{4}$", "", y.strip()).rstrip("*") for y in re.split(r"[、，,・]", str(s or ""))) if x]


def names(days=20, today=None, up=False):
    """近 days 天速覽寫到的台股：{代號: [日期…]}。up＝只算偏多族群（紀錄用）；否則族群和個股消息都算"""
    today = today or dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()
    M, out = codes(), {}
    for d, b in briefs(str(today - dt.timedelta(days=days))):
        L = [n for g in b.get("gr") or [] if not up or g.get("d") == "偏多" for n in split(g.get("s"))]
        if not up:
            L += [n for x in b.get("st") or [] for n in split(x.get("n"))]
        for n in dict.fromkeys(L):
            if n in M and d not in out.setdefault(M[n], []):
                out[M[n]].append(d)
    return out


def months():
    """近 3 個月每月的營收年增：{代號: [%…]}（data/history.json，官方公布的去年同月增減）"""
    H = jload("data/history.json", {}) or {}
    ms, v = sorted(H, key=lambda m: tuple(map(int, m.split("/"))))[-3:], {}
    for m in ms:
        for c, x in H[m].items():
            if len(x) > 4 and isinstance(x[4], (int, float)):   # 第 5 欄＝去年同月增減
                v.setdefault(c, []).append(x[4])
    return v


CAP, TOPN, TVD = 100, 50, 3                            # 高成長的市值下限（億元）；市值前幾名算龍頭；近 5 天有幾天進成交值前 100 名
HOT, LOW = 50, 30                                      # 高成長：近 3 個月營收年增平均 HOT% 以上，而且每個月都有 LOW% 以上（排除單月暴衝）


def caps():
    """市值（億元）：收盤價 × 股本（千元，面額以 10 元算，面額不同的會有誤差）"""
    try:
        t = open(f"{R}/revenue-trade.js", encoding="utf-8").read()
        V = json.JSONDecoder().raw_decode(t[t.index("=") + 1:].lstrip())[0]["v"]
        Q = jload("data/funding-bs.json", {})["q"]; Q = Q[max(Q)]
    except Exception:
        return {}
    return {c: v[2] * Q[c][1] * 1e-6 for c, v in V.items() if re.fullmatch(r"[1-9]\d{3}", c) and v[2] and Q.get(c) and Q[c][1]}


def watch(m=None):
    """要標出法說會的公司（py 2026-12-31 定）：龍頭（市值前 TOPN 名，不含金融）、成交值大、營收爆發的題材股（不含營建，入帳起伏大）。只因為速覽寫過的不標。
    回傳 {代號: 順序}：1 營收爆發、2 龍頭、3 成交值大（同時符合取前面的），速覽照這個順序排"""
    m = months() if m is None else m
    K = caps(); fin = re.compile(r"28|58|60")
    lead = set(sorted((c for c in K if not fin.match(c)), key=lambda c: -K[c])[:TOPN])
    n = {}
    for d in ((jload("data/top100-history.json", {}) or {}).get("days") or [])[-5:]:
        for c in d.get("top") or []:
            n[c] = n.get(c, 0) + 1
    G = {c for g, v in (jload("groups.json", {}) or {}).get("themes", {}).items() if g != "營建" for c in v}
    hot = {c for c in G if K.get(c, 0) >= CAP and len(m.get(c, [])) == 3 and sum(m[c]) / 3 >= HOT and min(m[c]) >= LOW}
    return {**{c: 3 for c in n if n[c] >= TVD}, **{c: 2 for c in lead}, **{c: 1 for c in hot}}


def main():
    P, T = jload("data/prices.json"), (jload("data/index.json") or {}).get("t") or {}
    if not P or not T:
        print("沒有收盤資料，跳過"); return
    D, C = P["dates"], P["c"]
    inv = {}
    for n, c in codes().items():
        if len(n) > len(inv.get(c, "")):
            inv[c] = n
    first = max(START, D[0])
    span = (dt.date.fromisoformat(D[-1]) - dt.date.fromisoformat(first)).days + 5
    N = names(span, dt.date.fromisoformat(D[-1]), up=True)
    old = jload(OUT, {}) or {}
    keep = old.get("rule") == RULE
    S = {(x[0], x[1]): x for x in old.get("s", [])} if keep else {}
    base = dict(old.get("b") or {}) if keep else {}

    def chg(a, i, k):
        return (a[i + k] / a[i] - 1) * 100 if i + k < len(a) and a[i] and a[i + k] else None

    tw = [T.get(d) for d in D]
    ma = lambda a, i, n: sum(a[i - n + 1:i + 1]) / n if i >= n - 1 and all(a[i - n + 1:i + 1]) else None
    pool, hit, last = {}, set(), {}
    for c, ds in N.items():
        if c in C:
            for d in ds:
                k = next((i for i, x in enumerate(D) if x >= d), None)
                for i in range(k, min(k + 5, len(D))) if k is not None else ():
                    pool.setdefault(i, set()).add(c)
    for i in sorted(pool):
        if i < 1 or not tw[i] or not tw[i - 1] or D[i] < first:
            continue
        m = (tw[i] / tw[i - 1] - 1) * 100
        for c in sorted(pool[i]):
            a = C[c]
            if not a[i] or not a[i - 1]:
                continue
            why = "k" if m <= -1.5 and (a[i] / a[i - 1] - 1) * 100 >= -0.2 else ""
            for n, w in ((60, "m"), (120, "h"), (240, "y")):
                x, y = ma(a, i, n), ma(a, i - 1, n)
                if x and y and a[i] > x and a[i - 1] <= y and a[i] / x < 1.06:
                    why += w
            if not why or i - last.get(c, -9) < 5:
                continue
            last[c] = i; hit.add((i, c))
            r = [None if v is None else round(v, 1) for k in (5, 20) for v in (chg(a, i, k), chg(tw, i, k))]
            S[(D[i], c)] = [D[i], c, inv.get(c, c), why, a[i], *r]
        row = []
        for k in (5, 20):
            v = [x - y for c in pool[i] if (i, c) not in hit and (x := chg(C[c], i, k)) is not None and (y := chg(tw, i, k)) is not None]
            row += [round(sum(v) / len(v), 1) if v else None, len(v)]
        base[D[i]] = row
    L = [S[k] for k in sorted(S)]
    os.makedirs(f"{R}/data", exist_ok=True)
    with open(f"{R}/{OUT}", "w", encoding="utf-8") as f:
        f.write('{"rule":%d,"at":"%s","s":[\n' % (RULE, D[-1]) + ",\n".join(json.dumps(x, ensure_ascii=False) for x in L) + '\n],"b":' + json.dumps(dict(sorted(base.items()))) + "}\n")
    f5 = [x for x in L if x[5] is not None and x[6] is not None]
    print(f"點名追蹤：{len(L)} 次，滿 5 天 {len(f5)} 次，贏加權 {sum(x[5] > x[6] for x in f5)} 次（只記錄，不顯示）")


if __name__ == "__main__":
    main()
