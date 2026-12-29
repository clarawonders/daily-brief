#!/usr/bin/env python3
"""大客戶、持股連動、國際同業最近一個交易日的漲跌 → data/rel-px.json，畫面由 cust-px.js 標在個股旁邊（核心策略、我的自選、個股總覽）。
名稱要和 data/relations.json 一樣；新增對方時在 SY 補 Yahoo 代號和英文名片段。台股用網站自己的收盤價，寫在 TWN。
英文名片段是防呆：Yahoo 回的公司名對不上就不採用，印出來讓人改，避免標到別家公司。
沒有上市或查不到的（長鑫存儲、新光電工、宇樹科技、BDI 指數）不列。日立能源、三星代工、英特爾代工這種是母公司的股價。
還在盤中的那一天不算，只用已收盤的。只存漲跌幅和日期，不存股價。
輸出 {"at": 更新時間, "p": {名稱: [漲跌 %, 日期]}, "r": {台股代號: {名稱: [近半年, 近一年關聯度]}}}；
r 只列達標的（兩段時間都到 MIN）：同業挑最高的一家顯示，持股連動候選（relations.json 的 x）達標才顯示。算法見 corr()。抓失敗的沿用上次，超過 7 天畫面就不顯示。
執行：news.yml（台北早上，美股剛收）和 daily-trade.yml（亞股收盤後）。只看漲跌，不代表台股會跟。"""
import datetime as dt
import json
import os
import re
import sys
import time

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{R}/data/rel-px.json"
SY = {k: v.split("|") for k, v in {
    "輝達": "NVDA|nvidia", "Google": "GOOGL|alphabet", "鎧俠": "285A.T|kioxia", "Bloom Energy": "BE|bloom", "Credo": "CRDO|credo", "AWS": "AMZN|amazon", "Amazon LEO": "AMZN|amazon", "SpaceX": "SPCX|space", "AST SpaceMobile": "ASTS|ast",
    "博通": "AVGO|broadcom", "波音": "BA|boeing", "微軟": "MSFT|microsoft", "Tesla": "TSLA|tesla", "Tesla 機器人": "TSLA|tesla", "滬電股份": "002463.SZ|wus", "CrowdStrike": "CRWD|crowdstrike", "Palo Alto": "PANW|palo", "Fortinet": "FTNT|fortinet",
    "美光": "MU|micron", "SK 海力士": "000660.KS|hynix", "三星記憶體": "005930.KS|samsung", "三星代工": "005930.KS|samsung", "SanDisk": "SNDK|sandisk", "Ibiden": "4062.T|ibiden", "味之素": "2802.T|ajinomoto", "三星電機": "009150.KS|samsung", "三星電機 MLCC": "009150.KS|samsung",
    "Panasonic": "6752.T|panasonic", "生益科技": "600183.SS|shengyi", "斗山": "000150.KS|doosan", "Resonac": "4004.T|resonac", "日東紡": "3110.T|nitto", "旭化成": "3407.T|asahi", "勝宏科技": "300476.SZ|victory", "深南電路": "002916.SZ|shennan", "TTM": "TTMI|ttm",
    "Vertiv": "VRT|vertiv", "英維克": "002837.SZ|envicool", "nVent": "NVT|nvent", "Lumentum": "LITE|lumentum", "Coherent": "COHR|coherent", "中際旭創": "300308.SZ|innolight", "新易盛": "300502.SZ|eoptolink", "AAOI": "AAOI|applied opto", "IQE": "IQE.L|iqe", "AXT": "AXTI|axt",
    "Skyworks": "SWKS|skyworks", "Qorvo": "QRVO|qorvo", "信越化學": "4063.T|shin-etsu", "SUMCO": "3436.T|sumco", "Siltronic": "WAF.DE|siltronic", "英特爾代工": "INTC|intel", "中芯國際": "688981.SS|semiconductor manufacturing", "格羅方德": "GFS|globalfoundries", "Amkor": "AMKR|amkor",
    "長電科技": "600584.SS|jcet", "通富微電": "002156.SZ|tongfu", "Marvell": "MRVL|marvell", "Arm": "ARM|arm", "Synopsys": "SNPS|synopsys", "高通": "QCOM|qualcomm", "應用材料": "AMAT|applied materials", "科林研發": "LRCX|lam research", "東京威力": "8035.T|tokyo electron", "ASML": "ASML|asml",
    "Disco": "6146.T|disco", "BESI": "BESI.AS|semiconductor", "韓美半導體": "042700.KS|hanmi", "FormFactor": "FORM|formfactor", "Technoprobe": "TPRO.MI|technoprobe", "愛德萬": "6857.T|advantest", "泰瑞達": "TER|teradyne", "美超微": "SMCI|super micro", "戴爾": "DELL|dell",
    "Amphenol": "APH|amphenol", "TE Connectivity": "TEL|te connectivity", "立訊精密": "002475.SZ|luxshare", "Eaton": "ETN|eaton", "MPS": "MPWR|monolithic", "村田製作所": "6981.T|murata", "太陽誘電": "6976.T|taiyo", "TDK": "6762.T|tdk", "Vishay": "VSH|vishay", "Arista": "ANET|arista",
    "思科": "CSCO|cisco", "Ciena": "CIEN|ciena", "Rocket Lab": "RKLB|rocket lab", "舜宇光學": "2382.HK|sunny", "京東方": "000725.SZ|boe", "LG Display": "034220.KS|lg display", "TCL 華星": "000100.SZ|tcl", "GE Vernova": "GEV|vernova", "西門子能源": "ENR.DE|siemens energy",
    "日立能源": "6501.T|hitachi", "現代電氣": "267260.KS|hyundai", "Prysmian": "PRY.MI|prysmian", "住友電工": "5802.T|sumitomo electric", "古河電工": "5801.T|furukawa", "發那科": "6954.T|fanuc", "安川電機": "6506.T|yaskawa", "哈默納科": "6324.T|harmonic", "THK": "6481.T|thk",
    "DMG 森精機": "6141.T|dmg", "AeroVironment": "AVAV|aerovironment", "Kratos": "KTOS|kratos", "洛克希德馬丁": "LMT|lockheed", "First Solar": "FSLR|first solar", "隆基": "601012.SS|longi", "通威": "600438.SS|tongwei", "馬士基": "MAERSK-B.CO|m.*rsk", "赫伯羅特": "HLAG.DE|hapag",
    "中遠海控": "601919.SS|cosco", "以星": "ZIM|zim", "寶鋼": "600019.SS|baoshan", "浦項": "005490.KS|posco", "新日鐵": "5401.T|nippon steel", "巴斯夫": "BAS.DE|basf", "陶氏": "DOW|dow", "LG 化學": "051910.KS|lg chem",
    "泰達電": "DELTA.BK|delta", "工業富聯": "601138.SS|foxconn", "鵬鼎控股": "002938.SZ|avary", "環旭電子": "601231.SS|universal scientific", "亞翔集成": "603929.SS|l ?& ?k|suzhou"}.items()}
