#!/usr/bin/env python3
"""族群強弱回測：強族群裡的強勢股，是不是比弱族群裡的強勢股更值得看？

資料：GitHub 快取裡的長期收盤價（.cache/long/px-YYYY-MM.json，由「補長期市場訊號資料」抓的）
     ＋ data/prices.json（近 250 日）；族群成員用 sector-index.js 的 19 個類股（現在名單往回推）。
做法：每隔 H 日（期間不重疊），用過去 60 日漲幅把類股排名，
     看各組股票接下來 H 日的報酬，比全市場中位數多（少）多少。
輸出：sector-test.html（結果頁，不連到首頁）＋ Actions 執行頁的摘要。
"""
import glob, json, os, statistics as st, sys, time

LB = 60                     # 回看天數
HS = (20, 60)               # 往後看幾天
TOPQ = 0.2                  # 強勢股＝族群內過去 60 日漲幅前 20%
OUT = "sector-test.html"


def bar(n, tot, t0, note=""):
    p = n / tot if tot else 1
    el = time.time() - t0
    left = el / n * (tot - n) if n else 0
    eta = f"{int(left // 60)} 分 {int(left % 60)} 秒" if n < tot else "完成"
    print(f"[{'█' * int(p * 20)}{'░' * (20 - int(p * 20))}] {p * 100:5.1f}%  {n}/{tot}  剩約 {eta}  {note}", flush=True)


# ── 1. 讀收盤價 ──
DAY = {}
files = sorted(glob.glob(".cache/long/px-*.json"))
if not files:
    sys.exit("找不到快取的長期收盤價，請先跑「補長期市場訊號資料」")
t0 = time.time()
for i, f in enumerate(files, 1):
    DAY.update(json.load(open(f)))
    if i % 6 == 0 or i == len(files):
        bar(i, len(files), t0, "讀取 " + os.path.basename(f))
if os.path.exists("data/prices.json"):
    P = json.load(open("data/prices.json"))
    for i, d in enumerate(P["dates"]):
        day = {c: a[i] for c, a in P["c"].items() if i < len(a) and a[i]}
        if len(day) > 1000:
            DAY[d] = day
D = sorted(d for d, v in DAY.items() if len(v) > 800)
N = len(D)
print(f"交易日 {N} 天：{D[0]} ～ {D[-1]}", flush=True)
PX = [DAY[d] for d in D]

s = open("sector-index.js", encoding="utf8").read()
SI = json.loads(s[s.index("{"):s.rindex("}") + 1])
GRP = {k: [z[0] for z in g["m"]] for k, g in SI["g"].items() if g.get("t") == "大類"}
print(f"類股 {len(GRP)} 個", flush=True)


def ret(c, a, b):
    x, y = PX[a].get(c), PX[b].get(c)
    if not x or not y or x <= 0:
        return None
    r = y / x - 1
    return r if -0.7 < r < 3 else None      # 排除減資、分割等資料跳動


def mean(a):
    return sum(a) / len(a) if a else None


# ── 2. 回測 ──
NAMES = ["強族群・強勢股", "強族群・全部", "全市場・強勢股", "中段族群・強勢股", "弱族群・強勢股"]
RES = {}
for H in HS:
    steps = list(range(LB, N - H, H))
    rows = []
    t0 = time.time()
    for n, t in enumerate(steps, 1):
        fut, past = {}, {}
        for c in PX[t]:
            f = ret(c, t, t + H)
            p = ret(c, t - LB, t)
            if f is not None and p is not None:
                fut[c], past[c] = f, p
        med = st.median(fut.values())
        g = {k: mean([past[c] for c in cs if c in past]) for k, cs in GRP.items()}
        rk = sorted([k for k in g if g[k] is not None], key=lambda k: -g[k])
        top, mid, bot = rk[:3], rk[3:-3], rk[-3:]

        def pool(ks):
            return [c for k in ks for c in GRP[k] if c in past]

        def strong(cs):
            cs = sorted(set(cs), key=lambda c: -past[c])
            return cs[:max(1, int(len(cs) * TOPQ))]

        def ex(cs):
            return mean([fut[c] - med for c in cs]) * 100 if cs else None

        rows.append({"d": D[t], "top": top, "bot": bot, "v": [
            ex(strong(pool(top))), ex(list(set(pool(top)))), ex(strong(list(past))),
            ex(strong(pool(mid))), ex(strong(pool(bot)))]})
        if n % 5 == 0 or n == len(steps):
            bar(n, len(steps), t0, f"未來 {H} 日・{D[t]}")
    RES[H] = rows


def summ(rows, i):
    v = [r["v"][i] for r in rows if r["v"][i] is not None]
    return mean(v), (sum(x > 0 for x in v) / len(v) if v else None), len(v)


# ── 3. 輸出 ──
def pc(v, b=False):
    if v is None:
        return "—"
    cl = "up" if v > 0 else "dn" if v < 0 else ""
    t = f"{v:+.1f}%"
    return f'<span class="{cl}">{"<b>" + t + "</b>" if b else t}</span>'


