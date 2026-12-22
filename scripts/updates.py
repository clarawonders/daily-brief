#!/usr/bin/env python3
"""首頁卡片的「剛更新」標示：從 git 紀錄找出每張卡片最近一次由人上傳的時間 → updates.json。
只算人上傳的（改版、X 風向雲）；github-actions 每天的例行資料更新不算，不然天天都在亮。
要加頁面只改 CARDS：卡片連結 → [(檔名規則, 顯示名稱)]，顯示名稱空白＝卡片本身改版。"""
import json, os, re, subprocess

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARDS = {
    "live.html": [(r"live\.html", ""), (r"listen\.html", "聽主流")],
    "news.html": [(r"news\.html", "")],
    "x-cloud.html": [(r"20\d\d-\d\d-\d\d-(am|pm)-x\.html", "新的 X 風向雲"), (r"x-cloud\.html", "")],
    "calendar.html": [(r"calendar\.html", ""), (r"watch\.js", "新事件")],
    "market.html": [(r"market\.html", ""), (r"top-signal\.html", "頭部警報"), (r"highprice\.html", "高價股")],
    "sector.html": [(r"sector\.html", "")],
    "screen.html": [(r"screen\.html", ""), (r"my\.html", "我的自選"), (r"chips\.html", "個股總覽"), (r"revenue\.html", "月營收"), (r"chiprank\.html", "法人排行"), (r"stock\.html", "股價創高"), (r"top100\.html", "前 100 名")],
    "pattern.html": [(r"pattern\.html", "")],
}


def main():
    t = subprocess.run(["git", "log", "-n", "600", "--no-renames", "--no-merges", "--name-only", "--diff-filter=AM", "--format=@%ct|%an"],
                       cwd=R, capture_output=True, text=True, check=True).stdout
    out, ts, bot = {}, 0, False
    for ln in t.splitlines():
        if ln.startswith("@"):
            a, n = ln[1:].split("|", 1)
            ts, bot = int(a), "github-actions" in n
        elif ln and not bot:
            for card, rules in CARDS.items():
                for i, (p, name) in enumerate(rules):
                    if re.fullmatch(p, ln):
                        o = out.get(card)
                        if not o or ts > o["t"] or (ts == o["t"] and i < o["i"]):
                            out[card] = {"t": ts, "n": name, "i": i}
    for o in out.values():
        del o["i"]
    json.dump(out, open(f"{R}/updates.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
