#!/usr/bin/env python3
"""型態篩選頁的「核心策略」分頁（pattern.html#day，畫面在 pattern-day-ui.js）：每天收盤後列出符合型態的股票。daily-trade.yml 在籌資風險標籤之後執行。

條件（2026-12-27 定）：
  低點墊高  近 10 日最低收盤 > 再之前 50 日最低收盤
  拉回變淺  近 15 日最大拉回 ≤ 再之前 45 日最大拉回 × 0.85
  RS 前 3 成  63 日漲幅×2＋126 日＋189 日＋252 日，在全部上市櫃股票的百分位 ≥ 70
  離年線 35% 以內、近 15 日最大拉回 15% 以內（12/27 加：前面已經漲一大波、或還在大幅震盪的不要；不滿一年沒有年線的也不列）
  股價 ≥ 10、20 日均成交值 ≥ 0.5 億、離季線 -2% 以上（頁面預設再收到 10% 以內）
分區：放量轉強＝近 5 日有一天漲 3% 以上且量 ≥ 前 50 日均量 1.5 倍；量縮等待＝沒有放量，而且近 3 日均量 ≤ 前 50 日均量；其餘只列名字。
停損參考：近 5 日最低價、季線，取現價下方離得較近的一條（只是參考價位）。
慣性改變：季線／半年線／年線／兩年線裡，近 250 日擋過它最多次（≥2 次）的那條，今天收盤站上。被擋＝靠近到 -3% 以內又跌回 -8% 以下。
回測（同一天和其他股票比，買當天收盤；離季線 -2～10%）：
  先漲 10%（還沒跌 5%）2010～2017 年 33%／31%、2018 年以後 36%／34%；60 日後多 1.0／0.8 點；大盤在季線下時幾乎沒有優勢（0.4／0.2 點）。
  沒有離年線和拉回上限時，60 日後多 0.9／1.1 點、漲一倍的機率較高，但中位數較差（0.5／0.1，加上限後 0.7／0.6）。
  站上 720 日線（頁面預設勾選，可取消；上市不滿三年的照列）：線上的 60 日後多 1.5／1.0 點，線下的反而少 0.5／1.1 點，前後兩段一致。
  週線漂亮（頁面預設勾選，可取消）：近半年週線最大拉回 40% 以內；而且「近 13 週跌破 20 週線逾 18%」和「20 週線 4 週下降逾 1%」不能同時發生。震幅大不算醜，只在平均每週漲跌超過 16% 時標「波動偏高」（12/27 py 看圖校正過）。用日線近似回測：漂亮的 60 日後多 1.3／0.9 點，醜的 -2.8／+0.2 點。
  「剛大跌完、整理不夠久」（60 日內跌逾 25% 且低點在 30 日內）前後兩段相反（-1.7／+1.7 點），不要做成條件。
  長期被壓（180 日有 75% 在季線下）後站上季線：60 日後少 2.8／2.8 點；等站穩、再出長紅、碰到半年線才買也都輸，不要做成買進名單。
  RS 排名單獨用、VCP（拉回遞減＋量縮後突破）、只看季線的慣性改變，都測過沒有優勢，不要做成名單。
營收（12/27 加，py：買的幾乎都是營收明顯成長、展望好，不然就是有強題材）：每檔標近 3 個月平均年增；「營收沒衰退」是可勾的篩選，預設不勾，因為她說大部分是、不是百分之百（確認過符合的禾榮科，2026/12 營收就是衰退的）。
  單看年增照她的習慣列，當篩選幫助很小；有用的是「月營收創 13 個月新高」（12/28 用 2013 年起的月營收回測，次月 11 日起才用，隔天收盤買，60 日比股票池，2015～2026 年）：
    核心策略：近 3 個月創過 13 個月新高的多 2.9 點，沒創過的 -0.3 點；2017 年以前／2018～2022／2023 年以後是 2.8／2.3／3.7，三段一致。
    季線上的放量長紅：4.7 點對 -1.0 點，三段 2.5／4.1／5.8。
    13、24、36 個月差不多（核心 2.9／3.1／3.2，長紅 4.7／4.9／5.1），13 個月是常用的算法，也涵蓋比較多她的買點，所以 ★ 用 13 個月，創兩年新高只多寫出來。
    中位數仍是負的（-1.7），勝率約 46%，靠少數大漲股，要配合停損。
    近 3 個月年增 ≥15% 只多 0.3～1 點、≥50% 反而更差，不要做成條件。前一版用季報、只看年增，所以沒看出來。
  均線糾結名單也用這個當唯一的主要開關（h13＝近 3 個月創過 13 個月新高的全部代號；py 2026-12-31：原本的均線糾結就夠用，其他名單和篩選收進「更多」）。
  做法：`f-hi`「營收創 13 個月新高」可勾、預設不勾；名單上標 ★，同一族群裡排前面。
題材雷達（12/27 加）：groups.json 的題材裡，有成分股當天漲 7% 以上、量 ≥ 前 50 日均量 2 倍、收盤不低於開盤（均成交值 ≥ 0.5 億），就列出那個題材，附 Google 趨勢連結讓人自己看熱度。前 10 個交易日沒出現過的標「新」。
  個股還在季線下的會標出來：60 日內翻倍的 2026 年 0／31、2018～2025 年 0.7%，站在季線上的是 13.3%、4.1%。大盤在季線下 2026 年 21 次平均 -5.9%，但 2018～2025 年和季線上差不多，所以不擋。
  只是提醒該研究哪個題材，不是買點：看到就隔天買整個題材，20 日只比大盤多 1.3 點。測過漲停才算太嚴（26 次熱度跳高只提醒到 19 次，7% 是 24 次），5% 沒有多抓到。
  Google 熱度月資料「當月 ≥ 前 12 個月平均 2.5 倍、前半年沒觸發過，隔月買」26 次：60 日平均 +34%、比大盤多 23 點，但有 8 次賠、靠少數大行情；同題材改用週資料只多 8 點、11 次贏 4 次，和前 4 週或前 30 天比沒有用。樣本少、部分是運氣，不要做成買進名單。
  搜尋詞用「○○股／○○概念股」較準，單用散熱、面板、PCB 平常就很多人搜，跳不出來。Google 擋自動抓取，不要自動化。
輸出 pattern-day.js：用 PAGE_PASSWORD 加密，和型態篩選同一組密碼；勾選紀錄不經過這裡。
  data/ohl/day/YYYY-MM-DD.json.gz：當天全市場開高低（公開資料，每天約 15 KB），畫 K 線用；抓不到就只畫高低和收盤。
收盤價沒有還原一般除息；單日漲跌超過 10.6% 視為除權、減資，不計。
本機測試：PDAY_FILE=輸出路徑 PDAY_NOFETCH=1 PAGE_PASSWORD=test python -u scripts/pattern_day.py"""
import datetime as dt
import glob
import gzip
import json
import os
import re
import sys
import time
import warnings

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import weekly_base as WB
from longpx import R, load