md = [f"## 族群強弱回測（{D[0]} ～ {D[-1]}，{N} 個交易日）", ""]
html_sec = []
for H, rows in RES.items():
    years = sorted({r["d"][:4] for r in rows})
    t = ['<table><tr><th>挑法</th><th>平均多賺</th><th>勝率</th>' + "".join(f"<th>{y}</th>" for y in years) + "</tr>"]
    md += [f"### 未來 {H} 日（{len(rows)} 期，期間不重疊）", "", "| 挑法 | 平均多賺 | 勝率 | " + " | ".join(years) + " |",
           "|---|---|---|" + "---|" * len(years)]
    for i, nm in enumerate(NAMES):
        m, w, _ = summ(rows, i)
        ys = [summ([r for r in rows if r["d"].startswith(y)], i)[0] for y in years]
        t.append(f"<tr><td>{nm}</td><td>{pc(m, True)}</td><td>{w:.0%}</td>" + "".join(f"<td>{pc(y)}</td>" for y in ys) + "</tr>")
        md.append(f"| {nm} | {m:+.2f}% | {w:.0%} | " + " | ".join(f"{y:+.1f}%" if y is not None else "—" for y in ys) + " |")
    diff = [r["v"][0] - r["v"][4] for r in rows if r["v"][0] is not None and r["v"][4] is not None]
    dm, dw = mean(diff), sum(x > 0 for x in diff) / len(diff)
    t.append("</table>")
    md += ["", f"**強族群強勢股 − 弱族群強勢股：平均 {dm:+.2f}%，{dw:.0%} 的期間前者較好**", ""]
    recent = "".join(f'<tr><td>{r["d"]}</td><td>{"、".join(x.split("（")[0] for x in r["top"])}</td><td>{pc(r["v"][0])}</td><td>{pc(r["v"][4])}</td></tr>' for r in rows[-8:][::-1])
    html_sec.append(f'''<section><h2>未來 {H} 日 <small>{len(rows)} 期，期間不重疊</small></h2>
<div class="key">強族群裡的強勢股 − 弱族群裡的強勢股：平均 {pc(dm, True)}，<b>{dw:.0%}</b> 的期間前者較好</div>
<div class="tw">{"".join(t)}</div>
<details><summary>最近 8 期明細</summary><div class="tw"><table><tr><th>起點</th><th>當時前 3 強類股</th><th>強族群・強勢股</th><th>弱族群・強勢股</th></tr>{recent}</table></div></details></section>''')

page = f'''<!DOCTYPE html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>族群強弱回測｜觀訊閣</title><meta name="robots" content="noindex">
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;700;900&display=swap" rel="stylesheet">
<style>:root{{--bg:#eef1f8;--pn:#fff;--alt:#f3f5fb;--ln:#dfe4f0;--tx:#141a2e;--mu:#5b6480;--ac:#3b5bfd;--up:#d92d45;--dn:#07875f}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--tx);font:15px/1.7 "Noto Sans TC",sans-serif;font-variant-numeric:tabular-nums}}
main{{max-width:980px;margin:0 auto;padding:18px 14px 40px}}a{{color:var(--ac)}}h1{{font-size:22px;margin:6px 0}}h2{{font-size:18px;margin:0 0 8px}}h2 small{{font-size:12.5px;color:var(--mu);font-weight:400}}
section,.intro{{background:var(--pn);border:1px solid var(--ln);border-radius:16px;padding:16px;margin:14px 0}}.intro{{color:var(--mu);font-size:14px}}
.key{{background:var(--alt);border-radius:10px;padding:8px 12px;margin-bottom:10px}}.tw{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-size:14px;white-space:nowrap}}
th,td{{padding:6px 8px;border-bottom:1px solid var(--ln);text-align:right}}th:first-child,td:first-child{{text-align:left}}th{{color:var(--mu);font-weight:700;font-size:12.5px}}
.up{{color:var(--up)}}.dn{{color:var(--dn)}}details{{margin-top:10px}}summary{{cursor:pointer;color:var(--mu);font-size:13.5px}}footer{{color:var(--mu);font-size:12.5px;text-align:center}}</style></head><body><main>
<a href="sector.html">← 族群指數</a><h1>族群強弱回測</h1>
<div class="intro">{D[0]} ～ {D[-1]}，{N} 個交易日。每一期用<b>過去 {LB} 日漲幅</b>把 {len(GRP)} 個類股排名：前 3 名＝強族群、後 3 名＝弱族群；
「強勢股」＝該組內過去 {LB} 日漲幅前 {int(TOPQ * 100)}% 的個股（等權重）。「多賺」＝這組股票之後的平均報酬減去<b>全市場個股中位數</b>。
族群成員用現在的名單往回推（已下市的不在內），未計交易成本，單檔報酬超過 +300%／−70% 視為資料跳動排除。</div>
{"".join(html_sec)}
<footer>產生時間 {time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() + 8 * 3600))}（台北）・回測結果不代表未來表現，非投資建議<br>觀訊閣・克拉拉 記</footer></main></body></html>'''
open(OUT, "w", encoding="utf8").write(page)
sp = os.environ.get("GITHUB_STEP_SUMMARY")
if sp:
    open(sp, "a", encoding="utf8").write("\n".join(md) + "\n")
print("\n".join(md))
print(f"完成：{OUT}")
