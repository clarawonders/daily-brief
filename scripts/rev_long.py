#!/usr/bin/env python3
"""長期月營收 data/rev-long.json.gz：{"m": ["102/1", …], "r": {代號: [當月營收（千元）]}, "y": {代號: [年增 %]}}，沒有資料是 null。
個股總覽畫 24 個月、核心策略看「創兩年新高」、回測都讀這份。
  補歷史（一次性，手動）：rev-backfill.yml → python -u scripts/rev_long.py，從公開資訊觀測站每月彙總表網頁抓（和 update_revenue.py 同一個來源），上市、上櫃、國內、國外（KY）各一頁。已經有的月份跳過，沒抓完再跑會接著抓。
  之後每天：update_revenue.py 抓完最新月份會呼叫 merge()，把 data/history.json 的月份併進來，不用再補。
年增用網頁上的「去年同月增減」，公司重編過的以公布當時為準。環境變數：RL_FROM（起始年月，預設 102/1）、RL_MIN（最多跑幾分鐘，預設 100）"""
import datetime as dt
import gzip
import json
import os
import re
import sys
import time

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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


def page(mk, y, m, kind):
    """一頁 HTML；查無此頁回傳空字串，連不上回傳 None"""
    import requests
    import update_revenue as U
    for k in range(3):
        for host in U.MOPS_HOSTS:
            try:
                r = requests.get(f"{host}/nas/t21/{mk}/t21sc03_{y}_{m}_{kind}.html", timeout=(15, 60), headers={"User-Agent": "Mozilla/5.0"})
                if r.status_code == 404:
                    return ""
                t = r.content.decode("big5hkscs", errors="replace")
                if r.status_code == 200 and len(re.findall(r"<tr", t, flags=re.I)) > 5:
                    return t
                if r.status_code == 200 and re.search("查無|不存在|無資料", t):
                    return ""
            except Exception as e:
                print(f"   [重試 {k + 1}] {mk} {y}/{m} {type(e).__name__}", flush=True)
        time.sleep(15 * (k + 1))
    return None


def main(page=page, gap=2.5):
    import update_revenue as U
    H = load(); a = KEY(os.environ.get("RL_FROM", "102/1")); t = dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))
    end = (t.year - 1911, t.month - 1) if t.month > 1 else (t.year - 1912, 12)
    ms = []; y, m = end
    while (y, m) >= a:                                   # 從最近的往回抓，中途停掉也有用
        ms.append((y, m)); y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    old = {NORM(k): slim(v) for k, v in json.load(open(U.HIST, encoding="utf-8")).items()} if os.path.exists(U.HIST) else {}
    for k, v in old.items():
        H.setdefault(k, {}).update(v)
    todo = [x for x in ms if "%d/%d" % x not in old and len(H.get("%d/%d" % x) or {}) < 800]
    print(f"月營收歷史：{len(ms)} 個月，已有 {len(ms) - len(todo)}，這次抓 {len(todo)} 個月，約 {len(todo) * 4 * (gap + 1) / 60:.0f} 分鐘", flush=True)
    t0 = time.time(); bad = 0; lim = float(os.environ.get("RL_MIN", 100)) * 60; chk = [("%d/%d" % x) for x in ms if "%d/%d" % x in old][-1:]
    for n, (y, m) in enumerate(([KEY(chk[0])] if chk and todo else []) + todo):
        k = f"{y}/{m}"
        if time.time() - t0 > lim:
            print("[時間到] 已存檔，再執行一次會接著抓", flush=True); break
        got, miss = {}, 0
        for mk in ("sii", "otc"):
            for kind in (0, 1):
                x = page(mk, y, m, kind); time.sleep(gap)
                if x is None:
                    miss += 1; continue
                got.update(slim(U.parse_mops_html(x, {}))) if x else None
        if k in old:                                     # 核對：和網站已有的同一個月比
            c = [q for q in got if q in old[k]]; s = sum(got[q][0] == old[k][q][0] for q in c)
            print(f"核對 {k}：兩邊都有 {len(c)} 家，營收相同 {100 * s / max(1, len(c)):.1f}%", flush=True)
            if len(c) < 500 or s / len(c) < .95:
                sys.exit("[停止] 和網站已有的資料對不上，先不存")
            continue
        if miss or len(got) < 800:
            bad += 1; print(f"   [提醒] {k} 只有 {len(got)} 家（{miss} 頁沒抓到），這個月先不存", flush=True)
            if bad >= 4:
                print("[停止] 連續失敗，先存檔", flush=True); break
            continue
        bad = 0; H[k] = got
        i = todo.index((y, m)) + 1; el = time.time() - t0
        print(f"[{i}/{len(todo)}] {'█' * (i * 20 // len(todo)):<20} {i * 100 // len(todo):3}%　{k} {len(got)} 家　約剩 {el / i * (len(todo) - i) / 60:.0f} 分鐘", flush=True)
        if i % 12 == 0:
            save(H)
    save(H)
    left = [x for x in ms if len(H.get("%d/%d" % x) or {}) < 800]
    print(f"{'全部完成' if not left else f'還差 {len(left)} 個月，請再執行一次'}：{len(H)} 個月，{os.path.getsize(FP) // 1024} KB", flush=True)


if __name__ == "__main__":
    main()
