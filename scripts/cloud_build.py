#!/usr/bin/env python3
"""X 風向雲／新聞風向雲產生程式（通用版）

用法：
  python build_cloud.py --kind x    --list muse.txt --topics topics.json --out 2026-12-22-am-x.html \
         --day 2026-12-22 --win "12/21 07:45–12/22 07:45" --slot 早 [--xo cross.json] [--dump words.json]
  python build_cloud.py --kind news --list news.txt --topics topics.json --out 2026-12-22-news-cloud.html \
         --day 2026-12-22 --win "12/21 06:00–12/22 06:00" [--xo cross.json] [--dump words.json]

輸入
  --list    Muse 交來的逐則清單（每行用「｜」分隔，12 個欄位，行號從 1 起算）
  --topics  人工歸組的 JSON（格式見 SKILL.md）
  --xo      mkcross.py 產生的「另一邊也在講」對照檔（可省略）
  --dump    輸出這張雲的詞清單，給 mkcross.py 做對照用
模板預設在 ../templates/，可用 --tpl 指定。
"""
import argparse, json, os, re, sys

ap = argparse.ArgumentParser()
ap.add_argument("--kind", choices=["x", "news"], required=True)
ap.add_argument("--list", required=True)
ap.add_argument("--topics", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--day", required=True)
ap.add_argument("--win", required=True)
ap.add_argument("--slot", default="")
ap.add_argument("--xo")
ap.add_argument("--dump")
ap.add_argument("--tpl")
A = ap.parse_args()
HERE = os.path.dirname(os.path.abspath(__file__))
TPL = A.tpl or os.path.join(HERE, "..", "cloud", "templates", "x-template.html" if A.kind == "x" else "news-template.html")

# ---- 讀清單：X＝帳號｜時間｜精度｜類型｜題材｜看法｜重點｜來源｜公司｜台灣｜備註｜連結；新聞＝網站｜…｜消息性質｜… ----
rows = {}
for n, l in enumerate(open(A.list, encoding="utf-8").read().splitlines(), 1):
    f = l.split("｜")
    if len(f) >= 12:
        rows[n] = dict(a=f[0].strip(), t=f[1].strip(), v=f[5].strip(), p=f[6].strip(), src=f[7].strip(),
                       tw=f[9].strip() == "是", note=f[10].strip(), u=f[11].strip())

T = json.load(open(A.topics, encoding="utf-8"))
bad = [i for t in T["topics"] for i in t["ids"] if i not in rows]
if bad:
    sys.exit(f"[錯誤] topics.json 引用了不存在的行號：{bad}")

# ---- 獨立來源：具名出處同一個只算一次；本人／未註明／本站各算一個 ----
ALIAS = [(r"bloomberg|彭博", "彭博"), (r"axios", "Axios"), (r"^openai", "OpenAI"), (r"trendforce", "TrendForce"), (r"bank of america|美銀|bofa", "美銀"),
         (r"^citi$|花旗", "Citi"), (r"j\.?p\.? ?morgan|摩根大通", "J.P. Morgan"), (r"the ?information", "The Information"), (r"financial times|^ft$|金融時報", "FT"),
         (r"zerohedge", "zerohedge"), (r"reuters|路透", "路透"), (r"cnbc", "CNBC"), (r"counterpoint", "Counterpoint"), (r"omdia", "Omdia"),
         (r"公告|法說|記者會|新聞稿|觀測站", "公司"), (r"經濟部", "經濟部"), (r"中央社", "中央社"), (r"華爾街見聞", "華爾街見聞"), (r"紐約時報|new york times", "紐約時報")]
SELF = r"^(本人|未註明|行情圖|綜合|本站|外電|川普說法)"


def norm(name):
    return next((v for p, v in ALIAS if re.search(p, name, re.I)), None)


def sources(ids):
    keys = set()
    for i in ids:
        r = rows[i]
        parts = [s.strip() for s in re.split(r"[、,]", r["src"]) if s.strip() and s.strip() != "—"]
        if A.kind == "news":
            parts = parts[:1]                      # 新聞一篇只算主要出處
        for s in parts:
            if re.match(SELF, s):
                keys.add(norm(r["a"]) or "self:" + r["a"])   # 帳號本身就是研調機構（如 trendforce）時，跟它的轉述算同一個
            else:
                keys.add(norm(s) or s)
    return keys


def lean_from_posts(ids):
    c = {"偏多": 0, "偏空": 0, "中性": 0}
    for i in ids:
        c[rows[i]["v"]] = c.get(rows[i]["v"], 0) + 1
    up, dn = c["偏多"], c["偏空"]
    s = "mix" if up and dn and min(up, dn) / max(up, dn) >= .5 else "up" if up > dn else "dn" if dn > up else "neu"
    return s, [c["偏多"], c["偏空"], c["中性"]]


SKIP_NOTE = {"—", "登入牆遮蔽風險", "登入牆遮蔽風險高", "同則拆行", "同一則方向相反事實拆行"}
W = []
for t in T["topics"]:
    ids = t["ids"]
    acc = []
    for i in ids:
        if rows[i]["a"] not in acc:
            acc.append(rows[i]["a"])
    if A.kind == "x":
        s, c = lean_from_posts(ids)
        s = t.get("s", s)                          # 需要時可以手動覆寫
    else:
        q = [rows[i]["v"] for i in ids]
        s, c = t["s"], [q.count("事實"), q.count("預估"), q.count("傳聞") + q.count("評論")]
    W.append({"text": t["text"], "cat": t["cat"], "k": t.get("key", 0), "s": s, "c": c, "acc": acc, "ns": len(sources(ids)),
              "tw": t["tw"] if "tw" in t else (any(rows[i]["tw"] for i in ids) or t["cat"] == "台股供應鏈"), "sum": t["sum"], "cf": t.get("cf", ""),
              "posts": [{"a": rows[i]["a"], "t": rows[i]["t"][6:] if len(rows[i]["t"]) > 6 else rows[i]["t"], "s": rows[i]["v"], "p": rows[i]["p"],
                         "src": rows[i]["src"], "note": "" if rows[i]["note"] in SKIP_NOTE else rows[i]["note"], "u": rows[i]["u"]}
                        for i in sorted(ids, key=lambda i: rows[i]["t"], reverse=True)]})

# ---- 字的大小：帳號（網站）數＋獨立來源數，壓到 15～100 ----
for w in W:
    w["h"] = len(w["acc"]) + w["ns"]
mn, mx = min(w["h"] for w in W), max(w["h"] for w in W)
for w in W:
    w["weight"] = round(15 + 85 * ((w["h"] - mn) / max(1, mx - mn)) ** 0.8)
    if w.pop("k"):                                 # NotebookLM 摘要裡的 10 件事放大一級（X 雲和自動版沒有這個標記）
        w["weight"] = min(100, max(60, w["weight"] + 25))
W.sort(key=lambda w: -w["weight"])

XO = json.load(open(A.xo, encoding="utf-8")) if A.xo else {}
for w in W:
    if w["text"] in XO.get("words", {}):
        w["xo"] = XO["words"][w["text"]]
if A.dump:
    json.dump([{k: w[k] for k in ("text", "s", "sum")} for w in W], open(A.dump, "w", encoding="utf-8"), ensure_ascii=False)

meta = {"side": A.kind, "slot": A.slot, "concl": T.get("concl", ""), "pts": T.get("pts", []), "day": A.day, "win": A.win,
        "posts": len(rows), "acc": len({r["a"] for r in rows.values()} - {"NotebookLM"}),
        "lean": {k: sum(w["s"] == k for w in W) for k in ("up", "dn", "mix", "neu")}}
html = open(TPL, encoding="utf-8").read().replace("__DATA__", json.dumps(W, ensure_ascii=False)) \
    .replace("__META__", json.dumps(meta, ensure_ascii=False)).replace("__DAYDOT__", A.day.replace("-", "/"))
open(A.out, "w", encoding="utf-8").write(html)
used = {i for t in T["topics"] for i in t["ids"]}
print(f"{A.out}：{len(W)} 個詞，偏多 {meta['lean']['up']}／分歧 {meta['lean']['mix']}／中性 {meta['lean']['neu']}／偏空 {meta['lean']['dn']}；"
      f"清單 {len(rows)} 則，歸入 {len(used)} 則")
left = [i for i in rows if i not in used]
if left:
    print("未歸入題材的行號（確認是不是故意略過）：", left)
