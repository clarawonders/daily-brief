#!/usr/bin/env python3
"""訂單能見度：合約負債（流動＋非流動）和存貨，對照營收。給 revenue.html「訂單」分頁和 chips.html 財報卡片用。

來源：FinMind API 的 TaiwanStockBalanceSheet（一家一次請求就有所有季）；營收用 fin/<前兩碼>.json（fin.py 產生）。
注意：FinMind 條款不准轉發原始資料，本 repo 是公開的，所以只存算出來的比率和指數（最舊一季＝100），不存、也不在 log 印原始金額。
      公開資訊觀測站的個別財報網址（t164sb01）robots 不准自動抓，不要改用它。
核對：用 FinMind 的負債比和 fin/ 裡證交所／櫃買開放資料的負債比比對，差 0.3 個百分點以上標 ck=0。
執行：python -u scripts/orders.py        只抓 data/orders-list.json 的 trial
      ORDERS_ALL=1 python -u scripts/orders.py    抓全部
      ORDERS_FILE=x.json  本機測試，{代號: FinMind 的 data 陣列}，不連網
可另設 FINMIND_TOKEN（GitHub Secret）；沒有也能跑。抓失敗的公司沿用上次的結果。"""
import datetime as dt
import json
import os
import re
import sys
import time

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{R}/data/orders.json"
API = "https://api.finmindtrade.com/api/v4/data"
NQ = 13                                            # 最多留 13 季（3 年）
UP = 1.005                                         # 比前一季多 0.5% 以上才算增加，持平不算
TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()


class Stop(Exception):
    """額度用完或被擋：整批停下來，不要一直重試"""


def jload(p, d=None):
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else d


def codes():
    L = jload(f"{R}/data/orders-list.json")
    if os.environ.get("ORDERS_ALL") != "1":
        return L["trial"]
    T = jload(f"{R}/groups.json")["themes"]
    for t in L["themes"]:
        if t not in T:
            print(f"[提醒] groups.json 沒有「{t}」這個族群")
    return sorted(set(L["trial"] + L["extra"] + [c for t in L["themes"] for c in T.get(t, [])]))


def names():
    s = open(f"{R}/chips-data.js", encoding="utf-8").read()
    return {c: n.rstrip("*") for c, n in re.findall(r'"(\d{4})":\["([^"]+)"', s)}


def fetch(c):
    import requests
    tk = os.environ.get("FINMIND_TOKEN")
    r = requests.get(API, params=dict(dataset="TaiwanStockBalanceSheet", data_id=c, start_date=f"{TODAY.year - 4}-06-01"),
                     headers={"Authorization": f"Bearer {tk}"} if tk else {}, timeout=(15, 60))
    if r.status_code in (401, 402, 403, 429):
        raise Stop(f"HTTP {r.status_code}：{r.text[:120]}")
    r.raise_for_status()
    return r.json().get("data") or []


def parse(rows):
    """{'26Q3': {cl, inv, ta, tl}}。合約負債把流動、非流動加起來；整季都沒有這一欄就是 None"""
    Q = {}
    for x in rows:
        t, d = x["type"], x["date"]
        if t.endswith("_per") or x.get("value") is None:
            continue
        k = f"{d[2:4]}Q{(int(d[5:7]) + 2) // 3}"
        q = Q.setdefault(k, dict(cl=None, inv=None, ta=None, tl=None))
        if "ContractLiabilit" in t or str(x.get("origin_name", "")).startswith("合約負債"):
            q["cl"] = (q["cl"] or 0) + x["value"]
        elif t == "Inventories":
            q["inv"] = x["value"]
        elif t == "TotalAssets":
            q["ta"] = x["value"]
        elif t == "Liabilities":
            q["tl"] = x["value"]
    return Q


def qseq(k, n):
    y, q = int(k[:2]), int(k[3])
    o = []
    for _ in range(n):
        o.append(f"{y}Q{q}")
        y, q = (y, q - 1) if q > 1 else (y - 1, 4)
    return o[::-1]


