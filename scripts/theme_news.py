#!/usr/bin/env python3
"""抗跌觀察的「題材」：由 update_sector_marks.py 呼叫，結果放進 sector-marks.js 的 tn，不用另外排程。
只用站內已整理過的來源（近 DAYS 天）：盤前速覽的族群與公司、X／新聞風向雲、每日文字雲、公司公告、data/catalysts.json。
不用新聞標題清單：試過，AI 大廠新聞占多數，對不到族群。關鍵字在 data/theme-words.json。
回 {"g": {族群: [[日期, 來源, 方向, 一句話], …]}, "c": {代號: [同上]}}；方向 1 偏多、-1 偏空、0 中性或沒標"""
import datetime as dt, glob, json, os, re
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DAYS, KEEP = 14, 2
MO_OK = ("投資・擴產", "併購", "訂單")
DR = {"up": 1, "dn": -1, "偏多": 1, "偏空": -1}


def _load(p, d=None):
    try:
        return json.load(open(p, encoding="utf8"))
    except Exception:
        return d


def _data(f):
    try:
        s = open(f, encoding="utf8").read()
        return json.JSONDecoder(strict=False).raw_decode(s[s.index("[", s.index("const DATA")):])[0]
    except Exception:
        return []


def _cut(text, pat):
    """取含關鍵字的那一句，太長就截短"""
    text = re.sub(r"【[^】]*】", "", text)
    for x in re.split(r"[。；;]", text):
        if re.search(pat, x):
            x = re.sub(r"^[^，。]{2,40}?(報導|指出)，", "", x.strip())
            return x if len(x) <= 58 else x[:57] + "…"
    return ""


def build(last, groups, names):
    """last＝資料日；groups＝主題族群名單；names＝{代號: 名稱}（要找題材的個股）"""
    W = _load(f"{R}/data/theme-words.json", {})
    stop = set(W.get("_stop", []))
    lo = (dt.date.fromisoformat(last) - dt.timedelta(days=DAYS)).isoformat()
    ok = lambda d: lo <= d <= last
    G, C, T = {}, {}, []                       # T：[日期, 來源, 方向, 標題, 內文]
    day = lambda f: os.path.basename(f)[:10]
    for f in sorted(glob.glob(f"{R}/brief/20*.json")):
        if ok(day(f)):
            j = _load(f, {})
            for x in j.get("gr") or []:
                if x.get("n") in groups:
                    G.setdefault(x["n"], []).append([day(f), "盤前速覽", DR.get(x.get("d"), 0), x.get("w", "")[:58]])
                else:
                    T.append([day(f), "盤前速覽", DR.get(x.get("d"), 0), x.get("n", ""), x.get("w", "")])
            for x in j.get("st") or []:
                T.append([day(f), "盤前速覽", 0, "", f"{x.get('n', '')}：{x.get('t', '')}"])
    for f in sorted(glob.glob(f"{R}/20*-x.html") + glob.glob(f"{R}/20*-x-wordcloud.html") + glob.glob(f"{R}/20*-news-cloud.html")):
        if ok(day(f)):
            src = "新聞風向雲" if "news-cloud" in f else "X 風向雲"
            T += [[day(f), src, DR.get(x.get("s"), 0), x.get("text", ""), x.get("sum", "")] for x in _data(f)]
    for f in sorted(glob.glob(f"{R}/20??-??-??-wordcloud.html")):
        if ok(day(f)):
            T += [[day(f), "每日文字雲", 0, x.get("text", ""), x.get("description", "")] for x in _data(f)]
    for f in sorted(glob.glob(f"{R}/news/20*.json")):
        if ok(day(f)):
            for x in _load(f, {}).get("mo") or []:
                if x.get("c0") in names and x.get("y") in MO_OK:
                    C.setdefault(x["c0"], []).append([day(f), "公司公告", 0, x["t"].split("：", 1)[-1][:58]])
    for k, v in (_load(f"{R}/data/catalysts.json", {}) or {}).items():
        if k in groups:
            G.setdefault(k, []).extend([x["d"], "催化劑", 1, x["t"][:58]] for x in v if ok(x["d"]))

    def hit(pat, x):
        s = _cut(x[4], pat)
        if s:
            return s if not x[3] or x[3] in s else (x[3] + "：" + s)[:64]
        if re.search(pat, x[3]):
            return (x[3] + "：" + re.split(r"[。；;]", re.sub(r"【[^】]*】", "", x[4]))[0])[:58]
        return ""
    for x in T:
        for k in sorted(groups):
            if k in W and (s := hit(W[k], x)):
                G.setdefault(k, []).append([x[0], x[1], x[2], s])
        for c, n in names.items():
            n = n.rstrip("*").replace("-KY", "")
            if len(n) < 2:
                continue
            pat = rf"{re.escape(n)}\s*[（(]?{c}" if n in stop else re.escape(n)
            if s := hit(pat, x):
                C.setdefault(c, []).append([x[0], x[1], x[2], s])

    def top(L):
        L = sorted(L, key=lambda z: (z[0], z[2] != 0), reverse=True)
        out, seen = [], set()
        for z in L:
            if z[3][:12] not in seen:
                seen.add(z[3][:12]); out.append(z)
        return out[:KEEP]
    return {"g": {k: top(v) for k, v in G.items()}, "c": {k: top(v) for k, v in C.items()}}