warnings.filterwarnings("ignore")
sw = np.lib.stride_tricks.sliding_window_view
OUT = os.environ.get("PDAY_FILE", f"{R}/pattern-day.js")
ODIR = f"{R}/data/ohl/day"
DAYS, KDAY, KWEEK, KEEP = 5, 90, 78, 120          # 可切換幾天、K 線根數、成績保留幾天
LN = {60: "季線", 120: "半年線", 240: "年線", 480: "兩年線"}

# 題材 → Google 搜尋詞；沒列的用「題材名＋概念股」
GQ = {"資安軟體／服務（含 PQC）": "資安概念股", "記憶體 IC／製造": "記憶體", "記憶體模組／控制": "記憶體", "ABF 載板": "ABF載板", "CCL 銅箔基板": "銅箔基板", "玻纖布／電子材料": "玻纖布", "PCB 硬板": "PCB概念股", "軟板": "軟板概念股",
      "光收發／光被動": "矽光子", "化合物半導體／磊晶": "化合物半導體", "矽晶圓": "矽晶圓", "晶圓代工": "晶圓代工", "封測": "封測股", "IC 設計：ASIC／IP": "ASIC概念股", "IC 設計：手機／網通／介面": "IC設計股", "先進封裝設備": "先進封裝", "探針卡／測試介面": "探針卡",
      "廠務／無塵室工程": "廠務股", "AI 伺服器代工": "AI伺服器概念股", "工業電腦／邊緣 AI": "邊緣AI概念股", "工具機": "工具機", "機殼／導軌／機構": "伺服器機殼", "連接器／線纜": "連接器概念股", "電源供應／BBU": "BBU概念股", "被動元件": "被動元件", "網通設備": "網通股", "低軌衛星／太空": "低軌衛星",
      "光學鏡頭": "光學股", "面板": "面板股", "重電／電力設備": "重電股", "電線電纜": "電線電纜股", "機器人／自動化": "機器人概念股", "軍工／無人機／航太": "軍工股", "汽車零組件": "汽車零組件股", "貨櫃航運": "航運股", "散裝航運": "航運股", "航空": "航空股", "金控": "金控股",
      "營建": "營建股", "鋼鐵": "鋼鐵股", "塑化": "塑化股", "新藥生技": "生技股"}


def gz(p):
    return json.load(gzip.open(p, "rt", encoding="utf-8"))


def js(p):
    s = open(f"{R}/{p}", encoding="utf-8").read()
    return json.JSONDecoder().raw_decode(s[s.index("{"):])[0]


