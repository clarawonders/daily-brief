#!/usr/bin/env python3
"""首頁按鈕下面那行小字 → data/home-tiles.json。calendar.yml 執行（早上新聞、下午收盤資料更新完都會跑），不連網。
數字和各頁畫面同一套算法；那邊改規則，這裡要一起改：
  cal  未來 21 天的事件 [日期, 短名]（短名只給一定要知道的：休市、FOMC、CPI、非農、結算；其他空白，只算件數）
  sec  板塊熱點「主流雷達」的概念股：m 主流（照 20 日漲幅排）、n 其中的新主流（sector.html 的 mState）
  scr  綜合選股「主流強勢股」檔數（screener-data.js 第 31 欄的第 1 個位元）
  hold 大戶持股最新一週加碼、減碼檔數（holders.html 的 week()）
  rev  營收財報「營收創高」家數，不含營建（revenue.html 預設）
哪一項失敗就沿用上次的；大盤籌碼、頭部警報兩顆由首頁自己讀現成資料。"""
import datetime as dt
import json
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{R}/data/home-tiles.json"
NEED = {"FOMC": "FOMC", "美國 CPI": "美國 CPI", "美國非農": "美國非農", "台指期結算": "期指結算"}


def rd(p):
    with open(f"{R}/{p}", encoding="utf-8") as f:
        return f.read()


def jsobj(p, mark="{"):
    s = rd(p)
    return json.JSONDecoder().raw_decode(s[s.index("{", s.index(mark)):])[0]


def cal():
    a = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()
    b, out = str(a + dt.timedelta(days=21)), []
    for e in jsobj("calendar-auto.js")["e"]:
        d = e.get("d") or ""
        if len(d) == 10 and str(a) <= d <= b:
            t = e.get("t") or ""
            out.append([d, "台股休市" if t.startswith("台股休市") else NEED.get(e.get("k"), "")])
    return sorted(out, key=lambda x: (x[0], not x[1]))


def state(SM, k):
    s = SM["g"][k]
    L = len(s) - 1
    if s[L] in "23":                                   # 新主流只叫 3 個交易日，之後算延續
        return "n" if "3" in s[-20:] and L - s.rfind("3") < 3 else "m"
    return "m" if k in (SM.get("t5") or []) and any(c in "23" for c in s[-5:]) else ""


def sec():
    SM, G = jsobj("sector-marks.js"), jsobj("sector-index.js")["g"]
    L = []
    for k in SM["g"]:
        x = (G.get(k) or {}).get("x") or []
        if (G.get(k) or {}).get("t") == "主題" and len(x) > 20 and x[-1] and x[-21] and state(SM, k):
            L.append((x[-1] / x[-21], k.split("（")[0].split("／")[0], state(SM, k)))
    L.sort(key=lambda z: -z[0])
    return {"d": SM["d"], "m": [z[1] for z in L], "n": [z[1] for z in L if z[2] == "n"]}


def scr():
    return sum(1 for r in jsobj("screener-data.js")["R"].values() if (r[31] or 0) & 1)


def hold():
    T = json.loads(rd("data/tdcc.json"))
    a, b = (T[w] for w in sorted(T)[-2:])
    v = [b[x][1] - a[x][1] for x in jsobj("screener-data.js")["R"] if a.get(x) and b.get(x)]
    return {"w": max(T), "u": sum(z > .004 for z in v), "d": sum(z < -.004 for z in v)}


def rev():
    M = jsobj("revenue-data.js", "const META=")
    return {"m": M["m4"][-1], "hi": sum(1 for t in jsobj("revenue-data.js", "const D=")["hi"] if t["i"] != "建材營造")}


def main():
    try:
        o = json.loads(rd("data/home-tiles.json"))
    except Exception:
        o = {}
    for f in (cal, sec, scr, hold, rev):
        try:
            o[f.__name__] = f()
        except Exception as e:
            print(f"[提醒] 首頁按鈕「{f.__name__}」算不出來，沿用上次：{type(e).__name__} {e}")
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, separators=(",", ":"))
    print("首頁按鈕：", {k: (len(v) if k == "cal" else v) for k, v in o.items()})


if __name__ == "__main__":
    main()
