#!/usr/bin/env python3
"""個股財報：近 20 季（5 年）毛利率、營益率、單季 EPS、現金流，加上最新一季的負債比、流動比。給個股總覽 chips.html 用。

來源：公開資訊觀測站「綜合損益表彙總」t163sb04、「現金流量表彙總」t163sb20（和 funding.py 同一個接口），
      證交所／櫃買中心開放資料的資產負債表（funding.load_bs）。
彙總表的數字都是「今年累計」，單季＝本季累計減前一季累計；EPS 也是累計相減，期間股本變動大時會和公司公布的單季略有出入。
沒有營業毛利欄位的產業（銀行、證券、保險、金控）不列。

更新時機：每天呼叫沒關係，缺哪一季才抓哪一季。最新一季只在申報期限前 25 天到後 6 天之間的週一、週四，和期限後 3 天內重抓，
          其他日子不連網、不改檔案，倉庫不會每天變大。
輸出：data/fin/115Q3.json   每季累計原始值（百萬元）{代號: [營收, 毛利, 營業利益, 母公司淨利, EPS, 營業現金流, 投資現金流]}
      fin/23.json           給網頁讀的，依代號前兩碼分檔
      fin/screen.json       綜合選股「財報選股」（s，欄位見 BK）和營收財報頁「族群財報」（h，見 trend()）用的精簡檔；只從上面的資料算，不另外抓
強制重抓最新一季：FIN_FORCE=1。沒有任何一季成功時不動舊檔。"""
import datetime as dt
import glob
import json
import os
import re
import sys
import time

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from funding import HDR, MOPS_HOSTS, _cells, load_bs, num

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, OUT = f"{R}/data/fin", f"{R}/fin"
SHOW = 20                                          # 個股總覽給 20 季（5 年）
NEED = SHOW + 1                                    # 最舊那季要減前一季，所以多抓 1 季
SCR = 8                                            # 綜合選股、族群財報只看近 8 季（「8 季最高」等定義不變）
TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()


def back(y, q, n=1):
    for _ in range(n):
        y, q = (y, q - 1) if q > 1 else (y - 1, 4)
    return y, q


def deadline(y, q):
    """申報期限（一般業）：Q1 5/15、Q2 8/14、Q3 11/14、年報隔年 3/31。y＝民國年"""
    a = y + 1911
    return {1: dt.date(a, 5, 15), 2: dt.date(a, 8, 14), 3: dt.date(a, 11, 14), 4: dt.date(a + 1, 3, 31)}[q]


def newest():
    """已經開始有公司申報的最新一季（期限前 25 天起算）"""
    y, q = TODAY.year - 1911, 4
    while TODAY < deadline(y, q) - dt.timedelta(days=25):
        y, q = back(y, q)
    return y, q


def tables(text):
    for tb in re.findall(r"<table[^>]*>.*?</table>", text, flags=re.S | re.I):
        rows = [_cells(tr) for tr in re.findall(r"<tr[^>]*>.*?</tr>", tb, flags=re.S | re.I)]
        head = next((r for r in rows if any("公司代號" in c for c in r)), None)
        if head:
            yield head, [r for r in rows if r and re.fullmatch(r"\d{4}", r[0]) and len(r) >= len(head) - 1]


def find(head, *pats):
    """依序找欄位；同一個樣式有好幾欄時用最後一欄（毛利「淨額」排在「毛利」後面）"""
    for p in pats:
        j = [i for i, c in enumerate(head) if re.search(p, c)]
        if j:
            return j[-1]
    return None


