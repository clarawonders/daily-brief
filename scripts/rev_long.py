#!/usr/bin/env python3
"""長期月營收 data/rev-long.json.gz：{"m": ["102/1", …], "r": {代號: [當月營收（千元）]}, "y": {代號: [年增 %]}}，沒有資料是 null。
個股總覽畫 24 個月、核心策略看「創兩年新高」、回測都讀這份。
  歷史（102/1 起）2026-12-27 已補齊；補歷史的程式是抓公開資訊觀測站網頁，2026-12-28 拿掉。
  每天：update_revenue.py 抓完最新月份會呼叫 merge()，把 data/history.json 的月份併進來，不用再補。
年增是官方公布的「去年同月增減」，公司重編過的以公布當時為準。"""
import gzip
import json
import os
import re

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FP = os.environ.get("RL_FILE", f"{R}/data/rev-long.json.gz")
KEY = lambda s: tuple(int(x) for x in s.split("/"))
NORM = lambda s: "%d/%d" % KEY(s)


def load():
    """{月: {代號: [營收, 年增]}}"""
    try:
        j = json.load(gzip.open(FP, "rt", encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {m: {c: [a[i], j["y"][c][i]] for c, a in j["r"].items() if a[i] is not None} for i, m in enumerate(j["m"])}


def save(H):
    ms = sorted((m for m in H if H[m]), key=KEY)
    cs = sorted({c for m in ms for c in H[m]})
    j = {"m": ms, "r": {c: [(H[m].get(c) or [None])[0] for m in ms] for c in cs}, "y": {c: [(H[m].get(c) or [None, None])[1] for m in ms] for c in cs}}
    b = gzip.compress(json.dumps(j, separators=(",", ":")).encode(), 9, mtime=0)
    if os.path.exists(FP) and open(FP, "rb").read() == b:
        return False
    os.makedirs(os.path.dirname(FP), exist_ok=True)
    with open(FP + ".tmp", "wb") as f:
        f.write(b)
    os.replace(FP + ".tmp", FP)
    return True


def slim(d):
    """update_revenue 的格式 {代號: [名稱, 產業, 當月, 去年同月, 年增, …]} → {代號: [當月, 年增]}"""
    return {c: [int(v[2]), None if v[4] is None else round(v[4], 1)] for c, v in d.items() if re.fullmatch(r"[1-9]\d{3}", c) and v[2] is not None}


def merge(hist):
    """每天更新用：把 history.json 的月份併進長期檔；還沒補過歷史也沒關係"""
    H = load()
    for m, d in hist.items():
        H.setdefault(NORM(m), {}).update(slim(d))
    print(f"長期月營收：{len(H)} 個月{'，已更新' if save(H) else '，沒有變動'}", flush=True)


if __name__ == "__main__":
    H = load()
    print(f"歷史已經補齊（{len(H)} 個月，{min(H, key=KEY)}～{max(H, key=KEY)}），不再從公開資訊觀測站抓；新月份由 update_revenue.py 每天併入" if H else "沒有歷史檔")
