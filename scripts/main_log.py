#!/usr/bin/env python3
"""主流成績單（只在背景記錄，不畫在頁面上）→ data/intraday/main-log.json，由 digest.py 每天自動執行。

每個交易日在 10:00、11:00、收盤各記最強的兩個族群，之後自動補上「到當天收盤、3 個交易日後、20 個交易日後」的表現。
用來回答：幾點的訊號可信、有題材的是不是走得比較遠、哪些只是一日行情。

選法：主題族群平均漲跌（成員單檔截在 ±11%）最高的兩個，要上漲、全日成交 20 億以上。
  全日成交要收盤才知道，10:00／11:00 用它等於用了當時還不知道的數字；盤中頁面用的是預估量，會有些出入。
每天的選擇和成員名單寫進去就不再改（之後改名單、改速覽都不影響舊紀錄），只補結果；要全部重算加 --force。

d[日期]＝{b: 1＝事後用存檔補的（族群名單是補的那天的，不是當時的）, bear: 1＝加權在季線下, p: {時間: [族群…]}}；時間沒有盤中存檔就是 null
族群＝{
  k 名稱, r 當時漲跌%, x 贏加權幾點, u 上漲成員%, v 全日成交（億）,
  m 1＝達到主流標準（贏加權 2 點、6 成成員上漲）,
  w 波段候選三項中幾項（算法同 lead.py：季線上且上彎、2 檔以上創一年新高、前 20 日漲幅前 10 名），3＝波段候選,
  th 當天盤前速覽有沒有點名這個族群："偏多"／"偏空"／"分歧"…，""＝沒點名，null＝那天沒有可對照的速覽,
  cat 1＝data/catalysts.json 在 45 天內、當天以前有催化劑（事後補的一律 null）,
  s 成員代號,
  o 結果 {"c": 到當天收盤, "3": 3 個交易日後, "20": 20 個交易日後}，各是 [族群漲跌%, 贏族群中位數幾點, 贏加權幾點]，從當時價格算起
  dd 中途最多跌多少 {"3": 3 個交易日內, "20": 20 個交易日內}，各是 [只看每天收盤, 連盤中一起看]：族群平均離當時價格最低到幾 %，沒跌破過就是 0。
     盤中用每 5 分鐘存檔算同一時間的族群平均（當天只看選出之後），兩次存檔之間的瞬間低點抓不到；
     那天沒有盤中存檔（如 12/18）就用各成員當天最低價平均，會比實際略低。
}
比「族群中位數」＝同一時間買進全部主題族群的中位數，和 lead.py 的回測同一種比法。
漲跌超過 11% 的日子當成除權息、減資，不計入；小額除息沒有還原。"""
import glob, gzip, json, os, sys
from datetime import date
from statistics import median

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lead

R = lead.R
OUT = f"{R}/data/intraday/main-log.json"
T = ["10:00", "11:00", "收盤"]
AFTER = [3, 20]
PICK, BIG = 2, 20
RG, OHL, FR = {}, {}, {}                              # 讀過的檔案先留著，不重複讀


def gz(p):
    return json.load(gzip.open(p, "rt", encoding="utf-8"))


def js(p, default=None):
    try:
        return json.load(open(f"{R}/{p}", encoding="utf-8"))
    except (OSError, ValueError):
        return default


def num(s):
    try:
        v = float(s)
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None


def cap(x):
    return max(-11.0, min(11.0, x))


def shots(d, M):
    """{時間: ({代號: 價格}, 加權漲跌%)}；M＝當天的收盤存檔"""
    cs = M["c"].split(",")
    S = {"收盤": ({c: z for c, z in zip(cs, M["cl"]["z"]) if z}, M["_tw"])}
    p = f"{R}/data/intraday/raw/{d}.json.gz"
    if os.path.exists(p):
        J = gz(p)
        rc = J["b"].split("|")[0].split(",")
        for f in J["f"]:
            q = f.split("|", 3)
            if q[0] in T:
                px = {c: num(v) for c, v in zip(rc, q[3].split(","))}
                px = {c: v for c, v in px.items() if v}
                w = (q[1].split(",") + [""])[:2]
                a, b = num(w[0]), num(w[1]) or M.get("_twy")
                if len(px) >= len(rc) * .5 and a and b:
                    S[q[0]] = (px, (a / b - 1) * 100)
    return S


def ranges(d):
    """當天每檔 (最低, 最高)；收盤存檔沒有的（12/17 以前）用 data/ohl 補"""
    if d not in RG:
        M = gz(f"{R}/data/intraday/day/{d}.json.gz") if os.path.exists(f"{R}/data/intraday/day/{d}.json.gz") else {}
        L = M.get("cl") or {}
        if L.get("l") and L.get("h"):
            RG[d] = {c: (l, h) for c, l, h in zip(M["c"].split(","), L["l"], L["h"]) if l and h}
        else:
            RG[d], p = {}, f"{R}/data/ohl/ohl-{d[:4]}.json.gz"
            if os.path.exists(p):
                if p not in OHL:
                    OHL[p] = gz(p)
                J = OHL[p]
                if d in J["dates"]:
                    j = J["dates"].index(d)
                    RG[d] = {c: (J["l"][c][j], J["h"][c][j]) for c in J["l"] if j < len(J["l"][c]) and J["l"][c][j] and J["h"][c][j]}
    return RG[d]


