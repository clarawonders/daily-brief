#!/usr/bin/env python3
"""把 GitHub 快取裡的長期收盤價，按「已結束的年份」存進 repo：data/long/px-YYYY.json.gz。
已存在的年份不重寫（repo 不會一直長大）；每年 1 月初自動補上剛結束的那一年。
資料來源：.cache/long/px-YYYY-MM.json（補長期市場訊號資料抓的）＋ data/prices.json（近 250 日）。"""
import datetime as dt, glob, gzip, json, os, sys, time

OUT = "data/long"
os.makedirs(OUT, exist_ok=True)


def bar(n, tot, t0, note=""):
    p = n / tot if tot else 1
    left = (time.time() - t0) / n * (tot - n) if n else 0
    eta = f"{int(left // 60)} 分 {int(left % 60)} 秒" if n < tot else "完成"
    print(f"[{'█' * int(p * 20)}{'░' * (20 - int(p * 20))}] {p * 100:5.1f}%  {n}/{tot}  剩約 {eta}  {note}", flush=True)


DAY = {}
files = sorted(glob.glob(".cache/long/px-*.json"))
t0 = time.time()
for i, f in enumerate(files, 1):
    DAY.update(json.load(open(f)))
    if i % 6 == 0 or i == len(files):
        bar(i, len(files), t0, "讀取快取 " + os.path.basename(f))
if os.path.exists("data/prices.json"):
    P = json.load(open("data/prices.json"))
    for i, d in enumerate(P["dates"]):
        v = {c: a[i] for c, a in P["c"].items() if i < len(a) and a[i]}
        if len(v) > 1000 and len(v) >= len(DAY.get(d, {})):
            DAY[d] = v
if not DAY:
    sys.exit("找不到任何收盤價（快取是空的？請先跑「補長期市場訊號資料」）")

this = dt.date.today().year
years = sorted({d[:4] for d in DAY if int(d[:4]) < this})
todo = [y for y in years if not os.path.exists(f"{OUT}/px-{y}.json.gz")]
print(f"可存的年份 {years}；已存在的跳過，這次要存 {todo}", flush=True)
t0 = time.time()
for n, y in enumerate(todo, 1):
    D = sorted(d for d in DAY if d.startswith(y) and len(DAY[d]) > 800)
    if len(D) < 200:
        print(f"  {y} 只有 {len(D)} 天，資料不完整，先不存", flush=True)
        continue
    codes = sorted({c for d in D for c in DAY[d]})
    obj = {"y": y, "dates": D, "c": {c: [DAY[d].get(c) for d in D] for c in codes}}
    raw = json.dumps(obj, separators=(",", ":")).encode("utf8")
    with open(f"{OUT}/px-{y}.json.gz", "wb") as fh:
        fh.write(gzip.compress(raw, 9, mtime=0))
    bar(n, len(todo), t0, f"{y}：{len(D)} 天、{len(codes)} 檔，{os.path.getsize(f'{OUT}/px-{y}.json.gz') / 1e6:.1f} MB")
tot = sum(os.path.getsize(f) for f in glob.glob(f"{OUT}/*.gz"))
print(f"完成：data/long 共 {tot / 1e6:.1f} MB", flush=True)