def parse_is(text):
    out = {}
    for head, rows in tables(text):
        gp = [i for i, c in enumerate(head) if c.startswith("營業毛利")]
        rv, op = find(head, r"^營業收入"), find(head, r"^營業利益")
        ni, ep = find(head, r"淨利（淨損）歸屬於母公司業主", r"^淨利.*母公司業主", r"^本期淨利"), find(head, r"基本每股盈餘")
        if not gp or rv is None or op is None:
            continue
        at = lambda r, i: num(r[i]) if i is not None and i < len(r) else None
        for r in rows:
            g = next((v for v in (at(r, i) for i in reversed(gp)) if v is not None), None)
            if at(r, rv) is not None:
                out[r[0]] = [at(r, rv), g, at(r, op), at(r, ni) if at(r, ni) is not None else at(r, find(head, r"^本期淨利")), at(r, ep)]
    return out


def parse_cf(text):
    out = {}
    for head, rows in tables(text):
        a, b = find(head, r"營業活動"), find(head, r"投資活動")
        if a is None:
            continue
        for r in rows:
            out[r[0]] = [num(r[a]) if a < len(r) else None, num(r[b]) if b is not None and b < len(r) else None]
    return out


def fetch(kind, y, q):
    page, parse, mark = (("t163sb04", parse_is, "營業毛利") if kind == "is" else ("t163sb20", parse_cf, "營業活動"))
    out, got = {}, 0
    for typek, label in (("sii", "上市"), ("otc", "上櫃")):
        for host in MOPS_HOSTS:
            try:
                r = requests.post(f"{host}/mops/web/ajax_{page}", headers={**HDR, "Referer": f"{host}/mops/web/{page}"}, timeout=(15, 90),
                                  data=dict(encodeURIComponent=1, step=1, firstin=1, off=1, isQuery="Y", TYPEK=typek, year=y, season=f"{q:02d}"))
                t = r.content.decode("utf-8", errors="replace")
                if mark not in t:                                   # 不能找「公司代號」，網頁上中間有換行
                    t = r.content.decode("big5hkscs", errors="replace")
                p = parse(t)
                print(f"[財報] {label} {y}Q{q} {'損益表' if kind == 'is' else '現金流'}：HTTP {r.status_code}，{len(p)} 家", flush=True)
                if p:
                    out.update(p)
                    got += 1
                    break
                print("   開頭內容：", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))[:150])
            except Exception as e:
                print(f"[財報] {label} {y}Q{q} 失敗：{type(e).__name__}: {str(e)[:100]}", flush=True)
            time.sleep(3)
        time.sleep(4)
    return out, got == 2                                           # 上市、上櫃都有抓到


def load_q(y, q):
    p = f"{RAW}/{y}Q{q}.json"
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