# ---------- 開高低 ----------
def fetch_ohl(d, close):
    """官方每日行情 → {代號: [開, 高, 低]}。收盤價要和網站現有的對得上，才收下（櫃買有時會回別天的資料）"""
    from update_index import num
    from update_trade import get_json, keep
    x, out = dt.date.fromisoformat(d), {}
    for nm, urls in (("上市", [f"https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?date={x:%Y%m%d}&type=ALLBUT0999&response=json"]),
                     ("上櫃", [f"https://www.tpex.org.tw/www/zh-tw/afterTrading/otc?date={x:%Y/%m/%d}&type=EW&response=json"])):
        got = {}
        for u in urls:
            j = get_json(u) or {}
            tb = [(t.get("fields") or [], t.get("data") or []) for t in j.get("tables") or []]
            tb += [(j["fields" + k], j.get("data" + k) or []) for k in ("9", "8", "") if j.get("fields" + k)]
            for f, rows in tb:
                f = [str(a).replace(" ", "").strip() for a in f]
                at = [next((i for i, a in enumerate(f) if a in n), None) for n in (("證券代號", "代號", "股票代號"), ("開盤價", "開盤"), ("最高價", "最高"), ("最低價", "最低"), ("收盤價", "收盤"))]
                if None in at:
                    continue
                for r in rows:
                    if len(r) > max(at) and keep(str(r[at[0]]).strip()):
                        v = [num(r[i]) for i in at[1:]]
                        if all(v):
                            got[str(r[at[0]]).strip()] = v
            if got:
                break
        cmp_ = [abs(v[3] - close[c]) < 1e-6 for c, v in got.items() if close.get(c)]
        good = len(cmp_) > 200 and sum(cmp_) / len(cmp_) >= .95
        print(f"  {d} {nm}：{len(got)} 檔，收盤相同 {100 * sum(cmp_) / max(1, len(cmp_)):.0f}%{'' if good else '，不採用'}", flush=True)
        if good:
            out.update({c: v[:3] for c, v in got.items()})
        time.sleep(3)
    return out if len(out) > 1000 else None


def ohl_loader(D, C, P):
    """回 f(代號, 位置) → [開, 高, 低]，沒有就是 None"""
    yr, new, day = {}, {}, {}
    todo = []
    for t in range(max(0, len(D) - 20), len(D)):
        d = D[t]
        y = f"{R}/data/ohl/ohl-{d[:4]}.json.gz"
        if d[:4] not in yr:
            yr[d[:4]] = gz(y) if os.path.exists(y) else {"dates": []}
        if d not in yr[d[:4]]["dates"] and not os.path.exists(f"{ODIR}/{d}.json.gz"):
            todo.append(t)
    if todo and not os.environ.get("PDAY_NOFETCH"):
        print(f"開高低：要補 {len(todo)} 天", flush=True)
        for n, t in enumerate(todo, 1):
            try:
                x = fetch_ohl(D[t], {c: float(P[t, i]) for i, c in enumerate(C) if P[t, i] == P[t, i]})
                if x:
                    os.makedirs(ODIR, exist_ok=True)
                    cs = sorted(x)
                    with gzip.GzipFile(f"{ODIR}/{D[t]}.json.gz", "wb", 9, mtime=0) as f:
                        f.write(json.dumps({"c": ",".join(cs), "v": [x[c] for c in cs]}, separators=(",", ":")).encode())
            except Exception as e:
                print("  [提醒]", D[t], type(e).__name__, e, flush=True)
            print(f"  [{n}/{len(todo)}] {n * 100 // len(todo)}%", flush=True)

    def get(c, t):
        d = D[t]
        if d not in new:
            p = f"{ODIR}/{d}.json.gz"
            if d[:4] not in yr:
                y = f"{R}/data/ohl/ohl-{d[:4]}.json.gz"
                yr[d[:4]] = gz(y) if os.path.exists(y) else {"dates": []}
            Y = yr[d[:4]]
            if os.path.exists(p):
                x = gz(p); new[d] = dict(zip(x["c"].split(","), x["v"]))
            elif d in Y["dates"]:
                i = Y["dates"].index(d); new[d] = None; day[d] = (Y, i)
            else:
                new[d] = {}
        if new[d] is None:
            Y, i = day[d]
            return [(Y[k].get(c) or [])[i] if i < len(Y[k].get(c) or []) else None for k in "ohl"]
        return new[d].get(c) or [None] * 3
    return get


