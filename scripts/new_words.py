#!/usr/bin/env python3
"""新名詞：題材詞第一次出現在網站（文字雲、X 風向雲、速覽）的當天就列出來，畫面在型態篩選「核心策略」的「題材雷達」最上面。

為什麼：PQC 2026-12-04 就進了文字雲，但 news_watch.py 要「5 天內至少 2 天上榜」才開始追，會晚一天以上。這裡不等第二天。
怎麼挑：題材詞來源和拆字用 news_watch.py 的 topics()、tokens()；只收 12 個字以內的短題材詞（長標題拆出來都是碎片），
  而且要是英文縮寫（PQC、CXL），或結尾是技術、材料、產品名詞的中文詞（TECH）。公司名、總經和機構縮寫（NOT）、groups.json 已有的題材名不收；
  和以前出現過的詞互相包含的也不收（有了「機器人」就不再收「桌面機器人」）。2026/12 試跑每天 0～3 個。
要排除哪個字：加到 data/news-keywords.json 的 watch.mute（和追蹤的字共用）。漏掉的技術名詞：把結尾加進 TECH。
「第一次」是指網站從 2026-12-01 有存檔以來，不代表市場上第一次。沒有驗證過會不會漲，只當提醒。
輸出 news/new-words.json：{"d": 最新日期, "w": [{"w": 詞, "d": 第一次出現, "x": 當時的題材詞, "n": 之後共上榜幾天, "a": [其他寫法]}]}，留近 KEEP 天。
執行：news.yml 的新聞風向雲之後（開盤前），daily-trade.yml 核心策略之前（補白天才上傳的 X 風向雲）。"""
import datetime as dt
import json
import os
import re
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{R}/scripts")
import news_watch as NW

KEEP = 10
TECH = (r"(器|板|膜|層|纜|纖|銦|鍺|鎵|碳|硼|鎢|鉭|稀土|特氣|氣體|鍵合|電池|電容|電感|電阻|封裝|光阻|加密|密碼|晶片|晶圓|衛星|機器人|雷射|電網|矽光子|光通訊|光連接|光引擎|探針卡|銅箔|玻纖布|"
        r"液冷|散熱|核電|核能|核融合|儲能|氫能|無人機|電動車|重電|量子電腦|量子計算|量子通訊|元宇宙|腦機|眼鏡|被動元件|記憶體|鑽石|超導|工具機|繞線)$")
NOT = (r"^(ARR|POD|KYC|MSTR|PwC|FAA|BIS|KBW|ECB|SEMI|NDAA|BTIG|AA-?|CES|FSD|RSI|IDF|VSTECS|MATCH|DOE|FDA|FCC|NSA|MOU|GTC|BQP|DSP|BAAJA|CUDA|ADI|AXT|EMS|ODM|OEM|SSD|SDK|API|LLM|AGI|MWC|PMI|PPI|QE|QT|"
       r"BOJ|ESG|ROE|YoY|MoM|PLA|NATO|OPEC|ITC|FTC|MSCI|TSE|KOSPI|EPYC|GLM.*|GPT.*|Claude.*|GB\d+|DDR\d|CS-\d|PS\d|[A-Z]{1,3}\d{2,}.*)$")


def fresh(T, mute=()):
    """[(第一次出現的日期, 詞, 當時的題材詞)]"""
    co, seen, out = NW.company(), set(), []
    old = {p for k in (NW.jload(f"{R}/groups.json", {}) or {}).get("themes", {}) for p in re.split(r"[／（）()：]", k)}
    for d in sorted(T):
        ws = {}
        for x in T[d]:
            for w in NW.tokens(x):
                ws.setdefault(w, x)
        for w, x in ws.items():
            if w in seen:
                continue
            dup = any(u in w or w in u for u in seen); seen.add(w)
            if dup or len(x) > 12 or w in old or w in mute or any(k in w for k in co):
                continue
            if re.fullmatch(r"[A-Za-z][A-Za-z0-9.\-]{2,7}", w):
                ok = not re.match(NOT, w) and re.search(r"[A-Z].*[A-Z]", w) and (len(w) <= 6 or w == w.upper())
            else:
                ok = re.search(TECH, w) and not re.search(r"[與和及]", w)
            if ok:
                out.append((d, w, x))
    return out


def main():
    T = NW.topics()
    if not T:
        return print("沒有題材詞")
    end = max(T); lo = (dt.date.fromisoformat(end) - dt.timedelta(days=KEEP)).isoformat()
    mute = ((NW.jload(f"{R}/data/news-keywords.json", {}) or {}).get("watch") or {}).get("mute", [])
    F = fresh(T, mute)
    if "--replay" in sys.argv:
        for d in sorted(T):
            print(d, [w for a, w, _ in F if a == d])
        return
    out = []
    for d, w, x in F:
        if d > lo:
            al = NW.alias(w)
            out.append({"w": w, "d": d, "x": x, "n": sum(any(a.lower() in y.lower() for a in al for y in T[u]) for u in T if u >= d), "a": al[1:]})
    out.sort(key=lambda r: (r["d"], r["n"]), reverse=True)
    with open(f"{R}/news/new-words.json", "w", encoding="utf-8") as f:
        json.dump({"d": end, "w": out}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"新名詞（{end}）：", "、".join(f"{r['w']} {r['d'][5:]}" for r in out) or "沒有", flush=True)


if __name__ == "__main__":
    main()
