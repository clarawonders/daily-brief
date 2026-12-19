#!/usr/bin/env python3
"""型態篩選紀錄：每天把篩選挑出的股票記下來，並追蹤入選後 5 日、20 日、至今的漲跌（和加權指數比）。
條件和 pattern.html／top100.py 相同，三組：
  x 盤整後站上均線（均線差距 5% 內、近 120 日區間 25% 內、離一年高 8% 內）
  m 均線糾結後站上（均線差距 9% 內）
  l 低基期轉強（成交值前 100 名內）
同一檔連續入選只算一筆；中斷 5 個交易日以內再出現，仍算同一筆。
輸出 pattern-log.js（用 PAGE_PASSWORD 加密，和型態篩選同一組密碼）。第一次執行會往回補。
收盤價沒有還原除權息；除權息當天的下跌會算進去。"""
import json, os, re, sys, base64
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import top100 as T
from longpx import load

OUT = os.environ.get("LOG_FILE", "pattern-log.js")
GAP = 5
BASE = 60      # 比近 240 日最低收盤價高超過這個 %，算「基期偏高」（只標示，不排除）


def decrypt(path, pwd):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    s = open(path, encoding="utf-8").read(); e = json.loads(s[s.index("{"):s.rindex("}") + 1]); b = lambda k: base64.b64decode(e[k])
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=b("s"), iterations=e["n"]).derive(pwd.encode())
    return json.loads(AESGCM(key).decrypt(b("i"), b("c"), None))


