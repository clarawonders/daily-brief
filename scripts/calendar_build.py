#!/usr/bin/env python3
"""事件日曆自動更新：把盤前速覽的日程、公司法說會公告、固定日程併起來，並算出事件後加權、相關族群、個股的漲跌。
讀：watch.js（手動清單，不會改它）、data/alert.json（重大事件，alert_watch.py 偵測或人工寫的）、data/event-notes.json（事件結果，event_notes.py 產生）、data/calendar-fixed.json、brief/*.json、news/*.json、data/index.json、sector-index.js、data/prices.json、groups.json
寫：calendar-auto.js（網頁用）、data/calendar-auto.json（累積紀錄：舊新聞刪掉後事件和漲跌還在）

漲跌算法：基準＝事件前最後一個收盤。「當天」＝第一個能反應的交易日，「5 日」＝連當天算第 5 個交易日的收盤。
台股收盤後才發生的事（美國數據、美國聽證、下午的法說會）從下一個交易日算起。"""
import datetime as dt, glob, json, os, re, subprocess
import story                                       # 追蹤主線的關鍵日期（data/storylines.json）

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 事件文字／標籤 → 族群指數名稱（由上往下比對，最多取 2 個）
GROUPS = [
    (r"記憶體模組|記憶體控制|點序|eMMC", "記憶體模組／控制"), (r"記憶體|DRAM|HBM|NAND|美光|南亞科|華邦電|旺宏", "記憶體 IC／製造"),
    (r"資安|PQC|後量子", "資安軟體／服務（含 PQC）"), (r"ABF|載板|欣興|景碩|南電", "ABF 載板"), (r"CCL|銅箔基板|台光電|聯茂|台燿", "CCL 銅箔基板"),
    (r"玻纖", "玻纖布／電子材料"), (r"PCB", "PCB 硬板"), (r"散熱|奇鋐|雙鴻", "散熱"), (r"光通訊|光收發|矽光子|CPO|光模組|光纖", "光收發／光被動"),
    (r"矽晶圓|環球晶", "矽晶圓"), (r"晶圓代工|台積電|聯電", "晶圓代工"), (r"封測|日月光|京元電", "封測"), (r"先進封裝|CoWoS|弘塑", "先進封裝設備"),
    (r"探針卡|測試介面|旺矽|穎崴|精測", "探針卡／測試介面"), (r"ASIC|矽智財", "IC 設計：ASIC／IP"), (r"聯發科|IC 設計", "IC 設計：手機／網通／介面"),
    (r"AI ?伺服器|輝達|鴻海|廣達|緯創|緯穎|仁寶|華碩|AI ?晶片|AI ?算力|出口管制", "AI 伺服器代工"), (r"工業電腦|邊緣 ?AI", "工業電腦／邊緣 AI"),
    (r"電源|BBU", "電源供應／BBU"), (r"被動元件|MLCC", "被動元件"), (r"網通", "網通設備"), (r"低軌|衛星|SpaceX", "低軌衛星／太空"),
    (r"光學鏡頭|大立光|玉晶光", "光學鏡頭"), (r"面板", "面板"), (r"重電|電力設備", "重電／電力設備"), (r"機器人|自動化|Optimus", "機器人／自動化"),
    (r"工具機", "工具機"), (r"軍工|無人機|航太", "軍工／無人機／航太"), (r"太陽能", "太陽能"), (r"貨櫃", "貨櫃航運"), (r"散裝", "散裝航運"),
    (r"航空", "航空"), (r"金控|金融|銀行", "金控"), (r"營建", "營建"), (r"鋼鐵", "鋼鐵"), (r"塑化|台塑", "塑化"), (r"電線|電纜", "電線電纜"), (r"生技|新藥", "新藥生技"),
]
KIND = [(r"FOMC|聯準會利率", "FOMC"), (r"CPI", "美國 CPI"), (r"非農", "美國非農"), (r"台指期.*結算", "台指期結算"), (r"月營收公布", "月營收"),
        (r"法說|法人說明會|投資人座談", "法說會"), (r"休市", "休市"), (r"財報", "財報"), (r"CES|COMPUTEX|電腦展|GTC|MWC|SEMICON|半導體展", "展會"), (r"出口管制|設備管制|稀土管制|遠端存取|貿易休戰|法案|聽證|授權審查|問詢|關稅", "政策")]
