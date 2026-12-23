"""戰情室「氛圍」同時間比較用的資料 → data/intraday/nodes.json，由 digest.py 每天自動執行。
每個交易日在固定時間點的數字：[上漲族群數, 漲停家數, 昨日漲停虧錢比例（%，全部）, 昨日漲停平均漲跌（%，只算昨天成交 1 億以上的）]。
算法和 live.html 的氛圍三張圖一樣；每次都用現在的族群名單重算最近 KEEP 天，前後才能比。
資料：data/intraday/raw（盤中每 5 分鐘）、data/intraday/day（收盤價和正確的昨收）、data/hist/px（更早的收盤價）。"""
import glob, gzip, json, math, os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = ["09:30", "10:00", "10:30", "11:00", "12:00", "13:00", "13:30"]
KEEP = 20
T5 = [f"{m // 60:02d}:{m % 60:02d}" for m in range(545, 811, 5)]   # 每 5 分鐘一點，畫前一天的虛線用：g5 上漲族群數、l5 漲停家數、y5 昨日漲停平均漲跌


def gz(p):
    return json.load(gzip.open(p, "rt", encoding="utf-8"))


def tick(c):  # 單位：分
    return 1 if c < 1000 else 5 if c < 5000 else 10 if c < 10000 else 50 if c < 50000 else 100 if c < 100000 else 500


def lmt(p, y):
    """1 漲停、-1 跌停、0 都不是（和 live.html 的 LMT 同一個算法）"""
    y, p = round(y * 100), round(p * 100)
    if abs(p / y - 1) < .08:
        return 0
    if p > y:
        a = math.floor(y * 1.1 + 1e-6); return 1 if p >= a // tick(a) * tick(a) else 0
    a = math.ceil(y * .9 - 1e-6); return -1 if p <= -(-a // tick(a)) * tick(a) else 0


def closes(days):
    """{日期: {代號: 收盤}}、{日期: {代號: 昨收}}；存檔的優先，沒有才用歷史股價"""
    C, Y, V = {}, {}, {}
    for yr in sorted({d[:4] for d in days} | {str(int(days[0][:4]) - 1)}):
        p = f"{R}/data/hist/px-{yr}.json.gz"
        if not os.path.exists(p):
            continue
        h = gz(p)
        for i, d in enumerate(h["dates"]):
            if d >= days[0][:4] and i >= len(h["dates"]) - 60:
                C[d] = {c: a[i] for c, a in h["c"].items() if len(a) > i and a[i]}
                V[d] = {c: a[i] for c, a in h["v"].items() if len(a) > i and a[i]}
    for p in glob.glob(f"{R}/data/intraday/day/*.json.gz"):
        M = gz(p); k = M.get("cl"); d = os.path.basename(p)[:10]
        cs = M["c"].split(",")
        if M.get("v"):
            V[d] = {c: v for c, v in zip(cs, M["v"]) if v}
        if k:
            C[d] = {c: z for c, z in zip(cs, k["z"]) if z}
            Y[d] = {c: y for c, y in zip(cs, k["y"]) if y}
    return C, Y, V


def main():
    raw = sorted(glob.glob(f"{R}/data/intraday/raw/*.json.gz"))[-KEEP:]
    if not raw:
        return
    t = open(f"{R}/live-meta.js", encoding="utf-8").read()
    LM = json.loads(t[t.index("{"):t.rindex("}") + 1]); LC = LM["c"].split(",")
    ok = {c for i, c in enumerate(LC) if i not in set(LM.get("x") or [])}
    TH = [[LC[i] for i in v[1]] for v in LM["g"].values() if v[0] == "主"]
    days = [os.path.basename(p)[:10] for p in raw]
    C, Y, V = closes(days); cal = sorted(C); out, gl, ll, yl = {}, {}, {}, {}
    for p, d in zip(raw, days):
        J = gz(p); cs, b = [z.split(",") for z in J["b"].split("|")[:2]]
        prev = max((x for x in cal if x < d), default=None); pp = max((x for x in cal if prev and x < prev), default=None)
        base = {c: float(v or 0) for c, v in zip(cs, b)}
        base.update(Y.get(d) or (C.get(prev) if prev else None) or {})      # 盤中存檔的昨收偶爾是舊的，用收盤存檔的蓋掉
        L = []
        if prev:
            yy = Y.get(prev) or C.get(pp) or {}
            L = [c for c, z in C[prev].items() if c in ok and yy.get(c) and lmt(z, yy[c]) > 0]
        big = [c for c in L if (V.get(prev) or {}).get(c, 0) >= 1]
        rows, g5, l5, y5 = {}, {}, {}, {}
        for f in J["f"]:
            q = f.split("|")
            if q[0] not in T5:
                continue
            px = {c: float(v) for c, v in zip(cs, q[3].split(",")) if v and float(v) > 0 and base.get(c)}
            if len(px) < len(LC) * .5:
                continue
            ch = {c: (v / base[c] - 1) * 100 for c, v in px.items()}
            g = []
            for m in TH:
                a = [max(-11, min(11, ch[c])) for c in m if c in ch]
                if a:
                    g.append(sum(a) / len(a))
            g5[q[0]] = sum(v > 0 for v in g)
            l5[q[0]] = sum(1 for c, v in px.items() if c in ok and lmt(v, base[c]) > 0)
            z = [ch[c] for c in big if c in ch and abs(ch[c]) <= 11]
            y5[q[0]] = round(sum(z) / len(z), 1) if len(big) >= 3 and len(z) >= len(big) * .7 else None
            if q[0] not in T:
                continue
            w = [ch[c] for c in L if c in ch and abs(ch[c]) <= 11]
            rows[q[0]] = [g5[q[0]], l5[q[0]], round(sum(v < .5 for v in w) / len(w) * 100) if len(L) >= 5 and len(w) >= len(L) * .7 else None, y5[q[0]]]
        if len(rows) >= 4:
            out[d] = [rows.get(x) for x in T]; gl[d] = [g5.get(x) for x in T5]; ll[d] = [l5.get(x) for x in T5]; yl[d] = [y5.get(x) for x in T5]
    tw = {}                                            # 當天加權收盤漲跌（%），列表最後一欄用
    for d in out:
        try:
            tw[d] = json.load(open(f"{R}/data/intraday/war/{d}.json", encoding="utf-8"))["tw"]
        except (OSError, KeyError, ValueError):
            pass
    json.dump({"t": T, "n": len(TH), "d": out, "t5": T5, "g5": gl, "l5": ll, "y5": yl, "tw": tw}, open(f"{R}/data/intraday/nodes.json", "w", encoding="utf-8"), separators=(",", ":"))
    print("氛圍同時間資料", len(out), "天")


if __name__ == "__main__":
    main()