TWN = {"台積電先進封裝": "台積電", "萊德光電": "萊德光電-KY"}          # 對方是台股、名稱不同的；名稱相同的自動對


MIN = .3          # 關聯度門檻：海外和台股有時差、市場不同，數字天生比兩檔台股之間低；要更嚴就調高


def chart(sym):
    """(漲跌 %, 日期, 公司名, {日期: 收盤}, 是否亞洲)；只用已收盤的日線"""
    import requests
    err = ""
    for k in range(3):
        try:
            r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}", params={"range": "1y", "interval": "1d"}, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
            if r.status_code == 404:
                return "查無代號"
            r.raise_for_status()
            return parse(r.json()["chart"]["result"][0], time.time())
        except Exception as e:
            err = f"{type(e).__name__} {str(e)[:60]}"; time.sleep(1.5 * (k + 1))
    return err


def parse(x, now):
    m = x["meta"]; off = m.get("gmtoffset", 0)
    day = lambda t: dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date().isoformat()
    b = {day(t): c for t, c in zip(x.get("timestamp") or [], x["indicators"]["quote"][0]["close"]) if c}
    end = (((m.get("currentTradingPeriod") or {}).get("regular")) or {}).get("end")
    if end and now < end + 600:                       # 今天還沒收盤：不用今天的
        b.pop(day(end), None)
    d = sorted(b)
    if len(d) < 2:
        return "日線不夠"
    return round((b[d[-1]] / b[d[-2]] - 1) * 100, 2), d[-1], m.get("longName") or m.get("shortName") or "", b, off >= 7 * 3600


def taiwan(names):
    P = json.load(open(f"{R}/data/prices.json", encoding="utf-8")); s = open(f"{R}/revenue-trade.js", encoding="utf-8").read()
    code = {v[4].rstrip("*"): c for c, v in json.JSONDecoder().raw_decode(s[s.index("{"):])[0]["v"].items()}
    out = {}
    for n in names:
        a = P["c"].get(code.get(TWN.get(n, n), "")) or []
        if len(a) > 1 and a[-1] and a[-2]:
            out[n] = [round((a[-1] / a[-2] - 1) * 100, 2), P["dates"][-1]]
    return out


