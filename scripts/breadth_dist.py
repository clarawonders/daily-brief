"""全市場漲跌幅分布（每日）＋廣度指標。
資料：data/long/px-*.json.gz + data/prices.json（longpx.load），指數取自 data/signals-long.json（tw 加權、otc 櫃買）。
輸出：data/breadth-dist.json
  cols: d 日期, n 家數, b 21 桶家數(−10…+10，0＝平盤，同期天資訊), up 上漲, dn 下跌, fl 平盤,
        lu 近漲停(≥+9.5%), ld 近跌停(≤−9.5%), g5 ≥+5%, l5 ≤−5%, med 中位數%, iqr 四分位距%, ew 等權日報酬%, tw, otc
限制：漲跌幅用前後兩日收盤價算，除權息日會被算成下跌（沒有參考價）；近漲停用 ±9.5% 近似。
"""
import json, os, re, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from longpx import load, R

t0 = time.time()
D, C = load()
codes = [c for c in C if re.fullmatch(r"[1-9]\d{3}", c)]  # 普通股：4 碼、非 0 開頭（排除 ETF）
P = np.array([[np.nan if v is None else v for v in C[c]] for c in codes], dtype=float)
print(f"載入 {len(D)} 天 × {len(codes)} 檔，{time.time()-t0:.1f}s", flush=True)

S = json.load(open(f"{R}/data/signals-long.json"))
ci = {k: i for i, k in enumerate(S["cols"])}
IDX = {r[0]: (r[ci["tw"]], r[ci["otc"]]) for r in S["rows"]}

rows = []
N = len(D)
for j in range(1, N):
    r = P[:, j] / P[:, j - 1] - 1
    r = r[np.isfinite(r)] * 100
    r = r[np.abs(r) <= 10.5]  # 超過漲跌停幅度＝減資／新上市等，不計
    # 與期天資訊一致：0＝平盤，(0,1]→+1，[−1,0)→−1 …
    b = np.clip(np.sign(r) * np.ceil(np.abs(r) - 1e-9), -10, 10).astype(int)
    hist = np.bincount(b + 10, minlength=21).tolist()
    q1, med, q3 = np.percentile(r, [25, 50, 75])
    tw, otc = IDX.get(D[j], (None, None))
    rows.append([D[j], int(r.size), hist,
                 int((r > 0).sum()), int((r < 0).sum()), int((r == 0).sum()),
                 int((r >= 9.5).sum()), int((r <= -9.5).sum()),
                 int((r >= 5).sum()), int((r <= -5).sum()),
                 round(float(med), 2), round(float(q3 - q1), 2), round(float(r.mean()), 3), tw, otc])
    if j % 200 == 0 or j == N - 1:
        pct = j / (N - 1)
        eta = (time.time() - t0) / pct * (1 - pct)
        print(f"[{j}/{N-1}] {pct:5.1%} ETA {eta:4.0f}s", flush=True)

out = {"cols": ["d", "n", "b", "up", "dn", "fl", "lu", "ld", "g5", "l5", "med", "iqr", "ew", "tw", "otc"],
       "note": "漲跌幅以前後日收盤價計（除權息日偏空）；lu/ld＝±9.5% 近似漲跌停", "rows": rows}
json.dump(out, open(f"{R}/data/breadth-dist.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(f"完成 {len(rows)} 天 → data/breadth-dist.json，{time.time()-t0:.1f}s", flush=True)
