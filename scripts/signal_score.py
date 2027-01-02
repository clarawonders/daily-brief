#!/usr/bin/env python3
"""訊號成績單 → signal-score.js（sector.html 最下面「訊號成績單」展開時才讀）。每天排在 update_sector_marks.py 後面跑。

只做概念股（主題），兩種訊號：
  ★ 新主流：sector-marks.js 的大★（前 60 個交易日都沒亮過）
  △ 轉強觀察：sector-marks.js 的 w，前 20 個交易日都沒亮過才算新的一次
規則（版本 VER）：
  ・訊號隔天收盤起算，看 5、10、20、60 個交易日後；族群＝成員等權、單檔單日 ±11%，和族群指數同一種算法，沒有還原除權息
  ・比兩個對象：加權指數、同一段時間所有概念股族群的中位數（都是相減，單位是百分點）
  ・記錄後不改：成員名單在記錄當天固定；某個天期算出來後就不再重算。改規則要把 VER 加一，只影響新紀錄
  ・第一次執行會把 sector-marks.js 裡已有的訊號補進來，標成「事後回推」（名單是補的那天的，成績會偏高）；之後的才是「當天記錄」
欄位 rows[]：
  s 訊號, d 日期, k 族群, v 規則版本, l 1＝當天記錄 0＝事後回推
  n 成員數, h 當天創一年新高檔數, r 近 20 日漲幅%, b 1＝加權在季線上, m 成員代號
  o 結果 {"5": [族群漲跌%, 贏加權, 贏同類中位數]…}, x 起算後 20 日內收盤最多跌多少%（沒跌破＝0）
  t 只有 △：幾個交易日後亮 ★；0＝20 個交易日內沒亮；沒有這欄＝還在等
"""
import json, os, sys
from statistics import median
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from longpx import load, R

OUT = f"{R}/signal-score.js"
VER, HZ, GAP, WIN, MINW = 1, (5, 10, 20, 60), 20, 250, 200


def js(f):
    s = open(f"{R}/{f}", encoding="utf8").read()
    return json.JSONDecoder().raw_decode(s[s.index("{"):])[0]


D, C = load()
N, AT = len(D), {d: i for i, d in enumerate(D)}
SI, SM = js("sector-index.js"), js("sector-marks.js")
IDX = {d: v[0] for d, v in json.load(open(f"{R}/data/hist/index.json", encoding="utf8")).items() if v[0]}
IDX.update({d: v for d, v in json.load(open(f"{R}/data/index.json", encoding="utf8"))["t"].items() if v})
TW = [IDX.get(d) for d in D]
GRP = {k: [z[0] for z in SI["g"][k]["m"] if z[0] in C] for k in SM["g"] if k in SI["g"] and SI["g"][k].get("t") == "主題"}

old = js("signal-score.js") if os.path.exists(OUT) else None
ROWS = old["rows"] if old else []
UPTO = old["upto"] if old else ""


def rr(c, t):
    a = C.get(c)
    if not a or not a[t - 1] or not a[t]:
        return None
    r = a[t] / a[t - 1] - 1
    return max(-.11, min(.11, r)) if -.7 < r < 3 else None


def path(ms, s, e):
    """成員等權指數，從第 s 天收盤＝1 走到第 e 天"""
    o = [1.0]
    for t in range(s + 1, e + 1):
        x = [r for r in (rr(c, t) for c in ms) if r is not None]
        o.append(o[-1] * (1 + (sum(x) / len(x) if x else 0)))
    return o


def newhigh(c, t):
    w = [x for x in C[c][max(0, t - WIN + 1):t + 1] if x]
    return bool(C[c][t]) and len(w) >= MINW and C[c][t] >= max(w)


# 1. 新訊號：只看上次記到的日期之後
DT, W0 = SM["dates"], SM["w0"]
seen, add = {(r["s"], r["d"], r["k"]) for r in ROWS}, 0
for i, d in enumerate(DT):
    if d <= UPTO or d not in AT:
        continue
    t = AT[d]
    for k, ms in GRP.items():
        hit = []
        if SM["g"][k][i] == "3":
            hit.append("★")
        w, j = SM["w"].get(k, ""), i - W0
        if 0 <= j < len(w) and w[j] == "1" and "1" not in w[max(0, j - GAP):j]:
            hit.append("△")
        for s in hit:
            if (s, d, k) in seen:
                continue
            q = [x for x in TW[t - 59:t + 1] if x]
            ROWS.append({"s": s, "d": d, "k": k, "v": VER, "l": int(bool(old)), "n": len(ms), "h": sum(newhigh(c, t) for c in ms),
                         "r": round((path(ms, t - 20, t)[-1] - 1) * 100, 1), "b": int(TW[t] >= sum(q) / len(q)) if TW[t] and q else None,
                         "m": " ".join(ms), "o": {}})
            add += 1

# 2. 補結果：已經有的不動
PEER, fill = {}, 0


def peers(s, e):
    if (s, e) not in PEER:
        PEER[s, e] = median((path(ms, s, e)[-1] - 1) * 100 for ms in GRP.values())
    return PEER[s, e]


for r in ROWS:
    if r["d"] not in AT:
        continue
    t = AT[r["d"]]; s, ms = t + 1, r["m"].split()
    for h in HZ:
        e = s + h
        if str(h) in r["o"] or e >= N or not TW[s] or not TW[e]:
            continue
        p = path(ms, s, e); g = (p[-1] - 1) * 100
        r["o"][str(h)] = [round(g, 1), round(g - (TW[e] / TW[s] - 1) * 100, 1), round(g - peers(s, e), 1)]
        if h == 20:
            r["x"] = round((min(p) - 1) * 100, 1)
        fill += 1
    if r["s"] == "△" and "t" not in r and r["d"] in DT and r["k"] in SM["g"]:
        i = DT.index(r["d"]); f = SM["g"][r["k"]][i + 1:i + 1 + GAP]
        j = next((n for n, c in enumerate(f) if c in "23"), None)
        if j is not None:
            r["t"] = j + 1
        elif len(f) == GAP:
            r["t"] = 0

ROWS.sort(key=lambda r: (r["d"], r["s"], r["k"]))
out = {"upto": DT[-1], "live": old["live"] if old else DT[-1], "ver": VER, "rows": ROWS}
txt = ("/* 訊號成績單：由 scripts/signal_score.py 產生，記錄後不改，不要手改或刪除（刪掉會全部變回「事後回推」） */\nwindow.SGS="
       + json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace('{"s":', '\n{"s":') + ";\n")
open(OUT + ".tmp", "w", encoding="utf8").write(txt); os.replace(OUT + ".tmp", OUT)
print(f"訊號成績單：{len(ROWS)} 筆（新增 {add}、補上結果 {fill} 個），記到 {DT[-1]}，{len(txt.encode()) / 1024:.0f} KB")