# 美股財報：公司 → (大約台北日期，之後每季 +91 天；標題裡的寫法；相關族群；1＝美股開盤前公布)
USE = {"ASML": ("2027-01-27", r"ASML|阿斯麥|艾司摩爾", "晶圓代工", 1), "微軟": ("2027-01-28", r"微軟|Microsoft", "AI 伺服器", 0), "Meta": ("2027-01-28", r"Meta", "AI 伺服器", 0),
       "特斯拉": ("2027-01-28", r"特斯拉|Tesla", "機器人", 0), "蘋果": ("2027-01-29", r"蘋果|Apple", "光學鏡頭", 0), "超微": ("2027-02-03", r"超微(?!電腦)|AMD", "AI 伺服器", 0),
       "Alphabet": ("2027-02-04", r"Alphabet|Google|谷歌", "AI 伺服器", 0), "亞馬遜": ("2027-02-05", r"亞馬遜|Amazon", "AI 伺服器", 0),
       "輝達": ("2027-02-25", r"輝達|英偉達|NVIDIA", "AI 伺服器", 0), "博通": ("2027-03-11", r"博通|Broadcom", "ASIC、光通訊", 0), "美光": ("2027-03-19", r"美光|Micron", "記憶體", 0)}
US = r"參院|眾院|參議院|眾議院|聽證|Nasdaq|那斯達克|美股|高盛|聯準會|10-Q|Fed|盤後生效"      # 美國時間或台股盤後發生 → 台股隔天才反應
SYN = [("那斯達克", "nasdaq"), ("納斯達克", "nasdaq"), ("輝達", "nvidia")]


def jload(p, d=None):
    try:
        return json.load(open(f"{R}/{p}", encoding="utf-8"))
    except Exception:
        return d


def jsobj(p):
    t = open(f"{R}/{p}", encoding="utf-8").read()
    return json.JSONDecoder().raw_decode(t[t.index("=") + 1:].lstrip())[0]


def watch():
    """手動清單 watch.js 是 JS 寫法，用 node 讀"""
    try:
        r = subprocess.run(["node", "-e", "const s=require('fs').readFileSync(process.argv[1],'utf8');console.log(JSON.stringify(new Function(s+';return WATCH')()))", f"{R}/watch.js"],
                           capture_output=True, text=True, timeout=60, check=True)
        return json.loads(r.stdout)
    except Exception as e:
        print(f"[提醒] watch.js 讀取失敗，手動事件這次不算漲跌：{e}")
        return []


def kind(t):
    return next((k for p, k in KIND if re.search(p, t)), "其他")


def words(t):
    t = re.sub(r"（[^）]*）", "", t).lower()
    for a, b in SYN:
        t = t.replace(a.lower(), f" {b} ")
    w = set(re.findall(r"[a-z]+|\d+", t))
    for s in re.findall(r"[\u4e00-\u9fff]+", t):
        w |= {s[i:i + 2] for i in range(len(s) - 1)}
    return w


def same(a, b):
    """同一件事？日期差 2 天內（只知道月份的看同月）且用字重疊一半以上"""
    pa, pb = a.get("p", "d"), b.get("p", "d")
    if pa == pb == "d":
        gap = abs((dt.date.fromisoformat(a["d"]) - dt.date.fromisoformat(b["d"])).days)
        ka, kb = a.get("k") or kind(a["t"]), b.get("k") or kind(b["t"])
        if ka == kb and ka in ("FOMC", "美國 CPI", "美國非農", "台指期結算", "月營收") and gap <= 2:
            return True
        if gap > 2:
            return False
    elif a["d"][:7] != b["d"][:7] and a["d"][:4] != b["d"][:4]:
        return False
    x, y = words(a["t"]), words(b["t"])
    n = len(x & y)
    m = min(len(x), len(y))
    return m > 1 and n >= min(3, m) and n >= .5 * m


