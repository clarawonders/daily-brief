"""讀取長期收盤價：data/long/px-YYYY.json.gz（已結束的年份）＋ data/prices.json（近 250 日）。
用法：from longpx import load; D, C = load()   # D=日期清單，C={代號: [收盤價或 None, …]}（與 D 對齊）"""
import glob, gzip, json, os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(start=None):
    day = {}
    for f in sorted(glob.glob(f"{R}/data/long/px-*.json.gz")):
        y = json.load(gzip.open(f, "rt", encoding="utf8"))
        for j, d in enumerate(y["dates"]):
            day[d] = {c: a[j] for c, a in y["c"].items() if a[j]}
    p = f"{R}/data/prices.json"
    if os.path.exists(p):
        P = json.load(open(p))
        for i, d in enumerate(P["dates"]):
            v = {c: a[i] for c, a in P["c"].items() if i < len(a) and a[i]}
            if len(v) > 800:
                day[d] = v
    D = sorted(d for d in day if len(day[d]) > 800 and (not start or d >= start))
    codes = sorted({c for d in D for c in day[d]})
    return D, {c: [day[d].get(c) for d in D] for c in codes}
