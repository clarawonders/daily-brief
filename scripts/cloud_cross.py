#!/usr/bin/env python3
"""兩張雲的對照：把「X 和新聞都在講」的題材配對，產生兩份 --xo 檔

用法：
  python mkcross.py --x x_words.json --news news_words.json --pairs pairs.json \
         --xfile 2026-12-22-am-x.html --nfile 2026-12-22-news-cloud.html --outx xo_x.json --outn xo_news.json
pairs.json：[["X 雲的詞", "新聞雲的詞"], …]（人工判斷同一件事才配對；X 好幾個詞可以對到同一個新聞詞）
"""
import argparse, json, sys

ap = argparse.ArgumentParser()
for k in ("x", "news", "pairs", "xfile", "nfile", "outx", "outn"):
    ap.add_argument("--" + k, required=True)
A = ap.parse_args()
X = {w["text"]: w for w in json.load(open(A.x, encoding="utf-8"))}
N = {w["text"]: w for w in json.load(open(A.news, encoding="utf-8"))}
xo, no, miss = {}, {}, []
for a, b in json.load(open(A.pairs, encoding="utf-8")):
    if a not in X or b not in N:
        miss.append((a, b)); continue
    xo[a] = {"side": "新聞", "t": b, "s": N[b]["s"], "sum": N[b]["sum"], "f": A.nfile}
    no.setdefault(b, {"side": "X", "t": a, "s": X[a]["s"], "sum": X[a]["sum"], "f": A.xfile})
if miss:
    sys.exit(f"[錯誤] 這些配對的詞不存在，檢查拼字：{miss}")
json.dump({"words": xo}, open(A.outx, "w", encoding="utf-8"), ensure_ascii=False)
json.dump({"words": no}, open(A.outn, "w", encoding="utf-8"), ensure_ascii=False)
print(f"X 雲 {len(xo)} 個詞、新聞雲 {len(no)} 個詞有對照")
