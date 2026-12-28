#!/usr/bin/env python3
"""一次性：移除公開 repo 裡的盤中報價（clean-intraday.yml 手動執行）。
刪 data/intraday 的 raw、day、war、每日盤中檔、index.json、nodes.json；留 flow-tv（每日成交值）、lead、qd-log、main-log（族群統計）。
digest/日期.json 和 home-digest.js 的 war 只留收盤數字，pan（盤中軌跡）整個拿掉。"""
import glob, json, os, re, shutil

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
I = f"{R}/data/intraday"
KEEP = ("d", "tw", "ot", "up", "dn")


def slim(o):
    """回 True 表示有改"""
    old = json.dumps(o, sort_keys=True)
    o.pop("pan", None)
    if o.get("war"):
        o["war"] = {k: o["war"][k] for k in KEEP if k in o["war"]}
    return json.dumps(o, sort_keys=True) != old


def main():
    for d in ("raw", "day", "war"):
        n = len(glob.glob(f"{I}/{d}/*"))
        shutil.rmtree(f"{I}/{d}", ignore_errors=True)
        print(f"刪 {d}：{n} 個檔")
    L = [p for p in glob.glob(f"{I}/*.json") if re.fullmatch(r"(20\d\d-\d\d-\d\d|index|nodes)\.json", os.path.basename(p))]
    for p in L:
        os.remove(p)
    print(f"刪每日盤中檔、目錄：{len(L)} 個")
    n = 0
    for p in sorted(glob.glob(f"{R}/digest/20*.json")):
        o = json.load(open(p, encoding="utf-8"))
        if slim(o):
            json.dump(o, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            n += 1
    s = open(f"{R}/home-digest.js", encoding="utf-8").read()
    i = s.index("{")
    o, k = json.JSONDecoder().raw_decode(s[i:])
    if slim(o):
        open(f"{R}/home-digest.js", "w", encoding="utf-8").write(s[:i] + json.dumps(o, ensure_ascii=False, separators=(",", ":")) + s[i + k:])
        n += 1
    print(f"盤後整理拿掉盤中走勢：{n} 個檔")


if __name__ == "__main__":
    main()