def dump(p, o):
    """內容有變才寫檔"""
    s = json.dumps(o, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    if os.path.exists(p) and open(p, encoding="utf-8").read() == s:
        return False
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(s)
    return True


def update(y, q):
    old = load_q(y, q) or {}
    A, fa = fetch("is", y, q)
    if not A:
        return False
    C, fc = fetch("cf", y, q)
    if not old and (y, q) != newest() and not (fa and fc):          # 補舊的季：缺上市或上櫃就先不存，下次再抓，免得永遠缺一半
        print(f"[提醒] {y}Q{q} 沒抓齊，先不存，下次執行會再補", flush=True)
        return False
    m = lambda v: None if v is None else round(v / 1000, 1)          # 千元 → 百萬元
    new = {c: [m(a[0]), m(a[1]), m(a[2]), m(a[3]), a[4]] + [m(v) for v in C.get(c, [None, None])] for c, a in A.items()}
    if len(new) < len(old) * .9:
        print(f"[提醒] {y}Q{q} 只抓到 {len(new)} 家，比原本 {len(old)} 家少，不覆蓋")
        return False
    for c, v in new.items():                                         # 這次現金流沒抓到就沿用舊的
        if v[5] is None and c in old:
            v[5:] = old[c][5:]
    return dump(f"{RAW}/{y}Q{q}.json", {**old, **new})


def single(cum, prev, i, q):
    """單季值：第一季就是累計，其他季減前一季累計；缺一個就是 None"""
    if cum is None or cum[i] is None:
        return None
    if q == 1:
        return cum[i]
    return None if prev is None or prev[i] is None else cum[i] - prev[i]


# 綜合選股用的欄位順序，screen.html 的 FX 要跟著改。年增／差距都是和去年同季比
BK = ["back", "gm", "dgm", "om", "dom", "nm", "dnm", "ry", "eps", "epsy", "epsp", "eps4", "cfn", "debt", "cur", "flag"]


def brief(v, n):
    """一檔股票的篩選欄位。只用最新一季或前一季（申報期間有的公司還沒公布）；更舊的不列。
    epsy＝EPS 年增 %（去年同季不是正數時留空），epsp＝前一季的 EPS 年增；cfn＝近四季營業現金流÷淨利（淨利要是正數）
    flag：1 轉虧為盈、2 單季營收 8 季最高、4 單季 EPS 8 季最高（要是正數）、8 淨利比前四季多但營業現金流少兩成以上"""
    l = next((i for i in range(n - 1, n - 3, -1) if v["g"][i] is not None and v["o"][i] is not None and v["e"][i] is not None), None)
    if l is None or l < 5:
        return None
    df = lambda a, i: None if a[i] is None or a[i - 4] is None else round(a[i] - a[i - 4], 1)
    yoy = lambda a, i: None if i < 4 or a[i] is None or not a[i - 4] or a[i - 4] <= 0 else round((a[i] / a[i - 4] - 1) * 100, 1)
    s4 = lambda a, i: sum(a[i - 3:i + 1]) if i >= 3 and all(x is not None for x in a[i - 3:i + 1]) else None
    nm = [round(x / y * 100, 1) if x is not None and y and y > 0 and abs(x / y) < 10 else None for x, y in zip(v["n"], v["r"])]
    c4, n4, c0, n0 = s4(v["c"], l), s4(v["n"], l), s4(v["c"], l - 4), s4(v["n"], l - 4)
    top = lambda a: l == 7 and all(x is not None for x in a) and a[l] > 0 and a[l] >= max(a)
    e0 = v["e"][l - 4]
    flag = (1 if e0 is not None and e0 <= 0 < v["e"][l] else 0) | (2 if top(v["r"]) else 0) | (4 if top(v["e"]) else 0) \
        | (8 if None not in (c4, n4, c0, n0) and c0 > 0 and c4 < c0 * .8 and n4 > n0 else 0)
    b, e4 = v.get("b") or [None] * 3, s4(v["e"], l)
    return [n - 1 - l, v["g"][l], df(v["g"], l), v["o"][l], df(v["o"], l), nm[l], df(nm, l), yoy(v["r"], l), v["e"][l], yoy(v["e"], l), yoy(v["e"], l - 1),
            None if e4 is None else round(e4, 2), round(c4 / n4, 2) if c4 is not None and n4 and n4 > 0 else None, b[1], b[2], flag]


def trend(v):
    """族群財報（revenue.html）用：[近四季是不是雙率雙升, 營益率年增減 最新季, 前一季, 淨利 最新季, 去年同季, 前一季, 前一季的去年同季]
    第一欄四個字由舊到新，1＝毛利率、營益率都比去年同季高，0＝不是，-＝還沒公布或算不出來"""
    d = lambda k, i: None if v[k][i] is None or v[k][i - 4] is None else round(v[k][i] - v[k][i - 4], 1)
    f = "".join("-" if None in (d("g", i), d("o", i)) else "1" if d("g", i) > 0 and d("o", i) > 0 else "0" for i in range(4, 8))
    return None if f == "----" else [f, d("o", 7), d("o", 6), v["n"][7], v["n"][3], v["n"][6], v["n"][2]]


def build(y, q):
    Q = [back(y, q, n) for n in range(NEED - 1, -1, -1)]
    D = {k: load_q(*k) or {} for k in Q}
    try:
        yq, bs = load_bs()
    except Exception as e:
        yq, bs = None, {}
        print("[提醒] 資產負債表沒抓到：", e)
    lab = lambda k: f"{(k[0] + 1911) % 100}Q{k[1]}"
    while len(Q) > SCR + 1 and not D[Q[0]]:                          # 舊的季還沒補到：從有資料的那季開始
        Q.pop(0)
    show, S = Q[1:], {}
    r1 = lambda v, n=1: None if v is None else round(v, n)
    for c in set().union(*[D[k].keys() for k in show]):
        row = {k: [] for k in ("r", "g", "o", "n", "e", "c", "f")}
        for k in show:
            a, p = D[k].get(c), D.get(back(*k), {}).get(c)
            v = [single(a, p, i, k[1]) for i in range(7)]
            pct = lambda x: round(x / v[0] * 100, 1) if x is not None and v[0] and v[0] > 0 and abs(x / v[0]) < 10 else None
            row["r"].append(r1(v[0] / 100 if v[0] is not None else None, 2))                       # 億元
            row["g"].append(pct(v[1])); row["o"].append(pct(v[2])); row["n"].append(r1(v[3] / 100 if v[3] is not None else None, 2))
            row["e"].append(r1(v[4], 2)); row["c"].append(r1(v[5] / 100 if v[5] is not None else None, 1))
            row["f"].append(r1((v[5] + v[6]) / 100 if None not in (v[5], v[6]) else None, 1))      # 營業＋投資
        b = bs.get(c)
        if b and b["ta"]:
            row["b"] = [f"{(b['y'] + 1911) % 100}Q{b['q']}", round(b["tl"] / b["ta"] * 100, 1), round(b["ca"] / b["cl"], 2) if b["ca"] is not None and b["cl"] else None]
        if any(v is not None for v in row["g"] + row["e"]):
            S[c] = row
    if not S:
        return 0
    G = {}
    for c, v in S.items():
        G.setdefault(c[:2], {})[c] = v
    if not bs:                                                       # 資產負債表這次沒抓到：沿用上次的負債比、流動比
        for k in G:
            p = f"{OUT}/{k}.json"
            o = json.load(open(p, encoding="utf-8"))["s"] if os.path.exists(p) else {}
            for c in G[k]:
                if o.get(c, {}).get("b"):
                    G[k][c]["b"] = o[c]["b"]
    n = sum(dump(f"{OUT}/{k}.json", {"q": [lab(x) for x in show], "s": v}) for k, v in G.items())
    S8 = {c: {k: a if k == "b" else a[-SCR:] for k, a in v.items()} for c, v in S.items()}
    F = {c: x for c, x in ((c, brief(v, SCR)) for c, v in S8.items()) if x}
    n += dump(f"{OUT}/screen.json", {"q": lab(show[-1]), "k": BK, "s": F, "h": {c: x for c, x in ((c, trend(v)) for c, v in S8.items()) if x}})
    print(f"OK 財報 {lab(show[0])}～{lab(show[-1])}：{len(S)} 家，更新 {n} 個檔")
    return len(S)


def main():
    y, q = newest()
    dl = deadline(y, q)
    todo = [k for k in (back(y, q, n) for n in range(NEED)) if load_q(*k) is None]
    late = dt.timedelta(1) <= TODAY - dl <= dt.timedelta(3)
    if (y, q) not in todo and (os.environ.get("FIN_FORCE") == "1" or late or (TODAY <= dl + dt.timedelta(6) and TODAY.weekday() in (0, 3))):
        todo.insert(0, (y, q))
    if not todo and glob.glob(f"{OUT}/*.json"):
        print("財報：不用更新")
        return
    ok = [k for k in todo if update(*k)]
    if ok or not glob.glob(f"{OUT}/*.json"):
        build(y, q)
    keep = {f"{a}Q{b}.json" for a, b in (back(y, q, n) for n in range(NEED))}
    for f in glob.glob(f"{RAW}/*.json"):                             # 用不到的舊季刪掉
        if os.path.basename(f) not in keep:
            os.remove(f)


if __name__ == "__main__":
    main()
