"""回測：漲跌幅分布衍生的廣度指標，對之後 5／20／60 日報酬有沒有參考價值。
輸入 data/breadth-dist.json（先跑 breadth_dist.py）；輸出 data/breadth-backtest.json，並在 log 印出摘要。
報酬兩種：加權指數（tw）、全市場等權（ew，每天所有普通股平均漲跌幅累乘，代表「一般股票」）。
注意：每日資料重疊，五分位的差異只看方向與幅度，不是嚴格統計檢定；事件間隔 20 個交易日才算新事件。
"""
import json, os, sys
import numpy as np
import pandas as pd

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = [5, 20, 60]
GAP = 20

d = json.load(open(f"{R}/data/breadth-dist.json"))
df = pd.DataFrame(d["rows"], columns=d["cols"]).set_index("d")
df["upr"] = df.up / df.n                     # 上漲家數占比
df["ss"] = (df.g5 - df.l5) / df.n            # 強弱差
df["lur"] = df.lu / df.n                     # 近漲停占比
df["adr"] = df.up / (df.up + df.dn)
df["ewi"] = (1 + df.ew / 100).cumprod()
for h in H:
    df[f"tw{h}"] = (df.tw.shift(-h) / df.tw - 1) * 100
    df[f"ew{h}"] = (df.ewi.shift(-h) / df.ewi - 1) * 100

# 平滑與衍生
df["upr10"] = df.upr.rolling(10).mean()
df["ss10"] = df.ss.rolling(10).mean()
df["med10"] = df.med.rolling(10).mean()
df["lur5"] = df.lur.rolling(5).mean()
df["iqr10"] = df.iqr.rolling(10).mean()
df["div60"] = (df.tw / df.tw.shift(60) - df.ewi / df.ewi.shift(60)) * 100   # 加權減等權 60 日報酬（正＝權值股撐盤）
df["adr_ema"] = df.adr.ewm(span=10, adjust=False).mean()

IND = {
    "upr10": "上漲家數占比（10日均）",
    "ss10": "強弱差（10日均）",
    "med10": "漲跌幅中位數（10日均）",
    "lur5": "近漲停占比（5日均）",
    "iqr10": "分布寬度 IQR（10日均）",
    "div60": "加權−等權 60日報酬差",
}


def stats(sub):
    o = {"n": int(len(sub))}
    for h in H:
        for k in ("tw", "ew"):
            s = sub[f"{k}{h}"].dropna()
            o[f"{k}{h}"] = round(float(s.mean()), 2) if len(s) else None
            o[f"{k}{h}_hit"] = round(float((s > 0).mean() * 100)) if len(s) else None
    return o


base = stats(df.dropna(subset=["tw60"]))

quint = {}
for k, name in IND.items():
    s = df[[k] + [f"{a}{h}" for a in ("tw", "ew") for h in H]].dropna(subset=[k])
    q = pd.qcut(s[k], 5, labels=False)
    rows = []
    for i in range(5):
        sub = s[q == i]
        o = stats(sub)
        o["lo"], o["hi"] = round(float(sub[k].min()), 3), round(float(sub[k].max()), 3)
        rows.append(o)
    quint[k] = {"name": name, "q": rows}


def decluster(mask):
    out, last = [], -10**9
    for i, (dt, m) in enumerate(mask.items()):
        if m and i - last >= GAP:
            out.append(dt)
            last = i
    return out


hi120 = df.tw.rolling(120).max()
p20 = df.upr.rolling(20).mean()
p20_q = p20.rolling(250, min_periods=120).quantile(0.2)
lur5_q = df.lur5.rolling(250, min_periods=120).quantile(0.95)
was_low = df.adr_ema.rolling(10).min() < 0.40

EVENTS = {
    "panic": ("恐慌日：上漲家數占比 < 15%", df.upr < 0.15),
    "thrust": ("廣度衝刺：上漲比 10日 EMA 10 天內從 < 40% 升到 > 61.5%", (df.adr_ema > 0.615) & was_low),
    "diverge": ("頂部背離：加權距 120 日高點 2% 內，但上漲占比 20 日均落在過去一年最低 20%", (df.tw >= hi120 * 0.98) & (p20 < p20_q)),
    "hot": ("過熱：近漲停占比 5 日均 創過去一年前 5%", df.lur5 > lur5_q),
    "crash_ss": ("強弱差 ≤ −20%（跌 5% 以上家數遠多於漲 5% 以上）", df.ss <= -0.20),
}
ma240 = df.tw.rolling(240).mean()   # 年線
ev = {}
for k, (name, m) in EVENTS.items():
    dates = decluster(m.fillna(False))
    sub = df.loc[dates]
    o = stats(sub)
    o["name"] = name
    above = sub.tw >= ma240.loc[dates]
    known = ma240.loc[dates].notna()
    o["above"] = stats(sub[above & known])   # 加權在年線上
    o["below"] = stats(sub[~above & known])  # 加權在年線下
    o["dates"] = [{"d": dt, "tw20": None if pd.isna(df.at[dt, "tw20"]) else round(float(df.at[dt, "tw20"]), 1),
                   "ew20": None if pd.isna(df.at[dt, "ew20"]) else round(float(df.at[dt, "ew20"]), 1)} for dt in dates]
    ev[k] = o

out = {"start": df.index[1], "end": df.index[-1], "days": len(df),
       "tw_total": round(float((df.tw.iloc[-1] / df.tw.iloc[0] - 1) * 100), 1),
       "ew_total": round(float((df.ewi.iloc[-1] / df.ewi.iloc[0] - 1) * 100), 1),
       "base": base, "quint": quint, "events": ev}
json.dump(out, open(f"{R}/data/breadth-backtest.json", "w"), ensure_ascii=False, indent=1)

print(f"期間 {out['start']}～{out['end']}（{out['days']} 天）加權 {out['tw_total']}%，等權 {out['ew_total']}%")
print("基準（所有日子）", {k: v for k, v in base.items() if k.endswith('20') or k.endswith('20_hit')})
for k, v in quint.items():
    print(f"\n{v['name']}")
    for i, r in enumerate(v["q"]):
        print(f"  Q{i+1} [{r['lo']:.3f}～{r['hi']:.3f}] n={r['n']:4d}  加權20日 {r['tw20']:6.2f}% 勝率{r['tw20_hit']}%  等權20日 {r['ew20']:6.2f}% 勝率{r['ew20_hit']}%  等權60日 {r['ew60']}")
for k, v in ev.items():
    print(f"\n{v['name']}  n={v['n']}")
    print(f"  加權 5/20/60: {v['tw5']} / {v['tw20']} / {v['tw60']}  勝率20 {v['tw20_hit']}%   等權 5/20/60: {v['ew5']} / {v['ew20']} / {v['ew60']}  勝率20 {v['ew20_hit']}%")
    for lab, s in (("年線上", v["above"]), ("年線下", v["below"])):
        print(f"  {lab} n={s['n']}: 加權 5/20/60 {s['tw5']} / {s['tw20']} / {s['tw60']} 勝率20 {s['tw20_hit']}%  等權 5/20 {s['ew5']} / {s['ew20']}")
    print("  ", ", ".join(f"{x['d']}({x['tw20']})" for x in v["dates"]))
