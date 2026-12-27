#!/usr/bin/env python3
"""主流「中途最多跌多少」回測。手動跑：python -u scripts/dd_bt.py（只讀 data/hist、data/ohl、groups.json，不改任何檔案、不影響畫面）。
標準在看到結果之前就訂好，不要看完結果再改。

選出：主題族群當天收盤達主流標準（平均漲幅贏加權 2 點、6 成以上成員上漲、成員合計成交 20 億以上），同一族群要隔 10 個交易日以上沒達標，才算新的一次。收盤價買進，成員等權重。
中途跌幅：之後每天用各成員「當天最低價」平均，離買進價最低到幾 %（各檔最低不同時發生，會比實際略深）；沒跌破＝0。
波段主流：20 日後贏主題族群中位數 8 點以上（和 lead.py 相同）。
要回答：
  一、描述：20 天漲 10% 以上的，中途跌過多深？波段主流和其他差多少？（跌幅和結果同一段時間，只能描述，不能當訊號）
  二、能不能提早分辨：只看前 3 天的中途跌幅，看第 4～20 天贏族群中位數幾點。
     通過＝「前 3 天沒跌破 3%」比「跌破 3%」好，2018～2021、2022～2026 兩段都要成立，而且只看「3 天後還是賺的」也要兩段都成立（不然看漲跌就夠了）。
限制：族群用現在的名單往回推，會偏樂觀；只有 2018、2020、2022、2024～2026 年有最低價；漲跌超過 11% 當成除權息、減資不計。
結果（2026-12-27，1,112 次）：
  一、20 天漲 10% 以上的，中途最低中位數 −1.6%，只有 18% 跌過 5%、1% 跌過 15%；波段主流 −2.2%，其他 −6.2%。
  二、照標準兩段都成立，但差距只有 0.5 點，按月重抽的 95% 範圍 −0.8～+1.9，也可能是運氣；跌破 6% 的沒有更差，逐年 3 年好、3 年差。
     不當訊號、不放上畫面。"""
import gzip, json, os, time
from statistics import mean, median

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
gz = lambda p: json.load(gzip.open(p, "rt", encoding="utf-8"))
themes = {k: v for k, v in json.load(open(f"{R}/groups.json", encoding="utf-8"))["themes"].items() if len(v) >= 3}
codes = sorted({c for v in themes.values() for c in v})
YS = range(2017, 2027)
t0, GAP = time.time(), set()
D, C, V, L = [], {c: [] for c in codes}, {c: [] for c in codes}, {c: [] for c in codes}
for i, y in enumerate(YS, 1):
    J = gz(f"{R}/data/hist/px-{y}.json.gz"); p = f"{R}/data/ohl/ohl-{y}.json.gz"
    O = gz(p) if os.path.exists(p) else {"dates": [], "l": {}}
    ix = {d: j for j, d in enumerate(O["dates"])}
    for c in codes:
        for X, a in ((C, J["c"].get(c) or []), (V, J["v"].get(c) or [])):
            X[c] += [(a[j] if j < len(a) else None) or None for j in range(len(J["dates"]))]
        a = O["l"].get(c) or []
        L[c] += [(a[ix[d]] if d in ix and ix[d] < len(a) else None) or None for d in J["dates"]]
    D += J["dates"]
    GAP |= {d for d in J["dates"] if ix and d not in ix}   # 有最低價的年份裡，少數漏掉的日子（如 2026/11/30）用收盤代替
    print(f"[{'█' * (i * 20 // len(YS)):<20}] {i}/{len(YS)} 讀取 {y}　{time.time() - t0:.0f} 秒", flush=True)
N = len(D)
TW = json.load(open(f"{R}/data/hist/index.json", encoding="utf-8"))
TW = {d: z[0] for d, z in TW.items()}               # [加權, 櫃買]
r = {c: [None] + [(C[c][t] / C[c][t - 1] - 1) * 100 if C[c][t] and C[c][t - 1] and abs(C[c][t] / C[c][t - 1] - 1) <= .11 else None for t in range(1, N)] for c in codes}
A, last = {}, {}                                     # A＝還原後累積指數
for c in codes:
    x, a = 1.0, []
    for t in range(N):
        x *= 1 + (r[c][t] or 0) / 100; a.append(x)
    A[c] = a


def gain(v, t, u):                                   # t 收盤買到 u 收盤，成員等權重
    w = [(A[c][u] / A[c][t] - 1) * 100 for c in v if C[c][t] and C[c][u]]
    return mean(w) if len(w) >= 3 else None