def when(s, base):
    """12/21、1/6-1/9、1 月中、1Q27、1H27 → 日期欄位；看不懂回傳 None"""
    def md(m, d):
        x = dt.date(base.year, int(m), int(d))
        return x if x >= base - dt.timedelta(days=60) else x.replace(year=x.year + 1)
    s = s.strip()
    try:
        m = re.fullmatch(r"(\d{1,2})/(\d{1,2})(?:\s*[-–~～至]\s*(?:(\d{1,2})/)?(\d{1,2}))?", s)
        if m:
            a = md(m[1], m[2])
            if not m[4]:
                return {"d": str(a)}
            b = dt.date(a.year, int(m[3] or m[1]), int(m[4]))
            b = b if b >= a else b.replace(year=b.year + 1)
            return {"d": str(a), "e": str(b)}
        m = re.fullmatch(r"(?:(20\d\d)\s*年\s*)?(\d{1,2})\s*月\s*([上中下]旬|初|中|底|中旬)?", s)
        if m:
            a = dt.date(int(m[1]), int(m[2]), 1) if m[1] else md(m[2], 28)
            return {"d": str(a)[:7], "p": "m", "label": s}
        m = re.fullmatch(r"([1-4])Q(\d\d)", s) or re.fullmatch(r"([12])H(\d\d)", s)
        if m:
            q = int(m[1]) * 3 - 2 if "Q" in s else int(m[1]) * 6 - 5
            return {"d": f"20{m[2]}-{q:02d}", "p": "m", "label": s}
        m = re.fullmatch(r"(20\d\d)\s*年?", s)
        if m:
            return {"d": m[1], "p": "y", "label": m[1] + " 年"}
    except ValueError:
        pass
    return None


def eid(e):
    return e["d"] + "|" + e["t"]


def collect():
    """自動來源：速覽日程、法說會公告"""
    out = []
    for f in sorted(glob.glob(f"{R}/brief/20*.json")):
        b = jload(os.path.relpath(f, R)) or {}
        if not re.fullmatch(r"20\d\d-\d\d-\d\d", b.get("d", "")):
            continue
        base = dt.date.fromisoformat(b["d"])
        for x in b.get("cal") or []:
            w = when(x[0], base) if len(x) == 4 else None
            if not w:
                continue
            e = {**w, "t": x[2], "g": x[3], "s": "速覽", "k": kind(x[2]), "ref": f"brief2.html?d={b['d']}", "from": f"{base.month}/{base.day}"}
            if x[1] in ("前", "後"):
                e["label"] = x[0] + x[1]
            out.append(e)
    for f in sorted(glob.glob(f"{R}/news/20*.json")):
        n = jload(os.path.relpath(f, R)) or {}
        base = dt.date.fromisoformat(os.path.basename(f)[:10])
        for x in n.get("mo") or []:
            w = when(x["dd"], base) if x.get("y") == "法說會" and x.get("dd") else None
            if not w:
                continue
            nm = x["t"].split("：")[0].rstrip("*")
            m = re.search(r"時間[^\d]{0,4}(\d{1,2})\s*時\s*(\d{1,2})", x.get("dx") or "")
            e = {**w, "t": f"{nm} 法說會", "g": nm, "c0": x["c0"], "s": "公告", "k": "法說會", "ref": x.get("u", ""), "from": f"{base.month}/{base.day}"}
            if m:
                e["tm"] = f"{int(m[1]):02d}:{m[2].zfill(2)}"
            if not m or int(m[1]) * 60 + int(m[2]) >= 13 * 60:
                e["ac"] = 1
            out.append(e)
    return out