def corr(P, pairs, H):
    """pairs = {代號: [對方…]}，H = {對方: ({日期: 收盤}, 是否亞洲)} → {代號: {對方: [近半年, 近一年]}}，只回傳達標的。
    台股每天漲跌先扣掉全市場中位數，免得大盤一起漲跌就算有關聯。
    時差：歐美用前一晚收盤對台股當天；亞洲用當天，另外也試前一天（泰股比台股晚收），取較高的。"""
    import bisect
    import statistics as st
    D, C = P["dates"], P["c"]; n = len(D)
    ret = lambda a: [None] + [y / x - 1 if x and y and abs(y / x - 1) < .115 else None for x, y in zip(a, a[1:])]     # 超過漲跌幅限制＝減資、除權，不算
    allr = [ret(a) for a in C.values() if len(a) == n]
    med = [None] + [st.median([r[i] for r in allr if r[i] is not None] or [0]) for i in range(1, n)]
    asof = {}

    def fr(name, same):                               # 對方在兩個台股交易日之間的漲跌
        if (name, same) not in asof:
            h = H[name][0]; ds = sorted(h); lv = []
            for d in D:
                i = (bisect.bisect_right if same else bisect.bisect_left)(ds, d)
                lv.append(h[ds[i - 1]] if i else None)
            asof[name, same] = [None] + [y / x - 1 if x and y else None for x, y in zip(lv, lv[1:])]
        return asof[name, same]

    def one(t, f, w):
        z = [(a - m, b) for a, m, b in list(zip(t, med, f))[-w:] if a is not None and b is not None]
        if len(z) < w * .8:
            return None
        try:
            return st.correlation(*zip(*z))
        except st.StatisticsError:
            return None

    out, seen = {}, []
    for c, ns in pairs.items():
        a = C.get(c) or []
        if len(a) != n:
            continue
        t = ret(a)
        for name in ns:
            if name not in H:
                continue
            best = None
            for same in ((True, False) if H[name][1] else (False,)):
                f = fr(name, same); v = [one(t, f, 120), one(t, f, 240)]
                if None not in v and (best is None or min(v) > min(best)):
                    best = v
            if best:
                seen.append((c, name, best))
                if min(best) >= MIN:
                    out.setdefault(c, {})[name] = [round(x, 2) for x in best]
    return out, seen


def main(chart=chart):
    rel = json.load(open(f"{R}/data/relations.json", encoding="utf-8"))
    use = {q[0] for g in "sex" for v in rel.get(g, {}).values() for q in v} | {n for v in rel["g"].values() for n in v}
    try:
        js = json.load(open(OUT, encoding="utf-8")); old, oldr = js["p"], js.get("r") or {}
    except Exception:
        old, oldr = {}, {}
    p = {n: v for n, v in old.items() if n in use}
    tw = taiwan(use - set(SY)); p.update(tw)
    miss = sorted(use - set(SY) - set(tw))
    sy = {}
    for n in SY:
        if n in use:
            sy.setdefault(SY[n][0], []).append(n)
    t0, ok, bad, H = time.time(), 0, [], {}
    for i, (s, ns) in enumerate(sy.items(), 1):
        x = chart(s); want = SY[ns[0]][1]
        if isinstance(x, str):
            bad.append(f"{ns[0]} {s}：{x}")
        elif x[2] and not re.search(want, x[2], re.I):
            bad.append(f"{ns[0]} {s}：名稱是 {x[2]}，不採用")
            for n in ns:
                p.pop(n, None)
        else:
            ok += 1
            for n in ns:
                p[n] = [x[0], x[1]]; H[n] = (x[3], x[4])
        if i % 10 == 0 or i == len(sy):
            print(f"[{i}/{len(sy)}] {'█' * (i * 20 // len(sy)):<20} {i * 100 // len(sy):3}%　約剩 {(time.time() - t0) / i * (len(sy) - i):.0f} 秒", flush=True)
        time.sleep(.4 if chart is globals()["chart"] else 0)
    for b in bad:
        print("  [提醒]", b, flush=True)
    if miss:
        print("  沒有股價可對：", "、".join(miss), flush=True)
    r = oldr
    try:
        th = json.load(open(f"{R}/groups.json", encoding="utf-8"))["themes"]; pairs = {}
        for g, cs in th.items():
            for c in cs:
                pairs.setdefault(c, []).extend(n for n in rel["g"].get(g, []) if n not in pairs.get(c, []))
        cand = {c: [q[0] for q in v] for c, v in rel.get("x", {}).items()}
        for c, v in cand.items():
            pairs.setdefault(c, []).extend(n for n in v if n not in pairs[c])
        r, seen = corr(json.load(open(f"{R}/data/prices.json", encoding="utf-8")), pairs, H)
        for c, v in oldr.items():                     # 這次沒抓到的對方沿用上次
            for n, k in v.items():
                if n not in H and n in pairs.get(c, []):
                    r.setdefault(c, {})[n] = k
        print(f"股價關聯度（門檻 {MIN}，近半年／近一年）：算了 {len(seen)} 組，達標 {sum(map(len, r.values()))} 組、{len(r)} 檔", flush=True)
        for c, n, v in seen:
            if n in cand.get(c, []) or c in ("2408", "2344", "8299"):
                print(f"  {c} {n} {v[0]:.2f}／{v[1]:.2f} {'達標' if min(v) >= MIN else '不顯示'}", flush=True)
    except Exception as e:
        print("  [提醒] 關聯度沒算成，沿用上次：", type(e).__name__, str(e)[:100], flush=True)
    at = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"at": at, "p": p, "r": r}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"對方股價：國外 {ok}／{len(sy)}，台股 {len(tw)}", flush=True)


if __name__ == "__main__":
    main()
