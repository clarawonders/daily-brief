#!/usr/bin/env python3
"""訂單能見度：合約負債（流動＋非流動）和存貨，對照營收。給 revenue.html「訂單」分頁和 chips.html 財報卡片用；回測在 orders_bt.py。

來源：FinMind API。TaiwanStockBalanceSheet 每家一次；合約負債曾占資產 1% 以上的公司再抓 TaiwanStockFinancialStatements 的單季營收。
條款：FinMind 不准轉發原始資料，本 repo 公開。所以抓到就除以該公司最新一季總資產再存（所有比率不受影響），
      暫存在 Actions 快取 .cache/orders.json，不進 repo；log 也不印金額。公開資訊觀測站的個別財報網址 robots 不准自動抓，不要改用。
額度：免費版每小時 300 次、註冊會員 600 次（限非商業使用），get() 照這個速度慢慢抓，不要調快，也不要用多個帳號繞過。
進度：每 20 家存一次，中斷或額度用完，下次執行接著抓。HTTP 402（額度用完）每 20 分鐘試一次；403（被擋）馬上停。
更新：公司還沒有「申報期限已過的最新一季」才重抓，所以排程多跑幾次沒關係。
環境變數：FINMIND_TOKEN（可不設）、ORDERS_MIN（最多跑幾分鐘，預設 320）、ORDERS_FILE（本機測試，不連網）"""
import datetime as dt
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT, CACHE = f"{R}/data/orders.json", f"{R}/.cache/orders.json"
API = "https://api.finmindtrade.com/api/v4/data"
START = "2018-01-01"                               # 合約負債科目從 2018 年（IFRS 15）開始
NQ = 13                                            # 頁面留 13 季（3 年）
UP = 1.005                                         # 比前一季多 0.5% 以上才算增加，持平不算
KEEP = 0.5                                         # 約當幾個月營收以上才寫進頁面（原本 5 個族群的公司不受限）
NOW = dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))
TODAY = NOW.date()


class Quota(Exception):
    pass


class Blocked(Exception):
    pass


def jload(p, d=None):
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else d


