#!/usr/bin/env python3
"""追蹤主線：還沒結束的大事，每天一定搜尋、不被篩掉、速覽漏掉時補一則，關鍵日期自動進日曆。
手動清單 data/storylines.json；AI 標「必看」的事自動追 KEEP 天，存 news/story-auto.json（跟著 news 資料夾提交）。
為什麼：2026-12-26 晶片管制法有十幾則新聞，速覽卻沒有獨立一則；福斯特的新提案因為沒有搜尋字、也沒有抓中央社和經濟日報，完全沒抓到。
測試：python scripts/story.py"""
import datetime as dt, json, os, re

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTO = f"{R}/news/story-auto.json"
KEEP, MAX, NEED = 14, 5, 3               # 自動主線追幾天、最多幾條、當天幾則以上才補進速覽
# 太籠統的字不能單獨當主線，會什麼新聞都符合
WIDE = re.compile(r"^(輝達|台積電|三星|美光|博通|蘋果|特斯拉|OpenAI|Meta|微軟|Google|亞馬遜|川普|馬斯克|黃仁勳|聯準會|AI|晶片|半導體|記憶體|伺服器|AI 伺服器|資料中心|台股|美股|費半|漲價|財報|營收|擴產|訂單|法案|關稅|中國|美國|台灣)$", re.I)


def _load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def active(day):
    """今天要追的主線 [{n, q, rx, dates}]；設定寫錯的那條略過，不影響其他"""
    out = []
    for x in _load(f"{R}/data/storylines.json", {}).get("list", []) + _load(AUTO, []):
        try:
            if x["until"] >= day:
                out.append({**x, "rx": re.compile(x["m"], re.I)})
        except Exception as e:
            print(f"   主線設定有誤，略過：{x.get('n')} {e}", flush=True)
    return out


def hit(t, S):
    return next((s for s in S if s["rx"].search(t)), None)


def dates():
    """事件日曆用"""
    out = []
    for x in _load(f"{R}/data/storylines.json", {}).get("list", []):
        for d in x.get("dates", []):
            out.append({**d, **({} if len(d["d"]) == 10 else {"p": "m"})})
    return out


def soon(today, n=14):
    """速覽日程用：n 天內的確切日期 → [日期, 星期, 事件, 相關]"""
    out = []
    for d in dates():
        if len(d["d"]) == 10 and 0 <= (dt.date.fromisoformat(d["d"]) - today).days <= n:
            x = dt.date.fromisoformat(d["d"])
            out.append([f"{x.month}/{x.day}", "", re.sub(r"（[^）]*）", "", d["t"]), d.get("g", "").split("、")[0]])
    return out


RECAP = re.compile(r"美股|費半|道瓊|台股|台指|收盤|盤前|盤後|開盤|收紅|收黑")      # 行情標題只是順帶提到，不算主線的新報導


def missed(S, IT, picks):
    """主線有新報導、速覽卻沒寫到 → [(主線, [編號…])]。picks＝挑好的每件事的編號清單。
    兩種算漏：一則都沒挑；或只有一件順帶提到，報導最多的那則沒挑、而且還有 5 則以上沒用到。重點追蹤（P）不算，避免外流"""
    out, used = [], {k for p in picks for k in p}
    for s in S:
        ids = [k for k, x in IT.items() if k[0] in "NF" and s["rx"].search(x["t"]) and not RECAP.search(x["t"])]
        ids.sort(key=lambda k: (-(IT[k].get("c") or 1), -IT[k]["ts"]))
        cnt = lambda L: sum(IT[k].get("c") or 1 for k in L)
        left = [k for k in ids if k not in used]
        ev = sum(any(k in ids for k in p) for p in picks)
        if ev == 0 and cnt(ids) >= NEED or ev == 1 and ids[0] not in used and cnt(left) >= 5:
            out.append((s, left[:4]))
    return out


def learn(day, picks):
    """picks＝[(標題, [搜尋字])]：必看的事自動加進追蹤"""
    A = [x for x in _load(AUTO, []) if x["until"] >= day]
    S = active(day)
    end = (dt.date.fromisoformat(day) + dt.timedelta(days=KEEP)).isoformat()
    for t, q in picks:
        q = [re.sub(r"\s+", " ", str(w)).strip() for w in q or []]
        q = [w for w in q if 3 <= len(w) <= 14 and not WIDE.match(w)][:3]
        if not q or hit(t, S):
            continue
        A = [x for x in A if not set(x["q"]) & set(q)]
        A.append({"n": q[0], "q": q, "m": "|".join(".{0,6}".join(map(re.escape, w.split())) for w in q), "from": day, "until": end})
    A = A[-MAX:]
    json.dump(A, open(AUTO, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return A


def grams(s):
    s = re.sub(r"[\W_\d]+", "", s)
    return {s[i:i + 2] for i in range(len(s) - 1)}


def same(a, b):
    """速覽裡兩則是不是同一件事：標題用字重疊，而且內容（標題＋重點）也重疊；或內容有多個相同的具體數字"""
    f = lambda x: x["t"] + " " + x.get("k", "") + " " + " ".join(x.get("b") or [])
    A, B, ta, tb = grams(f(a)), grams(f(b)), grams(a["t"]), grams(b["t"])
    if not ta or not tb:
        return False
    tt = len(ta & tb) / min(len(ta), len(tb))
    num = lambda x: {n for n in re.findall(r"\d[\d,.]*\d", f(x)) if not re.fullmatch(r"20\d\d", n)}
    return tt >= .6 or tt >= .3 and (len(A & B) / min(len(A), len(B)) >= .3 or len(num(a) & num(b)) >= 2)


def dedupe(L):
    """同一件事只留內容多的那則，出處併在一起，位置用前面的"""
    out = []
    for x in L:
        j = next((i for i, y in enumerate(out) if same(x, y)), None)
        if j is None:
            out.append(x); continue
        y = out[j]
        size = lambda z: (not z.get("h"), len("".join(z.get("b") or [])))
        a, b = (x, y) if size(x) > size(y) else (y, x)
        a["src"] = (a.get("src") or []) + [s for s in b.get("src") or [] if s not in (a.get("src") or [])]
        a["src"] = a["src"][:3]
        if "_l" in a:
            a["_l"] = max(a["_l"], b["_l"])
        if b.get("tw"):
            a["tw"] = 1
        print(f"   重複，合併：{b['t'][:24]} → {a['t'][:24]}", flush=True)
        out[j] = a
    return out


if __name__ == "__main__":
    import glob
    S = active(dt.date.today().isoformat())
    for f in sorted(glob.glob(f"{R}/brief/20*.json")):
        b = _load(f, {}); d = b.get("d", ""); n = _load(f"{R}/news/{d}.json", {})
        IT = {f"N{i}": x for i, x in enumerate(n.get("items", []))}
        ev = b.get("ev") or []
        if not ev or not isinstance(ev[0].get("b"), list):
            continue
        urls = lambda x: {x["u"].split("?")[0] if "gu.qq" not in x["u"] else x["u"]} | {m["u"].split("?")[0] for m in x.get("m", []) if "gu.qq" not in m["u"]}
        picks = [[k for k, x in IT.items() if urls(x) & {u.split("?")[0] if "gu.qq" not in u else u for _, u in e["src"]}] for e in ev]
        print(d, "｜漏掉的主線", [(s["n"], [IT[k]["t"][:34] for k in i]) for s, i in missed(S, IT, picks)])
        dedupe([dict(e) for e in ev])