# ---------- 成交值（億） ----------
def values(D, C):
    ci = {c: i for i, c in enumerate(C)}; pos = {d: t for t, d in enumerate(D)}
    V = np.full((len(D), len(C)), np.nan); got = set()
    for f in sorted(glob.glob(f"{R}/data/hist/px-*.json.gz")):
        if f[-12:-8] < D[0][:4]:
            continue
        y = gz(f)
        ix = [(j, pos[d]) for j, d in enumerate(y["dates"]) if d in pos]
        for c, a in (y.get("v") or {}).items():
            if c in ci:
                for j, t in ix:
                    if j < len(a) and a[j]:
                        V[t, ci[c]] = a[j]
        got |= {t for _, t in ix}
    TV = json.load(open(f"{R}/data/tv-history.json", encoding="utf-8")) if os.path.exists(f"{R}/data/tv-history.json") else {}
    try:
        T = js("revenue-trade.js"); TV[T["d"]] = {c: v[0] for c, v in T["v"].items() if v and v[0]}
    except Exception:
        pass
    for t, d in enumerate(D):
        if t in got:
            continue
        x = TV.get(d)
        for c, v in (x or {}).items():
            if c in ci and v:
                V[t, ci[c]] = v
    miss = [D[t] for t in range(len(D) - 80, len(D)) if np.isnan(V[t]).all()]
    if miss:
        print("[提醒] 近 80 日缺成交值：", miss, flush=True)
    return V


def listed(pwd):
    """型態篩選其他名單（均線糾結、週線大底的買點區和等拉回）的代號，讀 top100.py 剛加密好的 pattern-secret.js。用來讓每一檔都附 K 線，點開的版面才會一致"""
    try:
        import base64
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        e = js("pattern-secret.js"); b = lambda k: base64.b64decode(e[k])
        x = AESGCM(PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=b("s"), iterations=e["n"]).derive(pwd.encode())).decrypt(b("i"), b("c"), None)
        S = json.loads(gzip.decompress(x) if x[:2] == b"\x1f\x8b" else x); out = {r["c"] for r in S.get("ext") or []}
        for r in js("top100-data.js")["rows"]:               # 條件和 pattern.html 的 maHit() 相同，要一起改
            m = {**r, **(S.get("rx") or {}).get(r["c"], {})}; g = m.get
            if None in (g("z"), g("mg"), g("m20"), g("m60"), g("m120"), g("s20"), g("r120"), g("r60"), g("dd")):
                continue
            if m["z"] >= 30 and m["mg"] <= 9 and m["z"] > max(m["m20"], m["m60"], m["m120"], g("m240") or 0) and m["s20"] > 0 and -15 <= m["r120"] <= 25 and m["r60"] <= 20 and m["dd"] >= -40:
                out.add(r["c"])
        return out | {r["c"] for r in (S.get("wb") or {}).get("rows") or [] if r.get("g") in ("b", "w")}
    except Exception as e:
        print("[提醒] 讀不到其他名單，那些股票點開只有收盤線圖：", type(e).__name__, flush=True)
        return set()


def old_hist(pwd):
    """上一次的名單成績（加密在輸出檔裡）"""
    p = f"{R}/pattern-day.js"
    if not os.path.exists(p):
        return {}
    try:
        import base64
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        e = js("pattern-day.js"); b = lambda k: base64.b64decode(e[k])
        key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=b("s"), iterations=e["n"]).derive(pwd.encode())
        return json.loads(gzip.decompress(AESGCM(key).decrypt(b("i"), b("c"), None))).get("hist") or {}
    except Exception as e:
        print("[提醒] 讀不到上次的名單成績，從這次重新記：", type(e).__name__, flush=True)
        return {}