def dump(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    os.replace(p + ".tmp", p)


def deadline(k):
    """申報期限。k＝'26Q3'"""
    y, q = 2000 + int(k[:2]), int(k[3])
    return {1: dt.date(y, 5, 15), 2: dt.date(y, 8, 14), 3: dt.date(y, 11, 14), 4: dt.date(y + 1, 3, 31)}[q]


def back(k, n=1):
    y, q = int(k[:2]), int(k[3])
    i = y * 4 + q - 1 - n
    return f"{i // 4:02d}Q{i % 4 + 1}"


def due():
    """申報期限已過的最新一季"""
    k = f"{TODAY.year % 100}Q4"
    while deadline(k) >= TODAY:
        k = back(k)
    return k


def meta():
    s = open(f"{R}/revenue-trade.js", encoding="utf-8").read()
    ind = dict(re.findall(r'"(\d{4})":\[[^\]]*"([^"]*)"\]', s))
    s = open(f"{R}/chips-data.js", encoding="utf-8").read()
    return ind, {c: n.rstrip("*") for c, n in re.findall(r'"(\d{4})":\["([^"]+)"', s)}


def codes(ind):
    """回傳 (原本 5 個族群的公司, 全部)。原本的排前面先抓"""
    L, T = jload(f"{R}/data/orders-list.json"), jload(f"{R}/groups.json")["themes"]
    for t in L["themes"]:
        if t not in T:
            print(f"[提醒] groups.json 沒有「{t}」這個族群")
    core = sorted(set(L["extra"] + [c for t in L["themes"] for c in T.get(t, [])]))
    miss = [i for i in L["industries"] if i not in ind.values()]
    if miss:
        print("[提醒] 找不到這些產業：", miss)
    return core, core + sorted(c for c, i in ind.items() if i in L["industries"] and c not in core)


LAST = [0.0]


def get(ds, c):
    import requests
    tk = os.environ.get("FINMIND_TOKEN")
    gap = 6.3 if tk else 12.5                       # 每小時約 570／288 次，留一點餘裕
    time.sleep(max(0, LAST[0] + gap - time.time()))
    LAST[0] = time.time()
    r = requests.get(API, params=dict(dataset=ds, data_id=c, start_date=START), headers={"Authorization": f"Bearer {tk}"} if tk else {}, timeout=(15, 60))
    if r.status_code in (402, 429):
        raise Quota(r.text[:100])
    if r.status_code in (401, 403):
        raise Blocked(f"HTTP {r.status_code} {r.text[:100]}")
    r.raise_for_status()
    return r.json().get("data") or []


qk = lambda d: f"{d[2:4]}Q{(int(d[5:7]) + 2) // 3}"


def parse_bs(rows):
    """{'26Q3': [合約負債, 存貨, 總資產, 總負債]}；同時回傳有沒有用到非流動的合約負債"""
    Q, nc = {}, False
    for x in rows:
        t, v = x["type"], x.get("value")
        if t.endswith("_per") or v is None:
            continue
        q = Q.setdefault(qk(x["date"]), [None] * 4)
        if "ContractLiabilit" in t or str(x.get("origin_name", "")).startswith("合約負債"):
            q[0] = (q[0] or 0) + v
            nc |= bool(v) and ("onCurrent" in t or "oncurrent" in t or "非流動" in str(x.get("origin_name", "")))
        elif t in ("Inventories", "TotalAssets", "Liabilities"):
            q[("Inventories", "TotalAssets", "Liabilities").index(t) + 1] = v
    return {k: q for k, q in Q.items() if q[2]}, nc


def grab(c, fetch):
    """一家公司 → {d 抓的日期, q {季: [合約負債, 存貨, 總資產, 總負債, 營收]}}，全部除以最新一季總資產"""
    Q, nc = parse_bs(fetch("TaiwanStockBalanceSheet", c))
    if not Q:
        return dict(d=TODAY.isoformat(), q={}, nc=0)
    big = any((q[0] or 0) >= q[2] * .01 for q in Q.values())
    rev = {}
    if big:
        rev = {qk(x["date"]): x["value"] for x in fetch("TaiwanStockFinancialStatements", c) if x["type"] == "Revenue" and x.get("value") is not None}
    s = Q[max(Q)][2]
    g = lambda v: None if v is None else float(f"{v / s:.7g}")
    return dict(d=TODAY.isoformat(), nc=int(nc), q={k: [g(v) for v in q] + [g(rev.get(k))] for k, q in Q.items()})


def pct(a, b):
    return round((a / b - 1) * 100, 1) if a is not None and b and b > 0 else None


def feat(Q, k):
    """某一季的訊號欄位：cy 合約負債年增、ry 營收年增、gap 差距、mo 約當幾個月營收、cq 合約負債季增。頁面和回測共用"""
    g = lambda n, i: Q.get(back(k, n), [None] * 5)[i]
    r4 = [g(n, 4) for n in range(4)]
    r4 = sum(r4) if None not in r4 else None
    cy, ry = pct(g(0, 0), g(4, 0)), pct(g(0, 4), g(4, 4))
    return dict(cq=pct(g(0, 0), g(1, 0)), cy=cy, ry=ry, gap=round(cy - ry, 1) if None not in (cy, ry) else None,
                mo=round(g(0, 0) / r4 * 12, 2) if g(0, 0) is not None and r4 and r4 > 0 else None)


def page(c, Q, fin):
    if not Q or not Q[max(Q)][0]:
        return None
    k = max(Q)
    qs = [x for x in (back(k, n) for n in range(NQ - 1, -1, -1)) if x in Q]
    col = lambda i: [Q[x][i] for x in qs]
    cl, last, f = col(0), Q[k], feat(Q, k)

    def idx(a):
        b = next((x for x in a if x and x > 0), None)
        return [round(x / b * 100) if x is not None and b else None for x in a]
    n = 0
    while n < len(cl) - 1 and cl[-1 - n] is not None and cl[-2 - n] is not None and cl[-1 - n] > cl[-2 - n] * UP:
        n += 1
    b = ((fin or {}).get("s", {}).get(c) or {}).get("b")
    dr = last[3] / last[2] * 100 if last[3] is not None else None
    return dict(q=k, qs=qs, c=idx(cl), v=idx(col(1)), r=idx(col(4)), cy=f["cy"], ry=f["ry"], mo=None if f["mo"] is None else round(f["mo"], 1),
                cq=pct(cl[-1], cl[-2]) if len(cl) > 1 else None, up=n, vy=pct(last[1], Q.get(back(k, 4), [None] * 5)[1]), vs=round((last[1] or 0) / last[2] * 100, 1),
                ck=None if not b or b[0] != k or b[1] is None or dr is None else int(abs(b[1] - dr) < .3))


def collect(L, name, fetch, limit):
    C = jload(CACHE, {})
    want = due()
    # 最新一季已到手就不重抓；還沒有的，同一天不重複抓
    todo = [c for c in L if c not in C or (max(C[c]["q"], default="") < want and C[c]["d"] != TODAY.isoformat())]
    print(f"名單 {len(L)} 家，要抓 {len(todo)} 家（最新一季 {want}）", flush=True)
    t0, spent, bad = time.time(), 0.0, []
    for i, c in enumerate(todo, 1):
        tries = 0
        while True:
            if time.time() - t0 > limit * 60:
                print("[暫停] 時間到，進度已存，再按一次 Run workflow 會接著抓", flush=True)
                dump(CACHE, C)
                return C, bad, len(todo) - i + 1
            s = time.time()
            try:
                C[c] = grab(c, fetch)
                msg = "" if C[c]["q"] else "沒有資料"
            except Quota as e:
                tries += 1
                dump(CACHE, C)
                if tries > 6:
                    print(f"[暫停] 額度一直沒恢復：{e}。進度已存，晚點再按一次", flush=True)
                    return C, bad, len(todo) - i + 1
                print(f"[等待] 額度用完，20 分鐘後再試（第 {tries} 次）", flush=True)
                time.sleep(1200)
                continue
            except Blocked as e:
                print(f"[停止] 被擋：{e}。進度已存，隔天再試", flush=True)
                dump(CACHE, C)
                return C, bad, len(todo) - i + 1
            except Exception as e:
                bad.append(c)
                msg = f"失敗 {type(e).__name__}: {str(e)[:60]}"
                if len(bad) >= 25 and len(bad) > i * .5:
                    print("[停止] 失敗太多，先不要再抓", flush=True)
                    dump(CACHE, C)
                    return C, bad, len(todo) - i + 1
            break
        spent += time.time() - s
        if i % 20 == 0:
            dump(CACHE, C)
        if msg or i % 10 == 0 or i == len(todo):
            print(f"[{'█' * round(i / len(todo) * 20):░<20}] {i}/{len(todo)} {i / len(todo):4.0%} 剩約 {spent / i * (len(todo) - i) / 60:.0f} 分｜{c} {name.get(c, '')} {msg}", flush=True)
    dump(CACHE, C)
    return C, bad, 0


def main():
    ind, name = meta()
    core, L = codes(ind)
    fetch = get
    if os.environ.get("ORDERS_FILE"):
        F = jload(os.environ["ORDERS_FILE"])
        L, fetch = [c for c in L if c in F], lambda ds, c: F[c].get(ds, [])
    C, bad, left = collect(L, name, fetch, float(os.environ.get("ORDERS_MIN", 320)))
    S = {}
    for c in L:
        v = page(c, C.get(c, {}).get("q"), jload(f"{R}/fin/{c[:2]}.json"))
        if v and (c in core or (v["mo"] or 0) >= KEEP):
            S[c] = {"n": name.get(c, c), "i": ind.get(c, ""), **v}
    old = (jload(OUT) or {}).get("s", {})
    for c, v in old.items():                        # 這次還沒抓到的沿用舊的
        if c not in C and c in L:
            S.setdefault(c, v)
    if not S:
        sys.exit("一家都沒有，不動舊檔")
    if S != old:
        dump(OUT, {"d": TODAY.isoformat(), "s": S})
    ck = [v["ck"] for v in S.values()]
    print(f"OK 已有資料 {sum(c in C for c in L)}/{len(L)} 家，還沒抓 {left} 家，失敗 {len(bad)} 家 {' '.join(bad[:20])}")
    print(f"   頁面列 {len(S)} 家，1 個月營收以上 {sum((v['mo'] or 0) >= 1 for v in S.values())} 家；負債比一致 {ck.count(1)}、不一致 {ck.count(0)}、無對照 {ck.count(None)}；"
          f"有非流動合約負債 {sum(C[c].get('nc', 0) for c in L if c in C)} 家")
    if os.environ.get("GITHUB_OUTPUT"):
        open(os.environ["GITHUB_OUTPUT"], "a").write(f"done={int(left == 0)}\n")


if __name__ == "__main__":
    main()
