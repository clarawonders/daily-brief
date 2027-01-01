#!/usr/bin/env python3
"""台股平日休市日（國定假日、颱風假）→ brief/off.js。速覽的標題看這個檔：平日休市寫「休市」，不寫「盤前速覽」（2027-01-01）。
國定假日：data/calendar-fixed.json 的「台股休市：…」，每次重算。
颱風假：早上的新聞標題明確寫「台股今天／明天因颱風休市」才算；語氣不確定的不算。
再加一道（2027-01-01）：當天晚上九點後，收盤價、指數、盤中、融資都沒有那天的資料，就當作休市；之後有資料進來會自動改回。
還是沒抓到時，手動在 brief/off.js 加一行 "2027-08-10":"颱風假", 上傳就好，全站立刻改；程式不會刪手動加的。
抓錯時把那天的名稱改成空字串 ""，程式就不會再加回去。"""
import datetime as dt, json, os, re
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = f"{R}/brief/off.js"
TPE = dt.timezone(dt.timedelta(hours=8))
MK = re.compile(r"台股|臺股|股市|股匯|證交所|集中市場|集中交易市場")
WHY = re.compile(r"颱|停班|停止上班")
NO = re.compile(r"[?？]|是否|會不會|不休市|未休市|照常|正常交易|恐|若|如果|可能|擬|研議|美股|港股|陸股|日股|韓股|菲")


def fixed():
    out = {}
    for e in json.load(open(f"{R}/data/calendar-fixed.json", encoding="utf-8"))["events"]:
        m = re.match(r"台股休市：([^（]+)", e.get("t", ""))
        if not m:
            continue
        a = dt.date.fromisoformat(e["d"]); b = dt.date.fromisoformat(e.get("e") or e["d"])
        while a <= b:
            if a.weekday() < 5:
                out[str(a)] = m[1]
            a += dt.timedelta(days=1)
    return out


def load():
    try:
        t = open(P, encoding="utf-8").read()
        return json.loads(re.sub(r",\s*}", "}", t[t.index("{", t.index("window.TWOFF")):t.rindex("}") + 1]))
    except FileNotFoundError:
        return {}


def typhoon(day, items):
    """新聞標題說 day 這天台股因颱風休市？"""
    D = dt.date.fromisoformat(day)
    for x in items:
        t = re.sub(r"\s", "", x.get("t", ""))
        if "休市" not in t or not MK.search(t) or not WHY.search(t) or NO.search(t):
            continue
        p = dt.datetime.fromtimestamp(x["ts"], TPE).date()
        if not 0 <= (D - p).days <= 2:
            continue
        m = [(int(a), int(b)) for a, b in re.findall(r"(\d{1,2})[/月](\d{1,2})", t)]
        n = [int(a) for a in re.findall(r"(?<![\d/月])[（(]?(\d{1,2})[)）]?日", t)]
        if m or n:
            ok = (D.month, D.day) in m or D.day in n
        else:
            ok = (D == p and re.search(r"今(?!年)", t)) or ((D - p).days == 1 and re.search(r"明(?!年|顯|確)", t))
        if ok:
            print(f"   颱風休市：{day} ← {t}", flush=True)
            return True
    return False


def traded():
    """有交易資料的日期（收盤價、指數、盤中、融資，任一個有就算開盤）；回傳 (收盤價的日期, 全部)"""
    J = lambda p: json.load(open(f"{R}/data/{p}", encoding="utf-8"))
    px = set(J("prices.json")["dates"]); A = set(px)
    for f in (lambda: J("index.json")["t"], lambda: J("intraday/flow-tv.json")["d"], lambda: J("margin-history.json")):
        try:
            A |= set(f())
        except Exception:
            pass
    return px, A


def nodata(N, now):
    """近 10 天沒有任何交易資料的平日 → 休市；先前判斷錯的（後來有資料）拿掉"""
    px, A = traded(); last = max(px)
    for d in [d for d, v in N.items() if v == "休市" and d in A]:
        del N[d]
    for k in range(10):
        x = now.date() - dt.timedelta(days=k); d = str(x)
        if x.weekday() > 4 or d in A or d in N or d < min(px):
            continue
        # 已經有更新的交易日 → 確定休市；今天則要等到晚上九點後，而且前一個平日的資料是齊的（不是更新壞掉）
        p = x - dt.timedelta(days=1)
        while p.weekday() > 4 or N.get(str(p)):
            p -= dt.timedelta(days=1)
        if d < last or (k == 0 and now.hour >= 21 and str(p) in A):
            N[d] = "休市"; print(f"   {d} 沒有交易資料，當作休市", flush=True)


def sync(day=None, items=()):
    """更新 brief/off.js，回傳 {日期: 名稱}。任何錯誤都不擋速覽"""
    try:
        F, O = fixed(), load()
        N = {**F, **O}
        if day and day not in N and dt.date.fromisoformat(day).weekday() < 5 and typhoon(day, items):
            N[day] = "颱風假"
        nodata(N, dt.datetime.now(TPE))
        if N != O:
            with open(P, "w", encoding="utf-8") as f:
                f.write("/* 台股平日休市日：速覽標題改寫「休市」。國定假日由 scripts/offday.py 自動帶入；\n"
                        "   颱風假沒自動抓到時，照格式加一行（日期和名稱）上傳即可；抓錯就把名稱改成 \"\" */\nwindow.TWOFF={\n"
                        + ",\n".join(f"{json.dumps(k)}:{json.dumps(N[k], ensure_ascii=False)}" for k in sorted(N)) + "\n};\n")
        return N
    except Exception as e:
        print(f"[提醒] 休市日讀取失敗，標題照平日：{type(e).__name__} {e}", flush=True)
        return {}


def title(day, items=()):
    if dt.date.fromisoformat(day).weekday() > 4:
        return "週末整理"
    return "休市" if sync(day, items).get(day) else "盤前速覽"


if __name__ == "__main__":
    import brief_auto
    brief_auto.write_days()                       # 順便更新首頁清單；裡面會呼叫 sync()