def frames(d):
    """當天每 5 分鐘 [(時間, {代號: 價格})]；沒有存檔回 []。開盤初期有些價格還是昨收，超出當天高低就拉回範圍內"""
    if d not in FR:
        FR[d], p = [], f"{R}/data/intraday/raw/{d}.json.gz"
        if os.path.exists(p):
            J, G = gz(p), ranges(d)
            rc = J["b"].split("|")[0].split(",")
            for f in J["f"]:
                q = f.split("|", 3)
                px = {c: num(v) for c, v in zip(rc, q[3].split(","))}
                FR[d].append((q[0], {c: min(max(v, G[c][0]), G[c][1]) if c in G else v for c, v in px.items() if v}))
    return FR[d]


def lowest(v, d, t, px, cl, P, i, a):
    """成員 v 在 d 日 t 時以 px 買進，到第 a 個交易日為止，盤中族群平均最低到幾 %（沒跌破＝0）"""
    v = [c for c in v if c in px and c in cl]
    if len(v) < 3:
        return None
    x, low = {c: 1.0 for c in v}, 0.0                # x＝目前價格是買進價的幾倍
    for j in range(i, i + a + 1):
        day = P["dates"][j]
        if j == i:
            if t == "收盤":
                continue
            base = {c: 1 / px[c] for c in v}
            end = {c: cl[c] / px[c] for c in v}
            F = [f for k, f in frames(day) if k > t]
        else:
            base, end = {}, dict(x)
            for c in v:
                s = P["c"].get(c) or []
                if j < len(s) and s[j] and s[j - 1]:
                    ok = abs(s[j] / s[j - 1] - 1) <= .11 # 超過 11% 當成除權息、減資，改用當天收盤當基準
                    base[c] = x[c] / (s[j - 1] if ok else s[j])
                    end[c] = x[c] * (s[j] / s[j - 1] if ok else 1)
            F = [f for _, f in frames(day)]
            if not F:
                F = [{c: z[0] for c, z in ranges(day).items()}]
        now = dict(x)
        for f in F:
            for c in base:
                if c in f:
                    now[c] = f[c] * base[c]
            low = min(low, (sum(now.values()) / len(v) - 1) * 100)
        x = end
        low = min(low, (sum(x.values()) / len(v) - 1) * 100)
    return low


def theme_of(d):
    """當天 9:00 以前寫好的盤前速覽點名的族群 → {族群: 方向}；沒有速覽、或名稱對不上族群名單就回 None"""
    b = js(f"brief/{d}.json") or {}
    if b.get("d") != d or not b.get("at") or b["at"] >= "09:00":
        return None
    return {g["n"]: g.get("d") or "" for g in b.get("gr") or [] if g.get("n")}


def pick(d, M, themes, TW, back):
    cs = M["c"].split(",")
    y = {c: v for c, v in zip(cs, M["cl"]["y"]) if v}
    val = {c: v or 0 for c, v in zip(cs, M["v"])}
    prev = [t for t in sorted(TW) if t < d]
    try:                                             # 波段候選：用前一個交易日算好的門檻，和戰情室盤中同一套
        L = lead.build(themes, day=M["pd"])
    except Exception as e:
        print(f"[提醒] {d} 波段候選算不出來，留空：{e}")
        L = None
    br = theme_of(d)
    if br is not None and br and not any(k in themes for k in br):
        br = None                                    # 12/20 以前的速覽用另一套族群名稱，對不上
    K = js("data/catalysts.json") or {}
    out = {}
    S = shots(d, M)
    for t in T:
        if t not in S:
            out[t] = None
            continue
        px, tw = S[t]
        A = []
        for k, v in themes.items():
            ch = [cap((px[c] / y[c] - 1) * 100) for c in v if c in px and c in y]
            tv = sum(val.get(c, 0) for c in v)
            if len(ch) < 3 or tv < BIG:
                continue
            r, u = sum(ch) / len(ch), sum(x > 0 for x in ch) / len(ch)
            if r <= 0:
                continue
            w = None
            if L and k in L["g"]:
                z = L["g"][k]; m = (z["s"] + r) / 60
                w = int(r > m > z["m"]) + int(sum(1 for c in v if (L["x"].get(c) or [None])[0] and px.get(c, 0) >= L["x"][c][0]) >= 2) + int(z["k"] <= L["top"])
            q = [z for z in K.get(k) or [] if isinstance(z, dict) and z["d"] < d and (date.fromisoformat(d) - date.fromisoformat(z["d"])).days <= 45]
            A.append({"k": k, "r": round(r, 2), "x": round(r - tw, 2), "u": round(u * 100), "v": round(tv, 1),
                      "m": int(r - tw >= 2 and u >= .6), "w": w, "th": None if br is None else br.get(k, ""),
                      "cat": None if back else int(bool(q)), "s": v, "o": {}})
        out[t] = sorted(A, key=lambda a: -a["r"])[:PICK]
    q = [TW[x] for x in prev[-59:]] + ([TW[d]] if d in TW else [])
    return {"b": int(back), "bear": int(q[-1] < sum(q) / 60) if len(q) == 60 else None, "p": out}


