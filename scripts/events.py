#!/usr/bin/env python3
"""今日指標性事件：用官方交易資料與重大訊息，依固定規則找出當天值得注意的事，寫入 data/events.json，給 digest.py 放進首頁盤後精華。
不做判斷、不讀新聞，全部是規則：

  權值股大漲跌   市值前 50 大，漲跌幅 ≥ 5%（或漲跌停）
  爆量           成交值 ≥ 10 億且 ≥ 近 20 日平均 3 倍；成交值歷史未滿 10 天前，改用「新進成交值前 100 名（前 5 天都不在榜上）」
  大型股創高／新低 市值前 100 大，收盤創近 250 個交易日新高或新低
  法人異常買賣   外資單日買賣超 ≥ 20 億、投信 ≥ 5 億，且是自己近 20 日平均的 3 倍以上
  重大訊息       證交所／櫃買中心開放資料的當日重大訊息，只留市值前 100 大或成交值前 100 名的公司

市值＝收盤價 × 股本（最新一季財報，千元）÷ 面額 10 元。抓不到的資料段落會略過，不中斷。
"""
import json, os, re, datetime as dt

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TVH = f"{R}/data/tv-history.json"   # {日期: {代號: 成交值億}}，只留最近 25 天，用來算 20 日平均


def jload(p, d=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def jsobj(path):
    t = open(f"{R}/{path}", encoding="utf-8").read()
    return json.JSONDecoder().raw_decode(t[t.index("=") + 1:].lstrip())[0]


def news(codes, day):
    """證交所／櫃買中心開放資料：上市、上櫃公司每日重大訊息"""
    import requests
    out = []
    for url in ("https://openapi.twse.com.tw/v1/opendata/t187ap04_L",
                "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap04_O"):
        try:
            r = requests.get(url, timeout=(15, 60), headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
            r.raise_for_status()
            rows = r.json()
        except Exception as e:
            print(f"[提醒] 重大訊息抓取失敗 {url}：{e}")
            continue
        for x in rows if isinstance(rows, list) else []:
            k = {re.sub(r"\s", "", str(a)): b for a, b in x.items()}
            c = str(k.get("公司代號") or k.get("SecuritiesCompanyCode") or "").strip()
            t = str(next((v for a, v in k.items() if "主旨" in a or a.lower() == "subject"), "")).strip()
            dd = str(next((v for a, v in k.items() if "發言日期" in a), "")).strip()
            if c in codes and t:
                out.append([c, t[:70], dd])
    print(f"重大訊息：{len(out)} 則（已過濾）")
    return out


def main():
    TR = jsobj("revenue-trade.js")
    day, V = TR["d"], TR["v"]
    P = json.load(open(f"{R}/data/prices.json", encoding="utf-8"))
    BQ = (jload(f"{R}/data/funding-bs.json", {}) or {}).get("q", {})
    cap = {c: v[1] * 100 for c, v in BQ[max(BQ)].items() if v and v[1]} if BQ else {}
    stock = lambda c: re.fullmatch(r"[1-9]\d{3}", c)
    nm = lambda c: V.get(c, [0, 0, 0, 0, c])[4] or c
    mc = {c: v[2] * cap[c] / 1e8 for c, v in V.items() if stock(c) and v[2] and c in cap}   # 市值（億）
    top50 = set(sorted(mc, key=lambda c: -mc[c])[:50])
    top100m = set(sorted(mc, key=lambda c: -mc[c])[:100])
    tvtop = sorted((c for c in V if stock(c)), key=lambda c: -(V[c][0] or 0))[:100]
    ev = []

    # 1. 權值股大漲跌（多檔同時大漲跌時合併成一則，再列市值最大的 3 檔）
    big = [c for c in top50 if abs(V[c][5] or 0) >= 5]
    lab = lambda ch: "漲停" if ch >= 9.5 else "跌停" if ch <= -9.5 else f"{ch:+.1f}%"
    capt = lambda m: f"{m/1e4:.1f} 兆" if m >= 1e4 else f"{m:,.0f} 億"
    if len(big) > 6:
        up = [c for c in big if V[c][5] > 0]; dn = [c for c in big if V[c][5] < 0]
        lim = sum(1 for c in big if abs(V[c][5]) >= 9.5)
        side = "跌" if len(dn) >= len(up) else "漲"
        ev.append({"k": "權值", "c": "", "n": f"市值前 50 大", "t": f"{len(big)} 檔{side}逾 5%" + (f"（{lim} 檔{'跌停' if side == '跌' else '漲停'}）" if lim else ""), "v": -1 if side == "跌" else 1})
        for c in sorted(big, key=lambda c: -mc[c])[:3]:
            ev.append({"k": "權值", "c": c, "n": nm(c), "t": f"{lab(V[c][5])}，市值約 {capt(mc[c])}", "v": V[c][5]})
    else:
        for c in sorted(big, key=lambda c: -abs(V[c][5])):
            ev.append({"k": "權值", "c": c, "n": nm(c), "t": f"{lab(V[c][5])}，市值約 {capt(mc[c])}", "v": V[c][5]})

    # 2. 爆量
    H = jload(TVH, {}) or {}
    H[day] = {c: round(v[0], 2) for c, v in V.items() if stock(c) and v[0]}
    for k in sorted(H)[:-25]:
        del H[k]
    json.dump(H, open(TVH, "w", encoding="utf-8"), separators=(",", ":"))
    prev = [d for d in sorted(H) if d < day][-20:]
    burst = []
    if len(prev) >= 10:
        for c in tvtop:
            a = [H[d].get(c, 0) for d in prev]
            avg = sum(a) / len(a)
            tv = V[c][0] or 0
            if tv >= 10 and avg > 0 and tv >= avg * 3:
                burst.append((c, tv, tv / avg))
        burst.sort(key=lambda z: -z[2])
        for c, tv, x in burst[:5]:
            ev.append({"k": "爆量", "c": c, "n": nm(c), "t": f"成交值 {tv:,.0f} 億，為 20 日均量 {x:.1f} 倍，{V[c][5]:+.1f}%", "v": V[c][5]})
    else:
        TH = (jload(f"{R}/data/top100-history.json", {}) or {}).get("days", [])
        before = set()
        for x in [x for x in TH if x["d"] < day][-5:]:
            before |= set(x["top"])
        if before:
            new = [c for c in tvtop if c not in before][:5]
            for c in new:
                ev.append({"k": "爆量", "c": c, "n": nm(c), "t": f"新進成交值前 100（{V[c][0]:,.0f} 億），{V[c][5]:+.1f}%", "v": V[c][5]})

    # 3. 大型股創一年新高／新低
    pf = lambda x: (f"{x:,.2f}").rstrip("0").rstrip(".")
    for c in sorted(top100m, key=lambda c: -mc[c]):
        px = [x for x in P["c"].get(c, [])[-250:] if x]
        if len(px) < 200:
            continue
        if px[-1] >= max(px):
            ev.append({"k": "新高", "c": c, "n": nm(c), "t": f"創一年新高 {pf(px[-1])}，{V[c][5]:+.1f}%", "v": 1})
        elif px[-1] <= min(px):
            ev.append({"k": "新低", "c": c, "n": nm(c), "t": f"創一年新低 {pf(px[-1])}，{V[c][5]:+.1f}%", "v": -1})

    # 4. 法人異常買賣
    try:
        S = jsobj("chips-data.js")["S"]
        for c, s in S.items():
            if not stock(c):
                continue
            for lab, i1, i20, th in (("外資", 3, 5, 20), ("投信", 6, 8, 5)):
                v1, v20 = s[i1], s[i20]
                if v1 is None or v20 is None or abs(v1) < th:
                    continue
                avg = abs(v20) / 20
                if avg == 0 or abs(v1) >= avg * 3:
                    ev.append({"k": "法人", "c": c, "n": s[0], "t": f"{lab}單日{'買超' if v1 > 0 else '賣超'} {abs(v1):,.1f} 億" + (f"，約 20 日均值 {abs(v1)/avg:.0f} 倍" if avg else ""), "v": v1, "a": abs(v1)})
    except Exception as e:
        print("[提醒] 法人資料讀取失敗：", e)
    fx = sorted([e for e in ev if e["k"] == "法人"], key=lambda e: -e["a"])[:5]
    ev = [e for e in ev if e["k"] != "法人"] + fx

    # 5. 重大訊息
    keep = top100m | set(tvtop)
    for c, t, dd in news(keep, day)[:8]:
        ev.append({"k": "重訊", "c": c, "n": nm(c), "t": t})

    out = {"d": day, "ev": ev}
    json.dump(out, open(f"{R}/data/events.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    from collections import Counter
    print("今日事件：", day, dict(Counter(e["k"] for e in ev)))


if __name__ == "__main__":
    main()