def day_picks(d, j, C, top, val):
    """某一天的名單。top＝成交值前 100 名代號；val＝{代號: 成交值(億)}，沒有就只看前 100 名"""
    out = {}; P = []
    ts = set(top)
    cand = list(top) + [c for c, v in (val or {}).items() if v >= T.MINVAL and c not in ts and re.fullmatch(r"[1-9]\d{3}", c)]
    for c in cand:
        L = C.get(c)
        if not L or not L[j]:
            continue
        L = L[max(0, j - 249):j + 1]; z = L[-1]
        back = lambda n: (z / L[-1 - n] - 1) * 100 if len(L) > n and L[-1 - n] else None
        hi = max([v for v in L[-240:] if v] or [z]); dd = round((z / hi - 1) * 100, 1); r60, r120, r240 = back(60), back(120), back(240)
        inn = c in ts
        if inn and r240 is not None and r60 is not None:
            P.append((c, round(r240, 1), round(r60, 1), back(5), back(20), dd))
        f = T.ma_feat(L, z)
        if not f or z < T.MINPRICE or r60 is None or r120 is None or (not inn and (f["m240"] is None or len(L) < 245 or not L[-241])):
            continue
        if f["mg"] <= 9 and z > max(f["m20"], f["m60"], f["m120"], f["m240"] or 0) and f["s20"] > 0 and -15 <= round(r120, 1) <= 25 and round(r60, 1) <= 20 and dd >= -40:
            seg = [v for v in L[-120:] if v]; rg = round((max(seg) / min(seg) - 1) * 100, 0)
            out[c] = "x" if f["mg"] <= 5 and rg <= 25 and dd >= -8 else "m"
    q = sorted(p[1] for p in P); mx = q[len(q) // 2] if q else 0
    low = [p[0] for p in P if p[1] <= mx and p[3] is not None and p[4] is not None and round(p[3], 1) > 0 and round(p[4], 1) > 0 and 0 < p[2] <= 30 and p[5] <= -10]
    return {"ma": out, "low": low}


def entries(days, D, C, IX):
    """把每天的名單併成一筆一筆，並算入選後表現"""
    pos = {d: i for i, d in enumerate(D)}; E = []; live = {}
    for d in sorted(days):
        if d not in pos:
            continue
        j = pos[d]
        for c, k in list(days[d]["ma"].items()) + [(c, "l") for c in days[d]["low"]]:
            key = (c, "l" if k == "l" else "a"); e = live.get(key)
            if e and j - e["_l"] <= GAP:
                e["_l"] = j; e["t"] += 1
            else:
                e = live[key] = {"c": c, "k": k, "d": d, "t": 1, "_j": j, "_l": j}; E.append(e)
    n = len(D) - 1
    for e in E:
        j = e.pop("_j"); l = e.pop("_l"); L = C[e["c"]]; p = L[j]; e["p"] = p; e["b"] = round((p / min(v for v in L[max(0, j - 239):j + 1] if v) - 1) * 100); e["on"] = int(l == n)
        ix = lambda a: IX.get(D[a])
        def ret(a):
            z = L[a]
            if a == n and not z:
                z = next((v for v in reversed(L[j:n + 1]) if v), None)
            return None if not z else [round((z / p - 1) * 100, 1), None if not ix(a) or not ix(j) else round((z / p - ix(a) / ix(j)) * 100, 1)]
        e["r5"] = ret(j + 5) if j + 5 <= n else None
        e["r20"] = ret(j + 20) if j + 20 <= n else None
        e["now"] = ret(n) if n > j else None
        e["a"] = n - j
    return sorted(E, key=lambda e: (e["d"], e["k"] != "x", -(e["now"] or [0])[0]), reverse=True)


def main():
    pwd = os.environ.get("PAGE_PASSWORD", "")
    if not pwd:
        return print("[提醒] 沒有設定 PAGE_PASSWORD，篩選紀錄不更新")
    TR = T.jsvar(T.TRADE); D, C = load("2025-06-01")
    IX = json.load(open("data/index.json", encoding="utf-8"))["t"]
    H = {x["d"]: x["top"] for x in json.load(open(T.HIST, encoding="utf-8"))["days"]}
    try:
        TV = json.load(open("data/tv-history.json", encoding="utf-8"))
    except Exception:
        TV = {}
    TV[TR["d"]] = {k: x[0] for k, x in TR["v"].items() if x[0]}
    days, names, fs = {}, {}, {}
    if os.path.exists(OUT):
        o = decrypt(OUT, pwd); days, names = o["days"], o["n"]; fs = o.get("fs", {})
    todo = [d for d in sorted(H) if d in D and (d not in days or d == TR["d"])]
    print(f"篩選紀錄：已有 {len(days)} 天，這次要算 {len(todo)} 天", flush=True)
    for i, d in enumerate(todo, 1):
        days[d] = day_picks(d, D.index(d), C, H[d], TV.get(d))
        print(f"[{i}/{len(todo)}] {i * 100 // len(todo)}%  {d}：均線 {len(days[d]['ma'])} 檔、低基期 {len(days[d]['low'])} 檔" + ("" if d in TV else "（只有前 100 名）"), flush=True)
    names.update({k: x[4] for k, x in TR["v"].items()})
    E = entries(days, D, C, IX); used = {e["c"] for e in E}
    try:                                    # 入選當時最近一季有沒有虧損：第一次看到就記下來，之後不再改
        s = open("funding-data.js", encoding="utf-8").read(); F = json.loads(s[s.index("{"):s.rindex("}") + 1])
    except Exception:
        F = {}
    for e in E:
        k = e["c"] + "|" + e["d"]
        if k not in fs and "ls" in F:
            fs[k] = [F["q"], F["ls"].get(e["c"], 0)]
        if fs.get(k, [0, 0])[1] < 0:
            e["ls"] = fs[k]
    fs = {k: v for k, v in fs.items() if k in {e["c"] + "|" + e["d"] for e in E}}
    print(f"基期偏高 {sum(e['b'] > BASE for e in E)} 筆、入選時最近一季虧損 {sum('ls' in e for e in E)} 筆" + ("" if "ls" in F else "（這次沒有損益資料）"), flush=True)
    body = {"fs": fs, "u": D[-1], "f": min(days), "full": min(TV), "days": days, "n": {c: names.get(c, c) for c in used}, "e": E}
    open(OUT, "w", encoding="utf-8").write("var PLOG=" + json.dumps(T.encrypt_secret(body, pwd), separators=(",", ":")) + ";\n")
    print(f"完成：{min(days)}～{D[-1]}，共 {len(E)} 筆（已加密）", flush=True)
    return body


if __name__ == "__main__":
    main()