def fill(d, E, M, P, TW, themes):
    """補結果；已經有的不重算"""
    ds = P["dates"]
    if d not in ds:
        return 0
    i, n, S = ds.index(d), 0, None
    for h in ["c"] + [str(a) for a in AFTER]:
        a = 0 if h == "c" else int(h)
        if i + a >= len(ds) or ds[i + a] not in TW:
            continue
        for t in T:
            G = [g for g in E["p"].get(t) or [] if h not in g["o"] or (a and h not in g.get("dd", {}))]
            if not G or (h == "c" and t == "收盤"):
                continue
            S = S or shots(d, M)
            if t not in S:
                continue
            px, tp = S[t]
            cl = S["收盤"][0]

            def path(v):                             # 從當時價格起，當天到第 a 個交易日每天收盤的族群平均漲跌%
                w = []
                for c in v:
                    if c not in px or c not in cl:
                        continue
                    x, s = cl[c] / px[c], P["c"].get(c) or []
                    q = [(x - 1) * 100]
                    for j in range(i + 1, i + a + 1):
                        if j < len(s) and s[j] and s[j - 1] and abs(s[j] / s[j - 1] - 1) <= .11:
                            x *= s[j] / s[j - 1]
                        q.append((x - 1) * 100)
                    w.append(q)
                return [sum(z) / len(w) for z in zip(*w)] if len(w) >= 3 else None

            al = [z[-1] for z in map(path, themes.values()) if z]
            tw = (TW[ds[i + a]] / (M["_twy"] * (1 + tp / 100)) - 1) * 100
            for g in G:
                q = path(g["s"])
                if not q or not al:
                    continue
                if h not in g["o"]:
                    z = q[-1]
                    g["o"][h] = [round(z, 2), round(z - median(al), 2), round(z - tw, 2)]
                    n += 1
                if a and h not in g.get("dd", {}):
                    g.setdefault("dd", {})[h] = [round(min(0.0, *q), 2), round(lowest(g["s"], d, t, px, cl, P, i, a), 2)]
                    n += 1
    return n


def main():
    themes = {k: v for k, v in json.load(open(f"{R}/groups.json", encoding="utf-8"))["themes"].items() if len(v) >= 3}
    old = {} if "--force" in sys.argv else (js("data/intraday/main-log.json") or {}).get("d", {})
    if os.path.exists(OUT) and not old and "--force" not in sys.argv:
        raise ValueError("main-log.json 讀不到內容，先不動它，免得蓋掉舊紀錄")
    P = js("data/prices.json")
    TW = js("data/index.json")["t"]                      # 加權每日收盤
    first = not old
    files = sorted(glob.glob(f"{R}/data/intraday/day/*.json.gz"))
    last, new, n = os.path.basename(files[-1])[:10] if files else "", [], 0
    for i, p in enumerate(files):
        d = os.path.basename(p)[:10]
        E = old.get(d)
        need = not E or any(g for t in T for g in E["p"].get(t) or [] if len(g["o"]) < len(AFTER) + (t != "收盤") or len(g.get("dd", {})) < len(AFTER))
        if need:
            M = gz(p)
            if not (M.get("v") and M.get("pd")):
                print(f"[提醒] {d} 收盤存檔不完整，跳過")
                continue
            if d not in TW or d not in P["dates"] or M["pd"] not in TW:
                print(f"[提醒] {d} 收盤價或加權還沒更新，下次再記")
                continue
            M["_twy"], M["_tw"] = TW[M["pd"]], (TW[d] / TW[M["pd"]] - 1) * 100
            if not M.get("cl"):                      # 12/17 以前的存檔沒有收盤價和昨收，用歷史收盤補
                j, j0 = P["dates"].index(d), P["dates"].index(M["pd"])
                at = lambda j: [(P["c"].get(c) or [None] * (j + 1))[j] for c in M["c"].split(",")]
                M["cl"] = {"z": at(j), "y": at(j0)}
            if not E:
                E = old[d] = pick(d, M, themes, TW, first or d != last)
                new.append(d)
            n += fill(d, E, M, P, TW, themes)
        print(f"[主流成績單] {i + 1}/{len(files)}（{(i + 1) / len(files):.0%}）{d}", flush=True)
    if new or n:
        tmp = OUT + ".tmp"
        json.dump({"t": T, "d": dict(sorted(old.items()))}, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, OUT)
    print(f"主流成績單：共 {len(old)} 天，這次新增 {len(new)} 天、補 {n} 筆結果")


if __name__ == "__main__":
    main()