def calc(c, Q, fin):
    ks = [k for k, v in Q.items() if v["ta"]]
    if not ks:
        return None, "沒有資料"
    qs = [k for k in qseq(max(ks), NQ) if k in Q]
    if Q[qs[-1]]["cl"] in (None, 0):
        return None, "最新一季沒有合約負債"
    f = fin["s"].get(c) if fin else None
    rv = dict(zip(fin["q"], f["r"])) if f else {}
    cl, inv, rev = [Q[k]["cl"] for k in qs], [Q[k]["inv"] for k in qs], [rv.get(k) for k in qs]
    yoy = lambda a, i=-1: round((a[i] / a[i - 4] - 1) * 100, 1) if len(a) >= 4 - i and a[i] is not None and a[i - 4] and a[i - 4] > 0 else None

    def idx(a):
        b = next((x for x in a if x and x > 0), None)
        return [round(x / b * 100) if x is not None and b else None for x in a]
    n = 0
    while n < len(cl) - 1 and cl[-1 - n] is not None and cl[-2 - n] is not None and cl[-1 - n] > cl[-2 - n] * UP:
        n += 1
    r4 = rev[-4:]
    r4 = sum(r4) * 1e8 if len(r4) == 4 and None not in r4 else None
    last = Q[qs[-1]]
    dr = round(last["tl"] / last["ta"] * 100, 1) if last["tl"] is not None else None
    b = f.get("b") if f else None
    return dict(q=qs[-1], qs=qs, c=idx(cl), v=idx(inv), r=idx(rev),
                cy=yoy(cl), cq=round((cl[-1] / cl[-2] - 1) * 100, 1) if len(cl) > 1 and cl[-2] else None, up=n,
                vy=yoy(inv), vs=round((last["inv"] or 0) / last["ta"] * 100, 1), ry=yoy(rev),
                mo=round(cl[-1] / r4 * 12, 1) if r4 else None,
                ck=None if not b or b[0] != qs[-1] or dr is None else int(abs(b[1] - dr) < .3)), None


def main():
    L, N = codes(), names()
    local = jload(os.environ["ORDERS_FILE"]) if os.environ.get("ORDERS_FILE") else None
    old = (jload(OUT) or {}).get("s", {})
    S, skip, bad, t0 = {}, [], [], time.time()
    print(f"共 {len(L)} 家，一家一次請求", flush=True)
    for i, c in enumerate(L, 1):
        try:
            rows = local[c] if local else fetch(c)
            fin = jload(f"{R}/fin/{c[:2]}.json")
            v, why = calc(c, parse(rows), fin)
            if v:
                S[c] = {"n": N.get(c, c), **v}
                msg = f"{v['q']} 連增 {v['up']} 季，核對{'一致' if v['ck'] else '不一致' if v['ck'] == 0 else '沒有對照資料'}"
            else:
                skip.append(c)
                msg = "略過：" + why
        except Stop as e:
            print(f"[停止] {e}。已抓到的照存，其餘沿用上次的", flush=True)
            bad += L[i - 1:]
            break
        except Exception as e:
            bad.append(c)
            msg = f"失敗：{type(e).__name__}: {str(e)[:80]}"
        el = time.time() - t0
        print(f"[{'█' * round(i / len(L) * 20):░<20}] {i}/{len(L)} {i / len(L):4.0%} 剩約 {el / i * (len(L) - i):.0f} 秒｜{c} {N.get(c, '')} {msg}", flush=True)
        if not local:
            time.sleep(2)
    for c in bad:
        if c in old:
            S[c] = old[c]
    if not S:
        sys.exit("一家都沒抓到，不動舊檔")
    if os.environ.get("ORDERS_ALL") != "1":          # 試抓只更新那幾家，不要洗掉全部名單的結果
        S = {**old, **S}
    json.dump({"d": TODAY.isoformat(), "s": S}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    ng = [c for c, v in S.items() if v["ck"] == 0]
    print(f"OK {len(S)} 家；沒有合約負債 {len(skip)} 家 {' '.join(skip)}；失敗 {len(bad)} 家 {' '.join(bad)}；負債比對不上 {len(ng)} 家 {' '.join(ng)}")


if __name__ == "__main__":
    main()