def alerts(A):
    """重大事件（data/alert.json）：那邊過幾天就清掉，這裡留著（頁面的「大事紀」），事後才看得到漲跌。日期、標題以第一次看到的為準；還在效期內卻從清單消失＝誤報被刪，日曆也拿掉"""
    J = jload("data/alert.json")
    if not isinstance(J, dict) or not isinstance(J.get("list"), list):
        return A                                       # 讀不到就照舊
    L = {x["id"]: x for x in J["list"] if x.get("id") and x.get("t") and x.get("at")}
    today = str((dt.datetime.utcnow() + dt.timedelta(hours=8)).date())
    full = sum(1 for x in L.values() if x.get("auto") and x.get("c") != "原物料" and x.get("until", "") >= today) >= 3      # 自動的最多 3 則，被擠掉的不算誤報
    A = [e for e in A if not e.get("aid") or e["aid"] in L or e.get("until", "") < today or (full and e.get("auto"))]
    for i, x in L.items():
        m = {"sm": ([x["s"]] if isinstance(x.get("s"), str) else x.get("s") or [""])[0], "src": x.get("src") or [], "until": x.get("until", "")}
        o = next((e for e in A if e.get("aid") == i), None)
        if o:
            o.update(m)
            if not x.get("auto"):
                o.pop("auto", None)                    # 人工查證過就拿掉「自動整理」
            continue
        d, tm = x.get("d") or x["at"][:10], x.get("h") or x["at"][11:16]
        g = "塑化、貨櫃航運" if re.search(r"伊朗|以色列|荷[莫姆]茲|中東|沙烏地|葉門", x["t"]) else "全市場"
        g = {"原油": "塑化、航空", "銅": "電線電纜、銅箔基板", "鋁": "鋼鐵", "鎳": "鋼鐵", "鋼鐵": "鋼鐵", "貨櫃運價": "貨櫃航運", "BDI": "散裝航運", **{x + "線": "貨櫃航運" for x in ("美西", "美東", "歐洲", "地中海")}}.get(x.get("n"), "全市場") if x.get("c") == "原物料" else g
        A.append({"d": d, "t": x["t"], "g": g, "s": "突發", "k": "原物料" if x.get("c") == "原物料" else "重大事件", "aid": i, **m, **({"n": x["n"]} if x.get("n") else {}), **({"auto": 1} if x.get("auto") else {}), **({"ac": 1} if tm >= "13:30" else {})})
    return A


class Px:
    """收盤資料：加權、族群、個股"""
    def __init__(s):
        s.tw = (jload("data/index.json") or {}).get("t", {})
        s.S = jsobj("sector-index.js")
        P = jload("data/prices.json") or {"dates": [], "c": {}}
        s.pd, s.pc = P["dates"], P["c"]
        s.days = sorted(s.tw)
        s.member = {}
        for g, c in (jload("groups.json") or {}).get("themes", {}).items():
            for x in c:
                s.member.setdefault(x, []).append(g)

    def start(s, d, ac):
        """第一個能反應的交易日；還沒到就回傳 None"""
        return next((x for x in s.days if x > d or (x == d and not ac)), None)

    def move(s, dates, vals, t0):
        if t0 not in dates:
            return None
        i = dates.index(t0)
        if i < 1 or i >= len(vals) or not vals[i - 1] or not vals[i]:
            return None
        f = lambda j: round((vals[j] / vals[i - 1] - 1) * 100, 1) if j < len(vals) and vals[j] else None
        return [f(i), f(i + 4)]

    def react(s, e):
        if e.get("p", "d") != "d" or e.get("k") in ("休市", "月營收"):
            return None
        t0 = s.start(e["d"], e.get("ac"))
        i = s.move(s.days, [s.tw[x] for x in s.days], t0) if t0 else None
        if not i:
            return None
        r = {"t0": t0, "i": i}
        g = [x for x in groups(e, s) if x in s.S["g"]]
        gg = [[x, *m] for x in g if (m := s.move(s.S["dates"], s.S["g"][x]["x"], t0))]
        if gg:
            r["g"] = gg
        if e.get("c0") in s.pc and (m := s.move(s.pd, s.pc[e["c0"]], t0)):
            r["s"] = [e["g"], *m]
        return r


