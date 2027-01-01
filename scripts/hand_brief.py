#!/usr/bin/env python3
"""手動版盤前速覽：py 用 NotebookLM 整理的重點摘要 → 網站格式，蓋掉當天的自動版（src: hand，自動更新不會再覆蓋）。
NotebookLM 摘要固定五段：⓪一句話 → one、①10 件事 → ev（【事實】放前面，【市場觀點】寫成「市場觀點：…」）、②族群 → gr（震盪＝分歧）、③個股 → st、④市場風險 → rk。
結尾 NotebookLM 的客套話不要放；買賣建議的字眼（避開、聚焦、布局）改成描述。標題和內文對不上時以內文為準。
平常用 Actions「貼上 NotebookLM 摘要」（nb_brief.py，Gemini 整理）就會自動做完，不必走下面的手動流程。
手動流程：py 貼摘要給 Claude → Claude 寫成 draft.json → 在 repo 根目錄跑 python scripts/hand_brief.py draft.json [YYYY-MM-DD]
      → 上傳 brief/日期.json、brief/index.json、brief/days.js 三個檔。
draft.json：{"one": "一句話，重點字用【】", "ev": [{"c": 分類, "t": 標題, "k": 一句補充, "b": [細節…], "src": [[出處, 網址]…]}],
            "gr": [{"n": groups.json 的族群名稱, "d": 偏多|偏空|分歧, "w": 原因}], "st": [{"n": 公司, "c": 類別, "t": 重點, "b": 說明, "src": …}], "cal": [[日期, "", 事情, 相關族群]…], "rk": [[風險, 說明]…]}
股價、族群漲跌、營收年增由程式用網站自己的資料補，不寫在草稿裡。美股、大盤沿用當天自動版（沒有就空著）；沒寫的 gr、st、cal 也沿用自動版。
只能用摘要裡有的事實，數字照抄；摘要只有網站名、沒有網址時，先用 news/日期.json 找同一件事的連結，找不到就只寫網站名、網址留空，不要自己編。"""
import datetime as dt, json, os, re, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(R)
sys.path.insert(0, f"{R}/scripts")
import brief_auto as A
import brief_v2 as V
import offday


def save(D, day, trial=False):
    """草稿 → brief/日期.json。nb_brief.py（貼上摘要自動產生）也用這個。trial＝只寫 brief/test.json"""
    now = dt.datetime.now(V.TPE)
    old = V.load(f"brief/{day}.json", {}) or {}; M = V.Mkt(); bad = []
    ds = V.load("data/prices.json")["dates"]; k = sum(d < day for d in ds)      # 股價用速覽前一個交易日的（盤後才補做時，不能拿當天收盤）
    if k < len(ds):
        M.d = ds[k - 1]; M.C = {c: a[:len(a) - (len(ds) - k)] for c, a in M.C.items()}
    if not D.get("one") or not D.get("ev"):
        sys.exit("[錯誤] 草稿要有 one 和 ev")
    src = lambda x: [[str(a), str(u) if re.match(r"https?://", str(u)) else ""] for a, u in x.get("src") or []]
    def rel(x):                                  # 相關台股族群：只列漲跌，不寫受惠受害；沒有就不寫
        n = next((g for g in (x.get("g"), x.get("c")) if g in M.G), None); p, ss = M.grp(n) if n else (None, [])
        return {"rg": [n, p, ss]} if p is not None else {}
    ev = [{"c": x.get("c", ""), "t": x["t"], "k": x.get("k", ""), "b": list(x.get("b") or []), "src": src(x), **({"nl": 1} if x.get("nl") else {}), **rel(x)} for x in D["ev"]]
    al = [{**{k: v for k, v in x.items() if k != "g"}, **rel(x)} for x in D.get("al") or []]
    gr = []
    for x in D.get("gr") or []:
        if x["n"] not in M.G or x.get("d") not in ("偏多", "偏空", "分歧"):
            bad.append(f"族群不收：{x.get('n')}（名稱要和 groups.json 一樣，方向只能寫 偏多、偏空、分歧）"); continue
        p, ss = M.grp(x["n"]); gr.append({"n": x["n"], "d": x["d"], "w": x.get("w", ""), "p": p, "ss": ss, "s": "、".join(a for a, _ in ss)})
    st = []
    for x in D.get("st") or []:
        c = M.N.get(x["n"])
        if not c:
            bad.append(f"公司查不到代號，股價空著：{x['n']}")
        st.append({"n": x["n"], "c": x.get("c", ""), "t": x["t"], "y": (M.R.get(c) or [None] * 7)[6] if c else None, "p": M.chg(c) if c else None, "b": x.get("b", ""), "src": src(x)})
    b = {"v": 2, "d": day, "src": "hand", "nb": 1, **({"ai": 1} if D.get("ai") else {}), "at": f"{now:%H:%M}", "title": offday.title(day, (V.load(f"news/{day}.json", {}) or {}).get("items") or []), "one": D["one"],
         "us": old.get("us") or [], "ev": ev, "gd": M.d, "gr": gr or old.get("gr") or [], **({"rb": old["rb"]} if old.get("rb") else {}),
         "st": st or old.get("st") or [], "cal": V.merge_cal(list(D.get("cal") or []), old.get("cal") or [], dt.date.fromisoformat(day)), "mk": old.get("mk") or [], **({"rk": D["rk"]} if D.get("rk") else {}),
         **({"al": al} if al else {}), **({"au": D["au"]} if D.get("au") else {})}      # al＝另外留意；au＝早上自動版的重點，再貼一次時對照用
    json.dump(b, open("brief/test.json" if trial else f"brief/{day}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    if trial:
        print("\n".join(bad + ["試跑完成：brief/test.json"])); return
    L = [x for x in V.load("brief/index.json", []) if x.get("d") != day] + [{"d": day, "one": b["one"]}]
    json.dump(sorted(L, key=lambda x: x["d"], reverse=True), open("brief/index.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    A.write_days()
    print("\n".join(bad + [f"完成：brief/{day}.json，重點 {len(ev)}、族群 {len(b['gr'])}、公司 {len(b['st'])}、日程 {len(b['cal'])}", "要上傳：brief/%s.json、brief/index.json、brief/days.js" % day]))


def main():
    save(json.load(open(sys.argv[1], encoding="utf-8")), sys.argv[2] if len(sys.argv) > 2 else f"{dt.datetime.now(V.TPE):%Y-%m-%d}")


if __name__ == "__main__":
    main()
