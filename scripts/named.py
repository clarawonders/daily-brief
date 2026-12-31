#!/usr/bin/env python3
"""速覽點名過的股票。兩個用途：
  1 names()：近 N 天盤前速覽寫到的公司（代號 → 哪幾天）。news_mops.py 用來多收這些公司的法說會公告，event_notes.py 用來標記要放進速覽的法說會。
  2 直接執行：點名後追蹤的背景紀錄 data/named-log.json（daily-trade.yml 收盤後跑）。只記錄，不顯示在任何頁面（py 2026-12-31 決定）。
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