def groups(e, px):
    if e.get("c0"):
        return px.member.get(e["c0"], [])[:2]
    if e.get("g") in ("全市場", "美股大盤", "多族群"):
        return []
    out = []
    for txt in (e.get("g") or "", e["t"]):            # 先看標籤，標籤對不到再看標題
        for p, n in GROUPS:
            if re.search(p, txt) and n not in out:
                out.append(n)
        if out:
            break
    return out[:2]


def us_window(n, today):
    """這家公司接下來一次財報的大約日期（前後 14 天算同一次）"""
    c = dt.date.fromisoformat(USE[n][0])
    while c + dt.timedelta(days=14) < today:
        c += dt.timedelta(days=91)
    return c


def us_earnings(A, today):
    """已知日期的列成確切日期；下一次還沒公布的先寫大約時間"""
    K = jload("data/us-earnings.json", {}) or {}
    out = []
    for n, (_, rx, g, pre) in USE.items():
        e = {"t": f"{n} 財報", "n": n, "k": "美股財報", "g": f"{n}、{g}", "s": "固定", **({"ac": 1} if pre else {})}
        c, days = us_window(n, today), set(K.get(n) or [])
        near = lambda d: abs((dt.date.fromisoformat(d) - c).days) <= 14
        if not any(near(d) for d in days):              # 速覽日程裡有寫日期的也算（美國日期，盤後公布 → 台北隔天）
            hit = [x["d"] for x in A if x.get("p", "d") == "d" and re.search(rx, x["t"]) and re.search("財報|業績", x["t"]) and near(x["d"])]
            days |= {str(dt.date.fromisoformat(d) + dt.timedelta(days=0 if pre else 1)) for d in hit[-1:]}
        out += [{**e, "d": d} for d in sorted(days)]
        if not any(near(d) for d in days):
            out.append({**e, "d": str(c)[:7], "p": "m", "label": f"約 {c.month} 月{'上中下'[min(2, (c.day - 1) // 10)]}旬（日期未公布）"})
    return out


def stats(evs, rx, px):
    """各類事件後加權的表現；平常＝同期間所有交易日"""
    v = [px.tw[x] for x in px.days]
    first = min((r["t0"] for r in rx.values()), default="9")
    base = [abs(v[i] / v[i - 1] - 1) * 100 for i in range(1, len(v)) if px.days[i] >= first]
    by = {}
    for e in evs:
        r = rx.get(eid(e))
        if r and e.get("k") in ("FOMC", "美國 CPI", "美國非農", "台指期結算"):
            by.setdefault(e["k"], []).append(r["i"])
    out = []
    for k, L in by.items():
        a, b = [x[0] for x in L], [x[1] for x in L if x[1] is not None]
        if len(a) >= 3 and b:
            out.append({"k": k, "n": len(a), "abs": round(sum(map(abs, a)) / len(a), 1), "up": sum(x > 0 for x in a),
                        "n5": len(b), "up5": sum(x > 0 for x in b), "avg5": round(sum(b) / len(b), 1)})
    return {"base": round(sum(base) / len(base), 1) if base else None, "from": first, "rows": sorted(out, key=lambda x: -x["abs"])}