def prep():
    """收盤價、成交值和各項指標；build() 和 core_days() 共用，條件只寫在這裡"""
    t0 = time.time()
    D, CL = load("2022-10-01")
    C = [c for c in CL if re.fullmatch(r"[1-9]\d{3}", c) and any(CL[c][-10:])]
    D = D[-1000:]; P = np.array([[np.nan if not v else v for v in CL[c][-1000:]] for c in C], float).T
    N, M = P.shape; ci = {c: i for i, c in enumerate(C)}
    if N < 700:
        sys.exit(f"收盤價只有 {N} 天，不夠算")
    TW = json.load(open(f"{R}/data/index.json", encoding="utf-8"))["t"]
    tw = np.array([TW.get(d) or np.nan for d in D[-80:]], float)
    V = values(D, C)
    print(f"收盤價 {D[0]}～{D[-1]}，{M} 檔（{time.time() - t0:.0f} 秒）", flush=True)
    F = P.copy()
    for t in range(1, N):
        m = np.isnan(F[t]); F[t, m] = F[t - 1, m]
    r = F[1:] / F[:-1] - 1
    r = np.nan_to_num(np.where(np.abs(r) > .106, 0, r))
    A = np.vstack([np.ones(M), np.cumprod(1 + r, 0)]); A[np.isnan(F)] = np.nan
    live = ~np.isnan(P); rr = np.vstack([np.full(M, np.nan), r])

    def lag(X, k):
        return np.vstack([np.full((k, M), np.nan), X[:-k]])

    def roll(X, n, f):
        o = np.full((N, M), np.nan)
        for q in range(0, M, 200):
            o[n - 1:, q:q + 200] = f(sw(X[:, q:q + 200], n, axis=0), -1)
        return o

    drop = lambda w, _: 1 - np.min(w / np.maximum.accumulate(w, -1), -1)
    MA = {n: roll(A, n, np.mean) for n in (20, 60, 120, 240, 480, 720)}
    m20, m60 = MA.pop(20), MA[60]; di = A / m60 - 1
    VO = np.nan_to_num(V / P); v50 = lag(roll(VO, 50, np.mean), 1); v3 = roll(VO, 3, np.mean); TV = roll(np.nan_to_num(V), 20, np.mean)
    g = lambda n: A / lag(A, n) - 1
    s = 2 * g(63) + g(126) + g(189) + g(252); s[~live] = np.nan
    cnt = (~np.isnan(s)).sum(1, keepdims=True)
    RS = np.where(np.isnan(s), np.nan, s.argsort(1).argsort(1) / np.maximum(cnt - 1, 1) * 100)
    d15, d45 = roll(A, 15, drop), lag(roll(A, 45, drop), 15)
    CORE = live & (P >= 10) & (TV >= .5) & (RS >= 70) & (roll(A, 10, np.min) > lag(roll(A, 50, np.min), 10)) & (d15 <= .85 * d45) & (di >= -.02) & (A <= 1.35 * MA[240]) & (d15 <= .15)
    hot = (rr >= .03) & (VO >= 1.5 * v50)
    print(f"指標完成（{time.time() - t0:.0f} 秒）", flush=True)
    WK = {}

    def weeks(t):
        if t not in WK:
            WK[t] = WB.week_ends(D[:t + 1])
        return WK[t]

    def wq(t, i):
        """週線：[近 13 週收盤離 20 週線最低幾 %, 20 週線近 4 週變化 %, 近半年週收盤最大拉回 %, 近 13 週平均每週漲跌幾 %]；上市太短回傳 None"""
        w = A[weeks(t), i]; w = w[~np.isnan(w)]
        if len(w) < 32:
            return None
        h = w[-27:]
        return [round(float(min(w[j] / w[j - 19:j + 1].mean() - 1 for j in range(len(w) - 13, len(w)))) * 100, 1),
                round(float(w[-20:].mean() / w[-24:-4].mean() - 1) * 100, 1), round(float((1 - h / np.maximum.accumulate(h)).max()) * 100),
                round(float(np.abs(w[-13:] / w[-14:-1] - 1).mean()) * 100, 1)]

    return D, C, P, N, M, ci, tw, V, A, live, rr, MA, m20, m60, di, VO, v50, v3, TV, RS, d15, d45, CORE, hot, lag, roll, weeks, wq, F, r


def zone(hot, v3, v50, t, i):
    """(分區, 幾天前放量, 近 3 日均量是前 50 日均量的幾倍)"""
    a = next((k for k in range(5) if hot[t - k, i]), None); q = float(v3[t, i] / v50[t, i]) if v50[t, i] else 9
    return "h" if a is not None else "q" if q <= 1 else "o", a, q


def core_days(want):
    """篩選紀錄用（pattern_log.py 呼叫）：指定日期的名單 → {日期: "2609h 1216q"}，h 放量轉強、q 量縮等待。
    範圍和頁面預設看到的一樣：離季線 10% 內、站上 720 日線、週線漂亮（規則同 pattern-day-ui.js 的 pas0()，要一起改）"""
    D, C, P, N, M, ci, tw, V, A, live, rr, MA, m20, m60, di, VO, v50, v3, TV, RS, d15, d45, CORE, hot, lag, roll, weeks, wq, F, r = prep(); pos = {d: t for t, d in enumerate(D)}; out = {}
    todo = [d for d in sorted(want) if pos.get(d, 0) >= 720]
    for n, d in enumerate(todo, 1):
        t = pos[d]; L = []
        for i in np.where(CORE[t])[0]:
            z = zone(hot, v3, v50, t, i)[0]
            if z == "o" or round(float(di[t, i] * 100), 1) > 10 or A[t, i] <= MA[720][t, i]:
                continue
            w = wq(t, i)
            if w and (w[2] > 40 or (w[0] < -18 and w[1] < -1)):
                continue
            L.append(C[i] + z)
        out[d] = " ".join(sorted(L))
        if n % 10 == 0 or n == len(todo):
            print(f"[{n}/{len(todo)}] {n * 100 // len(todo)}%  {d}：核心策略 {len(L)} 檔", flush=True)
    return out


