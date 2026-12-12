#!/usr/bin/env python3
"""盤前速覽清單：掃描 brief/ 資料夾的 YYYY-MM-DD.json，產生 brief/index.json（新到舊），給 brief.html 的日期選單和首頁用。"""
import json, os, re

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = f"{R}/brief"
out = []
for f in sorted(os.listdir(D), reverse=True):
    m = re.fullmatch(r"(\d{4}-\d\d-\d\d)\.json", f)
    if not m:
        continue
    try:
        b = json.load(open(f"{D}/{f}", encoding="utf-8"))
        out.append({"d": m.group(1), "one": b.get("one", "")})
    except Exception as e:
        print(f"[提醒] {f} 格式有誤，略過：{e}")
json.dump(out, open(f"{D}/index.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(f"盤前速覽清單：{len(out)} 天，最新 {out[0]['d'] if out else '無'}")
