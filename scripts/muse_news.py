"""把 Muse 新聞清單轉成盤前新聞頁的「補充新聞」資料。

用法：python scripts/muse_news.py muse.txt 2026-12-23 [--at 07:35]
輸出：muse-news/2026-12-23.json（同一天已有檔案就合併，用連結去重）
Muse 清單格式：網站｜發布時間｜時間精度｜類型｜題材｜消息性質｜重點｜原始出處｜提到的公司｜台灣相關｜備註｜連結
"""
import json, os, re, sys

def parse(path, day):
    y = int(day[:4])
    out = []
    for ln in open(path, encoding="utf-8"):
        f = [x.strip() for x in ln.rstrip("\n").split("｜")]
        if len(f) < 12 or not re.match(r"https?://", f[11]):
            continue
        m = re.match(r"(\d{1,2})/(\d{1,2})\s+(\d{1,2}:\d{2}|--:--)", f[1])
        if not m:
            continue
        mo, dd, hm = int(m.group(1)), int(m.group(2)), m.group(3)
        yy = y - 1 if (mo == 12 and day[5:7] == "01") else y
        key = f"{yy}-{mo:02d}-{dd:02d} " + ("00:00" if hm == "--:--" else hm.zfill(5))
        out.append({
            "k": key, "tm": f"{mo}/{dd}" + ("" if hm == "--:--" else " " + hm),
            "site": f[0], "tp": f[4], "n": f[5], "t": f[6], "src": f[7],
            "co": f[8] if f[8] != "—" else "", "tw": f[9] == "是",
            "note": f[10] if f[10] != "—" else "", "u": f[11],
        })
    return out

def main():
    a = sys.argv[1:]
    src, day = a[0], a[1]
    at = a[a.index("--at") + 1] if "--at" in a else ""
    os.makedirs("muse-news", exist_ok=True)
    fn = f"muse-news/{day}.json"
    old = json.load(open(fn, encoding="utf-8")) if os.path.exists(fn) else {"d": day, "items": []}
    seen = {x["u"] for x in old["items"]}
    new = [x for x in parse(src, day) if x["u"] not in seen]
    items = sorted(old["items"] + new, key=lambda x: x["k"], reverse=True)
    json.dump({"d": day, "at": at or old.get("at", ""), "items": items},
              open(fn, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"{fn}：新增 {len(new)} 則，共 {len(items)} 則")

if __name__ == "__main__":
    main()