def build():
    D, C, P, N, M, ci, tw, V, A, live, rr, MA, m20, m60, di, VO, v50, v3, TV, RS, d15, d45, CORE, hot, lag, roll, weeks, wq, F, r = prep()
    ohl = ohl_loader(D, C, P)

    SI = js("sector-index.js"); IND, NM = {}, {}
    for k, x in SI["g"].items():
        for m in x["m"]:
            NM.setdefault(m[0], m[1])
            if x.get("t") == "產業":
                IND.setdefault(m[0], k)
    for c, v in js("revenue-trade.js")["v"].items():
        NM[c] = v[4]
    FU = js("funding-data.js") if os.path.exists(f"{R}/funding-data.js") else {"f": {}, "a": ""}
    FA = set(FU["a"].split(","))

    def fund(c):
        f = FU["f"].get(c)
        return [f["l"], f["h"]] if f and f["l"] else None if c in FA else ["w", []]

    # 月營收：[近 3 個月平均年增 %, 比再前 3 個月多幾點, 連續成長幾個月, 1＝13 個月新高、2＝也是兩年新高, 近 3 個月裡最近一次創 13 個月新高是幾個月前（0＝最新月份，-1＝沒有）]
    RV = {}
    try:
        s_ = open(f"{R}/revenue-data.js", encoding="utf-8").read(); k_ = "const D="
        for z in json.JSONDecoder().raw_decode(s_[s_.index(k_) + len(k_):].lstrip())[0]["all"]:
            if z.get("c3") is not None:
                RV[z["c"]] = [z["c3"], z.get("d3") or 0, z.get("s") or 0, 1 if z.get("hi") else 0, -1]
        import rev_long
        H_ = rev_long.load(); ms_ = sorted(H_, key=rev_long.KEY)[-26:]
        if len(ms_) == 26:                               # 每個月都和它自己往前 13／24 個月比，容許缺 1／2 個月
            for c, z in RV.items():
                a_ = [(H_[m].get(c) or [None])[0] for m in ms_]

                def hi_(b, w):
                    v = [x for x in a_[26 - b - w:26 - b] if x is not None]
                    return bool(a_[25 - b]) and len(v) >= w - w // 12 and a_[25 - b] >= max(v)
                z[4] = next((b for b in (0, 1, 2) if hi_(b, 13)), -1)
                z[3] = 0 if z[4] < 0 else 2 if hi_(z[4], 24) else 1
    except Exception as e:
        print("[提醒] 讀不到月營收：", type(e).__name__, e, flush=True)

    def base(t, i):
        lo = t - 560
        x = WB.analyse([None if v != v else float(v) for v in A[lo:t + 1, i]], WB.week_ends(D[lo:t + 1]))
        return x["bl"] if x else 0

    def stop(t, i, c):
        p = float(P[t, i]); lows = [x for x in (ohl(c, u)[2] for u in range(t - 4, t + 1)) if x]
        cand = ([(min(lows), "近5日低")] if lows else []) + [(float(m60[t, i] / A[t, i]) * p, "季線")]
        below = [x for x in cand if x[0] <= p * .99]
        v, n = max(below) if below else cand[0] if lows and lows and min(lows) <= p else (p, "收盤")
        return [round(v, 2), n, round((v / p - 1) * 100, 1)]

    days, used, hist = [], set(), {}
    for t in range(N - DAYS, N):
        L = []
        for i in np.where(CORE[t])[0]:
            c = C[i]; z_, a, q = zone(hot, v3, v50, t, i)
            L.append({"c": c, "z": z_, "a": a, "p": round(float(P[t, i]), 2), "g": round(float(rr[t, i] * 100), 1), "rs": round(float(RS[t, i])),
                      "di": round(float(di[t, i] * 100), 1), "v": round(q * 100), "dd": [round(float(d45[t, i] * 100)), round(float(d15[t, i] * 100))], "dy": round(float(A[t, i] / MA[240][t, i] - 1) * 100), "d3": None if np.isnan(MA[720][t, i]) else round(float(A[t, i] / MA[720][t, i] - 1) * 100, 1), "wq": wq(t, i), "wb": base(t, i), "st": stop(t, i, c)})
            if L[-1]["di"] <= 10 and t == N - 1:            # K 線只附最新一天的名單，省空間
                used.add(c)
        k = len(tw) - (N - t); q60 = float(np.nanmean(tw[k - 59:k + 1]))
        days.append({"d": D[t], "l": L, "tw": round(float(tw[k]), 1), "q": round(q60, 1), "chg": round(float(tw[k] / tw[k - 1] - 1) * 100, 2), "hi": round(float(tw[k] / np.nanmax(tw[k - 59:k + 1]) - 1) * 100, 1)})
        hist[D[t]] = " ".join(x["c"] for x in L if x["di"] <= 10)
        z = {k: sum(x["z"] == k and x["di"] <= 10 for x in L) for k in "hqo"}
        print(f"{D[t]}：符合 {len(L)} 檔；離季線 10% 內 放量 {z['h']}、量縮 {z['q']}、其餘 {z['o']}", flush=True)

    def blocked(x):
        n, st = 0, False
        for v in x:
            if v > .02:
                st = False
            elif v >= -.03:
                st = True
            elif v <= -.08 and st:
                n += 1; st = False
        return n
    hab = []
    for t in range(N - DAYS, N):
        for i in np.where(live[t] & (P[t] >= 10) & (TV[t] >= .1))[0]:
            b = (0, 0)
            for k in LN:
                m = MA[k]
                x = A[t - 250:t + 1, i] / m[t - 250:t + 1, i] - 1
                if not (x[-1] >= 0 > x[-2]) or np.isnan(x).any() or (x[:-1] >= 0).sum() > 25:
                    continue
                n = blocked(x[:-1])
                if n >= 2 and n >= b[0]:
                    b = (n, k)
            if b[0]:
                c = C[i]
                hab.append({"d": D[t], "c": c, "ln": LN[b[1]], "n": b[0], "p0": round(float(P[t, i]), 2), "rs": None if RS[t, i] != RS[t, i] else round(float(RS[t, i])),
                            "p": None if P[-1, i] != P[-1, i] else round(float(P[-1, i]), 2), "on": bool(A[-1, i] >= MA[b[1]][-1, i]), "tv": round(float(TV[-1, i]), 2), "_k": b[1]})
    hab.sort(key=lambda x: (x["d"] != D[-1], not x["on"], x.pop("_k") != 480, -(x["rs"] or 0)))
    print(f"慣性改變：近 {DAYS} 日 {len(hab)} 檔", flush=True)

    # 題材雷達
    TH = {k: [ci[c] for c in v if c in ci] for k, v in json.load(open(f"{R}/groups.json", encoding="utf-8"))["themes"].items()}
    big = live & (P >= 10) & (TV >= .5) & (rr >= .07) & (VO >= 2 * v50)
    red = {}
    for t in range(N - DAYS - 10, N):
        red[t] = {i for i in np.where(big[t])[0] if (ohl(C[i], t)[0] or 0) <= P[t, i]}
    rad = []
    for t in range(N - DAYS, N):
        for k, ix in TH.items():
            m = sorted((i for i in ix if i in red[t]), key=lambda i: -rr[t, i])
            if m:
                rad.append({"d": D[t], "k": k, "q": GQ.get(k, k + "概念股"), "new": not any(red[u] & set(ix) for u in range(t - 10, t)), "n": len(ix), "up": round(float(np.nanmean(rr[t, ix]) * 100), 1),
                            "m": [[C[i], round(float(rr[t, i] * 100), 1), round(float(VO[t, i] / v50[t, i]), 1), int(di[t, i] < 0)] for i in m], "a": [C[i] for i in ix]})
    rad.sort(key=lambda x: (not x["new"], -len(x["m"]), -x["up"]))
    with open(os.environ.get("RAD_FILE") or f"{R}/data/ohl/day/radar.json", "w", encoding="utf-8") as f:        # 公開版，給盤後整理和盤前速覽：只有漲幅和量，不可以放核心策略名單
        f.write(json.dumps([{"d": x["d"], "k": x["k"], "new": x["new"], "m": [[c, NM.get(c, c), g, v] for c, g, v, _ in x["m"]]} for x in rad], ensure_ascii=False, separators=(",", ":")))
    print(f"題材雷達：{'、'.join(d[5:] + ' ' + str(sum(x['d'] == d for x in rad)) for d in D[-DAYS:])} 個題材", flush=True)

    # 名單外、最近一起漲的股票（update_sector_index.py 的 radar，2026-12-27 從族群指數頁搬來）：a＝跟著現有題材走、但沒收錄；w＝還沒有名字的組合
    ra, rw = {}, []
    for z in (SI.get("radar") or {}).get("g") or []:
        n = {}
        for m in z["m"]:
            for k in m[5] or []:
                n[k] = n.get(k, 0) + 1
        t = max(n.items(), key=lambda v: v[1]) if n else None
        host = z.get("known") or (t[0] if t and t[1] >= 2 and t[1] / len(z["m"]) >= .4 else None)
        if host:
            o = ra.setdefault(host, {"k": host, "days": 0, "m": {}}); o["days"] = max(o["days"], z.get("days") or 1)
            o["m"].update({m[0]: [m[0], m[1], round(m[3])] for m in z["m"] if host not in (m[5] or [])})
        else:
            rw.append({"days": z.get("days") or 1, "r5": round(z["r5"]), "ind": z["ind"], "m": [[m[0], m[1], round(m[3])] for m in z["m"]]})
    clu = {"d": (SI.get("radar") or {}).get("d"), "a": sorted(({**o, "m": sorted(o["m"].values(), key=lambda m: -m[2])} for o in ra.values() if o["m"]), key=lambda o: -o["days"]),
           "w": sorted(rw, key=lambda o: (-o["days"], -o["r5"]))}
    print(f"名單外一起漲：跟著題材 {len(clu['a'])} 個、新組合 {len(clu['w'])} 組", flush=True)

    # K 線壓成整數差值（倉庫每天只多約 100 KB）：u＝1 元切成幾格；c＝210 日收盤（逐日差）；k＝近 90 日 [開−收, 高−max(開,收), min(開,收)−低, 量（兩位有效數字）]，開是 null 表示沒有開盤價；w＝週線 [收盤差, 開−收, 高…, 低…]；y＝年線
    we = weeks(N - 1); K = {}
    r2 = lambda v: int(float(f"{v:.2g}")) if v > 0 else 0
    used |= {c for c in listed(os.environ.get("PAGE_PASSWORD", "")) if c in ci and live[-1, ci[c]]}
    for c in sorted(used):
        i = ci[c]; last = float(F[-1, i]); u = 100 if last < 100 else 10 if last < 1000 else 1; I = lambda x: int(round(x * u))
        cl = [0 if P[t, i] != P[t, i] else I(float(P[t, i])) for t in range(N - KDAY - 120, N)]
        k = []
        for t in range(N - KDAY, N):
            p = float(P[t, i])
            if p != p:
                k.append(0); continue
            o, h, l = ohl(c, t); z = I(p); o1 = z if o is None else I(o); hi, lo = max(o1, z), min(o1, z)
            k.append([None if o is None else o1 - z, max(0, I(h or p) - hi), max(0, lo - I(l or p)), r2(float(VO[t, i] * 1e5))])
        z = float(F[-1, i] / A[-1, i]); w, pc = [], 0        # 週線：還原到現在的價位
        for a, b in zip(we[-KWEEK - 1:-1], we[-KWEEK:]):
            ts = [t for t in range(a + 1, b + 1) if live[t, i]]
            if not ts:
                w.append(0); continue
            q = [[(x or float(P[t, i])) * float(A[t, i] / P[t, i]) * z for x in ohl(c, t)] for t in ts]; e = [float(A[t, i]) * z for t in ts]
            o1, c1 = I(q[0][0]), I(e[-1]); hi, lo = max([I(x[1]) for x in q] + [o1, c1]), min([I(x[2]) for x in q] + [o1, c1])
            w.append([c1 - pc, o1 - c1, hi - max(o1, c1), min(o1, c1) - lo]); pc = c1
        y = [None if m != m else I(float(m) * z) for m in MA[240][N - KDAY:, i]]; ys = [v for v in y if v is not None]        # 年線（還原到現在的價位）：[前面幾天沒有, 第一個值, 逐日差…]
        yr = [len(y) - len(ys)] + ([ys[0]] + [b - a for a, b in zip(ys, ys[1:])] if ys else [])
        K[c] = {"y": yr, "u": u, "c": [cl[0]] + [y - x for x, y in zip(cl, cl[1:])], "k": k, "w": w}
    # 法說觀察用：全市場近 45 天成交量（張，兩位有效數字；公開資料，放在 data/ohl/day 一起提交）
    os.makedirs(f"{R}/data/ohl/day", exist_ok=True); VD = 45
    vj = {c: [r2(float(x) * 1e5) if x == x else 0 for x in VO[N - VD:, i]] for i, c in enumerate(C) if re.fullmatch(r"[1-9]\d{3}", c) and live[-1, i]}
    with open(os.environ.get("VOL_FILE") or f"{R}/data/ohl/day/vol.json", "w", encoding="utf-8") as f:
        f.write(json.dumps({"dates": D[-VD:], "v": vj}, separators=(",", ":")))
    print(f"成交量：{len(vj)} 檔、{VD} 天", flush=True)
    mem = {}
    for c in C:
        if IND.get(c) and TV[-1, ci[c]] >= .5:
            mem[IND[c]] = mem.get(IND[c], 0) + 1
    seen = {x["c"] for y in days for x in y["l"]} | {x["c"] for x in hab} | {c for x in rad for c in x["a"]} | used
    return {"mem": mem, "dates": D[-DAYS:], "days": days, "hab": hab, "rad": rad, "clu": clu, "kd": D[N - KDAY:], "wd": [D[k] for k in we[-KWEEK:]], "nm": {c: [NM.get(c, c), IND.get(c, "")] for c in sorted(seen)},
            "rv": {c: RV[c] for c in sorted(seen) if c in RV}, "h13": [c for c in sorted(RV) if RV[c][4] >= 0], "fu": {c: fund(c) for c in sorted(seen) if fund(c)}, "K": K, "hist": hist}


def main():
    pwd = os.environ.get("PAGE_PASSWORD", "")
    if not pwd:
        return print("[提醒] 沒有設定 PAGE_PASSWORD，核心策略不更新")
    from top100 import encrypt_secret
    old = old_hist(pwd); x = build(); h = {**old, **x["hist"]}
    x["hist"] = {d: h[d] for d in sorted(h)[-KEEP:]}
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("var PDAY=" + json.dumps(encrypt_secret(x, pwd), separators=(",", ":")) + ";\n")
    print(f"完成：{x['dates'][-1]}，K 線 {len(x['K'])} 檔，{os.path.getsize(OUT) // 1024} KB（已加密）", flush=True)
    return x


if __name__ == "__main__":
    main()
