#!/usr/bin/env python3
"""一次性：移除公開 repo 裡的三大法人買賣超（clean-inst.yml 手動執行，不連網）。
刪法人歷史檔，用現有資料重建個股籌碼、主流標記、綜合選股、高價股；再把大盤籌碼、前 100 名、今日事件、盤後整理裡的外資／投信拿掉。
期貨的法人未平倉（期交所開放資料）保留。型態篩選是加密檔，下一次每日更新會自己換掉。"""
import glob, json, os, re, subprocess, sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(R)
sys.path.insert(0, f"{R}/scripts")
INST = re.compile(r"三大法人|法人現貨|外資現貨|外資買超|外資賣超|外資單日|投信")
dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))


def js(p):
    """讀 xxx.js 的第一個物件 → (前面的字, 物件, 後面的字)"""
    s = open(p, encoding="utf-8").read()
    i = s.index("{")
    o, k = json.JSONDecoder().raw_decode(s[i:])
    return s[:i], o, s[i + k:]


def put(p, s):
    open(p, "w", encoding="utf-8").write(s)


def slim(o):
    """盤後整理：拿掉個股法人、現貨三大法人、法人事件，今日重點重算"""
    from digest import focus_part
    hit = bool(o.pop("chip", None))
    hit |= bool((o.get("mkt") or {}).pop("spot", None))
    ev = [e for e in o.get("ev") or [] if e.get("k") != "法人"]
    if len(ev) != len(o.get("ev") or []):
        o["ev"] = ev
        hit = True
    ai = o.get("ai") or {}                             # 以前的 AI 總結：提到現貨法人的那幾句拿掉
    if INST.search(dump(ai)):
        for k in ("pts", "watch"):
            if ai.get(k):
                ai[k] = [x for x in ai[k] if not INST.search(dump(x))]
        ai["s"] = "".join(x + "。" for x in (ai.get("s") or "").split("。") if x and not INST.search(x))
        if INST.search(ai.get("h") or "") or not ai["s"]:
            o.pop("ai")
        hit = True
    if hit and o.get("fo"):
        try:
            o["fo"] = focus_part(o)
        except Exception as e:
            print("[提醒]", o.get("d"), "今日重點重算失敗，先拿掉，下次更新會補：", type(e).__name__, e)
            o.pop("fo")
    return hit


def main():
    for p in ("data/chip-history.json", "data/hp-chips-hist.json"):
        if os.path.exists(p):
            os.remove(p)
            print("刪", p)
    a, M, b = js("market-chips.js")
    if M.pop("spot", None) is not None:
        put("market-chips.js", a + dump(M) + b)
        put("data/market-chips.json", dump(M))
        print("大盤籌碼：拿掉現貨三大法人")
    J = ["stock_chips.py", "update_sector_marks.py", "screener.py", "update_highprice.py"]
    for n, x in enumerate(J, 1):
        print(f"[{n}/{len(J)}] {x}", flush=True)
        subprocess.run([sys.executable, f"scripts/{x}"], check=True)
    a, T, b = js("top100-data.js")
    for r in T["rows"] + (T.get("ext") or []):
        r.pop("ch", None)
    T.pop("chd", None)
    put("top100-data.js", a + dump(T) + b)
    if os.path.exists("data/events.json"):
        E = json.load(open("data/events.json", encoding="utf-8"))
        E["ev"] = [e for e in E.get("ev") or [] if e.get("k") != "法人"]
        put("data/events.json", dump(E))
    n = 0
    for p in sorted(glob.glob("digest/20*.json")):
        o = json.load(open(p, encoding="utf-8"))
        if slim(o):
            put(p, dump(o))
            n += 1
    a, o, b = js("home-digest.js")
    if slim(o):
        put("home-digest.js", a + dump(o) + b)
        n += 1
    print(f"盤後整理：改 {n} 個檔")


if __name__ == "__main__":
    main()