def dip(v, t, u):                                    # (盤中最低, 收盤最低)
    lo = cl = 0.0
    v = [c for c in v if C[c][t]]
    for j in range(t + 1, u + 1):
        w, q = [], []
        for c in v:
            z = A[c][j] / A[c][t]
            q.append(z)
            w.append(z if D[j] in GAP else z * min(1, L[c][j] / C[c][j]) if L[c][j] and C[c][j] else None)
        if sum(z is not None for z in w) < len(v) * .8:
            return None
        lo = min(lo, (mean(z if z is not None else y for z, y in zip(w, q)) - 1) * 100)
        cl = min(cl, (mean(q) - 1) * 100)
    return lo, cl


E = []
for t in range(1, N - 20):
    a, b = TW.get(D[t]), TW.get(D[t - 1])
    if D[t] < "2018" or not a or not b:
        continue
    tw, med = (a / b - 1) * 100, None
    for k, v in themes.items():
        w = [r[c][t] for c in v if r[c][t] is not None]
        if len(w) < 3 or sum(V[c][t] or 0 for c in v) < 20 or mean(w) - tw < 2 or sum(z > 0 for z in w) / len(w) < .6 or mean(w) <= 0:
            continue
        seen, last[k] = last.get(k, -99), t
        if t - seen <= 10:
            continue
        d3, d20 = dip(v, t, t + 3), dip(v, t, t + 20)
        g3, g20, g = gain(v, t, t + 3), gain(v, t, t + 20), gain(v, t + 3, t + 20)
        if not d3 or not d20 or None in (g3, g20, g):
            continue
        if med is None:
            med = [median(z for z in (gain(q, x, t + 20) for q in themes.values()) if z is not None) for x in (t, t + 3)]
        E.append({"d": D[t], "k": k, "g3": g3, "g20": g20, "x20": g20 - med[0], "xl": g - med[1], "d3": d3[0], "d20": d20[0], "c20": d20[1], "c3": d3[1]})

pc = lambda a: f"{mean(a) * 100:.0f}%" if a else "－"
f = lambda a: f"{mean(a):+.1f}" if a else "－"
print(f"\n共 {len(E)} 次，{E[0]['d']}～{E[-1]['d']}")
for nm, S in (("全部", E), ("2018～2021", [e for e in E if e["d"] < "2022"]), ("2022～2026", [e for e in E if e["d"] >= "2022"])):
    print(f"\n== {nm}　{len(S)} 次")
    for n, q in (("20 天漲 10% 以上", [e for e in S if e["g20"] >= 10]), ("波段主流", [e for e in S if e["x20"] >= 8]), ("其他", [e for e in S if e["x20"] < 8])):
        if q:
            z = sorted(e["d20"] for e in q)
            print(f"  {n:<9}{len(q):>5} 次　中途最低 中位數 {median(z):.1f}（只看收盤 {median(e['c20'] for e in q):.1f}）　跌過 5%：{pc([x <= -5 for x in z])}　10%：{pc([x <= -10 for x in z])}　15%：{pc([x <= -15 for x in z])}")
    for n, q in (("前 3 天", S), ("3 天後還賺", [e for e in S if e["g3"] > 0])):
        for m, z in (("沒跌破 3%", [e for e in q if e["d3"] > -3]), ("跌破 3%", [e for e in q if e["d3"] <= -3]), ("　跌破 6%", [e for e in q if e["d3"] <= -6])):
            print(f"  {n}・{m:<7}{len(z):>5} 次　第 4～20 天贏中位數 平均 {f([e['xl'] for e in z])}、中位 {median([e['xl'] for e in z]) if z else 0:+.1f}　贏的比例 {pc([e['xl'] > 0 for e in z])}　走成波段 {pc([e['x20'] >= 8 for e in z])}")
print("\n逐年（前 3 天沒跌破 3% 減跌破 3%，第 4～20 天贏中位數平均的差）")
for y in sorted({e["d"][:4] for e in E}):
    a, b = [[e["xl"] for e in E if e["d"][:4] == y and (e["d3"] > -3) == s] for s in (True, False)]
    print(f"  {y}：{mean(a) - mean(b):+.1f}（{len(a)}、{len(b)} 次）" if a and b else f"  {y}：不足")
if os.environ.get("DD_OUT"):
    json.dump(E, open(os.environ["DD_OUT"], "w"))