def main():
    W = watch()
    F = (jload("data/calendar-fixed.json") or {}).get("events", [])
    st = jload("data/calendar-auto.json", {}) or {}
    A = list(st.get("e", []))
    for e in collect():                                # 累積：同一件事只留一筆，日期或出處用最新的
        o = next((x for x in A if not x.get("aid") and same(x, e) and x.get("c0") == e.get("c0")), None)
        if o:
            fr = o["from"].split("、")
            keep = "、".join(fr if e["from"] in fr else fr + [e["from"]])
            o.clear(); o.update(e); o["from"] = keep
        else:
            A.append(e)
    A = alerts(A)
    F = F + [{"k": kind(e["t"]), **e} for e in story.dates()]
    F = F + us_earnings(A, (dt.datetime.utcnow() + dt.timedelta(hours=8)).date())
    px = Px()
    M, evs, used = {}, [], set()
    for e in W:                                        # 手動清單優先；和固定日程重複時沿用固定日程的類別與時間
        k = kind(e["t"])
        f = next((x for x in F if same(e, {**x})), None)
        if f:
            used.add(eid(f)); k = f["k"]
        x = {**e, "k": k, "c0": None}
        if f and f.get("p", "d") == "d" and e["p"] == "d":
            x["_d"], x["ac"] = f["d"], f.get("ac")
        elif re.search(US, e["t"]) and "台北" not in e["t"]:
            x["ac"] = 1
        M[eid(e)] = k
        evs.append(x)
    auto = [x for x in F if eid(x) not in used]
    auto = [{**x, "s": x.get("s") or "固定"} for x in auto]
    for e in A:
        if e.get("aid"):
            continue                                   # 已發生的大事另外放在 x，不混進行程
        if any(same(e, x) for x in W) or (not e.get("c0") and any(same(e, x) for x in F)):
            continue
        auto.append({**e, **({"ac": 1} if re.search(US, e["t"]) and not e.get("c0") else {})})
    big = [dict(e) for e in A if e.get("aid")]
    evs += auto + big
    old, rx = st.get("r", {}), {}
    for e in evs:
        i = eid(e)
        if i in old and old[i]["i"][1] is not None:    # 5 日已算完的就固定下來
            rx[i] = old[i]
            continue
        r = px.react({**e, "d": e.get("_d", e["d"])}) or old.get(i)
        if r:
            rx[i] = r
    for e in auto + big:                               # 頁面顯示用的相關族群
        g = groups(e, px)
        if g:
            e["gs"] = g
    try:                                               # 還沒開的法說會：值得看的公司標 w＝近 3 個月營收平均年增、wr＝順序（盤前速覽「今天法說會」用）
        import named
        now = (dt.datetime.utcnow() + dt.timedelta(hours=8)).date()
        y = named.months(); nw = named.watch(y)
        for e in auto:
            if e.get("k") == "法說會" and e.get("c0") in nw and e["d"] >= str(now):
                e["wr"] = nw[e["c0"]]
                e["w"] = round(sum(y[e["c0"]]) / len(y[e["c0"]])) if e["c0"] in y else None
    except Exception as err:
        print(f"法說會標記沒做成（不影響日曆）：{str(err)[:100]}")
    N = jload("data/event-notes.json", {}) or {}         # 事後的一句結果和連結
    ns = {eid(e): {k: N[eid(e)][k] for k in ("s", "l") if N[eid(e)].get(k)} for e in evs if eid(e) in N}
    s = jload("data/site-status.json", {}) or {}
    out = {"at": px.days[-1], "e": sorted(auto, key=lambda x: x["d"]), "x": sorted(big, key=lambda x: x["d"]), "k": M, "r": rx, "n": ns, "st": stats(evs, rx, px), "site": s}
    dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
    open(f"{R}/data/calendar-auto.json", "w", encoding="utf-8").write(dump({"e": A, "r": rx}))
    open(f"{R}/calendar-auto.js", "w", encoding="utf-8").write("window.CAL=" + dump(out) + ";\n")
    print(f"手動 {len(W)}、固定 {len(F)}、自動 {len(A)} → 頁面新增 {len(auto)} 件，有漲跌的 {len(rx)} 件（資料到 {px.days[-1]}）")


if __name__ == "__main__":
    main()
