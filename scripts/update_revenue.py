#!/usr/bin/env python3
"""每月營收自動更新：抓最新月營收 → 併入歷史 → 重新計算 → 輸出網頁用資料檔。

流程
  1. 抓 證交所(上市)、櫃買中心(上櫃) 的「每月營業收入彙總表」（官方開放資料，免金鑰）
  2. 把這個月的資料存進 data/history.json（同一個月重複抓會覆蓋，所以公布期間每天跑，名單會越來越完整）
  3. 用最近 13 個月算出各名單、性質、動能，輸出：
       revenue-data.js  已公布公司（網頁平常載入）
       revenue-all.js   尚未公布的公司（搜尋時才載入）

本機測試：設定環境變數 TWSE_REV_FILE / TPEX_REV_FILE 指到 json 檔，就不會連網。
"""
import json, os, sys, datetime as dt
import requests
import pandas as pd

TWSE = "https://openapi.twse.com.tw/v1/opendata/t187ap05_L"
TPEX = "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap05_O"
HIST = os.environ.get("HIST_FILE", "data/history.json")
SEEN = os.environ.get("SEEN_FILE", "data/first_seen.json")   # 每家公司第一次出現在公布名單的日期
TODAY = os.environ.get("TODAY") or dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date().isoformat()   # 台北日期
OUT_DIR = os.environ.get("OUT_DIR", ".")
MIN_PUBLISHED = 100   # 某月至少公布這麼多家，才當作「最新月份」顯示

F = {  # 官方欄位 → 我們存的順序
    "code": "公司代號", "name": "公司名稱", "ind": "產業別", "ym": "資料年月",
    "rev": "營業收入-當月營收", "ly": "營業收入-去年當月營收",
    "yoy": "營業收入-去年同月增減(%)", "mom": "營業收入-上月比較增減(%)",
    "ytd": "累計營業收入-前期比較增減(%)", "note": "備註",
}

def load(url, env):
    p = os.environ.get(env)
    if p:
        return json.load(open(p, encoding="utf-8"))
    # 官方伺服器偶爾很慢或斷線：連線 15 秒、讀取 120 秒，最多試 4 次，每次間隔拉長
    import time
    last = None
    for i in range(4):
        try:
            r = requests.get(url, timeout=(15, 120), headers={"User-Agent": "Mozilla/5.0"})
            r.raise_for_status()
            return r.json()
        except Exception as e:
            last = e
            print(f"[重試] {url} 第 {i+1} 次失敗：{type(e).__name__}")
            if i < 3:
                time.sleep(10 * (i + 1))
    print(f"[警告] {url} 試了 4 次都抓不到：{last}")
    return None

def num(s):
    try:
        return round(float(str(s).replace(",", "").strip()), 4)
    except ValueError:
        return None

def parse(rows, label):
    if not rows:
        sys.exit(f"[錯誤] {label} 沒有資料")
    miss = [v for v in F.values() if v not in rows[0]]
    if miss:
        sys.exit(f"[錯誤] {label} 找不到欄位 {miss}；實際欄位：{list(rows[0].keys())}")
    out = {}
    for r in rows:
        ym = norm_ym(str(r[F["ym"]]).strip())
        note = str(r[F["note"]]).strip()
        out.setdefault(ym, {})[str(r[F["code"]]).strip()] = [
            r[F["name"]], r[F["ind"]], num(r[F["rev"]]), num(r[F["ly"]]),
            num(r[F["yoy"]]), num(r[F["mom"]]), num(r[F["ytd"]]), "" if note in ("-", "無") else note]
    print(f"{label}: " + "、".join(f"{k} 共 {len(v)} 家" for k, v in out.items()))
    return out

def norm_ym(s):
    s = s.strip()
    if "/" in s:
        return s
    if s.isdigit() and len(s) in (5, 6):      # 11510 -> 115/10
        return f"{int(s[:-2])}/{int(s[-2:]):02d}"
    return s

def ym_key(s):
    a, b = s.split("/")
    return int(a), int(b)

MANUAL_DIR = os.environ.get("MANUAL_DIR", "data/manual")

def load_manual():
    """備援：開放資料 API 比公開資訊觀測站慢更新時，把從觀測站下載的 t21sc03_*.csv 放進 data/manual/，
    腳本會把裡面「API 還沒有的公司」補進來（已有的不動）。檔案可以一直留著，不會重複計算。"""
    import csv, glob
    out = {}
    for f in sorted(glob.glob(os.path.join(MANUAL_DIR, "*.csv"))):
        try:
            rows = list(csv.DictReader(open(f, encoding="utf-8-sig")))
        except Exception as e:
            print(f"[略過] {f} 讀不了：{e}"); continue
        if not rows or any(v not in rows[0] for v in F.values()):
            print(f"[略過] {f} 欄位不符（不是觀測站的月營收彙總表 CSV）"); continue
        for ym, d in parse(rows, "手動 " + os.path.basename(f)).items():
            out.setdefault(ym, {}).update(d)
    return out


MOPS_HOSTS = ("https://mopsov.twse.com.tw", "https://mops.twse.com.tw")
MOPS_MARKETS = (("sii", "上市"), ("otc", "上櫃"))

def _cells(tr):
    import re, html as _h
    return [re.sub(r"\s+", " ", _h.unescape(re.sub(r"<[^>]+>", "", c))).strip()
            for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, flags=re.S | re.I)]

def parse_mops_html(text, ind_of):
    """解析觀測站「彙總表」靜態網頁：每家公司一列，共 11 欄。產業別取自表頭「產業別：xxx」，沒有就沿用歷史紀錄。"""
    import re
    out, ind = {}, ""
    for tr in re.findall(r"<tr[^>]*>.*?</tr>", text, flags=re.S | re.I):
        cs = _cells(tr)
        m = re.search(r"產業別\s*[:：]\s*(\S+)", " ".join(cs))
        if m and not (cs and cs[0].isdigit()):
            ind = m.group(1); continue
        if len(cs) < 5:
            continue
        if len(cs) >= 10 and cs[0].isdigit() and len(cs[0]) == 4:
            code = cs[0]
            note = cs[10] if len(cs) > 10 else ""
            out[code] = [cs[1], ind or ind_of.get(code, ""), num(cs[2]), num(cs[4]), num(cs[6]), num(cs[5]), num(cs[9]),
                         "" if note in ("-", "無", "") else note]
    return out

def load_mops(hist):
    """實驗性：直接從公開資訊觀測站的「每月營業收入彙總表」靜態網頁抓最新公布的營收（比開放資料更新得快）。
    抓不到或格式不符就略過，不影響其他流程；日誌會寫出原因，方便調整。"""
    import re
    ind_of = {}
    for d in hist.values():
        for c, v in d.items():
            if v[1]: ind_of[c] = v[1]
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()
    y, m = today.year, today.month - 1
    if m == 0: y, m = y - 1, 12
    tries = [(y, m)]
    out = {}
    local = os.environ.get("MOPS_FILE")        # 本機測試：指到一個 html 檔
    for (yy, mm) in tries:
        ym = f"{yy - 1911}/{mm:02d}"
        got = {}
        for mk, label in MOPS_MARKETS:
            text = None
            if local:
                raw = open(local, "rb").read()
                try:
                    text = raw.decode("big5hkscs")
                except UnicodeDecodeError:
                    text = raw.decode("utf-8", errors="replace")
            else:
                for host in MOPS_HOSTS:
                    url = f"{host}/nas/t21/{mk}/t21sc03_{yy - 1911}_{mm}_0.html"
                    try:
                        r = requests.get(url, timeout=(15, 60), headers={"User-Agent": "Mozilla/5.0"})
                        raw = r.content
                        t = raw.decode("big5hkscs", errors="replace")
                        n = len(re.findall(r"<tr", t, flags=re.I))
                        print(f"[觀測站] {label} {url} -> HTTP {r.status_code}，{len(raw)} bytes，{n} 列")
                        if r.status_code == 200 and n > 20:
                            text = t; break
                        print("[觀測站] 開頭內容：", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))[:150])
                    except Exception as e:
                        print(f"[觀測站] {label} {url} 失敗：{type(e).__name__}: {str(e)[:100]}")
            if not text:
                continue
            part = parse_mops_html(text, ind_of)
            print(f"[觀測站] {label} {ym}：解析出 {len(part)} 家")
            got.update(part)
        if got:
            out[ym] = got
    return out

def update_history():
    hist = json.load(open(HIST, encoding="utf-8")) if os.path.exists(HIST) else {}
    new = {}
    failed = []
    for url, env, label in ((TWSE, "TWSE_REV_FILE", "上市"), (TPEX, "TPEX_REV_FILE", "上櫃")):
        rows = load(url, env)
        if rows is None:
            failed.append(label)
            continue
        for ym, d in parse(rows, label).items():
            new.setdefault(ym, {}).update(d)
    if len(failed) == 2:
        sys.exit("[錯誤] 上市、上櫃都抓不到，這次不更新（資料維持原樣）")
    if failed:
        print(f"[警告] {'、'.join(failed)} 這次抓不到：先沿用已存的資料，其餘照常更新；下次執行會再試")
        for ym, d in new.items():
            for c, v in hist.get(ym, {}).items():
                d.setdefault(c, v)
    before = {ym: set(d) for ym, d in hist.items()}
    manual_added = {}
    for src, tag in ((load_mops(hist), "觀測站網頁"), (load_manual(), "手動 CSV")):
        for ym2, d2 in src.items():
            new.setdefault(ym2, {})
            added = 0
            for c, v in d2.items():
                if c not in new[ym2] and c not in hist.get(ym2, {}):
                    new[ym2][c] = v; added += 1
                    if tag == "手動 CSV":
                        manual_added.setdefault(ym2, set()).add(c)
            print(f"[{tag}] {ym2}：補進 {added} 家（開放資料和已存資料都沒有的）")
            for c, v in hist.get(ym2, {}).items():
                new[ym2].setdefault(c, v)
    for ym, d in new.items():
        if len(d) < len(hist.get(ym, {})):
            print(f"[略過] {ym} 這次只有 {len(d)} 家，比已存的 {len(hist[ym])} 家少，不覆蓋")
            continue
        hist[ym] = d
    keep = sorted(hist, key=ym_key)[-16:]          # 只留最近 16 個月，避免檔案越來越大
    hist = {k: hist[k] for k in keep}
    json.dump(hist, open(HIST, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    track_seen(hist, before, manual_added)
    return hist

def track_seen(hist, before, unknown=None):
    """記下每家公司第一次出現的日期。第一次建立時，已在名單裡的公司日期留空（不知道哪天公布），只有之後新出現的才記今天。
    手動 CSV 補進來的公司也留空：一個檔案可能包含好幾天公布的公司，不能當作「今天才公布」。"""
    unknown = unknown or {}
    seen = json.load(open(SEEN, encoding="utf-8")) if os.path.exists(SEEN) else {}
    for ym, d in hist.items():
        if ym not in seen:
            seen[ym] = {c: "" for c in before.get(ym, ())}
        for c in d:
            if c not in seen[ym]:
                seen[ym][c] = "" if c in unknown.get(ym, ()) else TODAY
    seen = {k: seen[k] for k in hist}
    json.dump(seen, open(SEEN, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    n = sum(1 for v in seen[sorted(hist, key=ym_key)[-1]].values() if v == TODAY)
    print(f"今日（{TODAY}）新出現在最新月份名單：{n} 家")

def build(hist):
    seen = json.load(open(SEEN, encoding="utf-8")) if os.path.exists(SEEN) else {}
    months = [m for m in sorted(hist, key=ym_key)]
    ok = [m for m in months if len(hist[m]) >= MIN_PUBLISHED]
    # 最新月份：公布家數夠多；前面所有月份要齊（至少 13 個月才算得出 12 個月年增）
    ALL = ok[-13:]
    if len(ALL) < 13:
        sys.exit(f"[錯誤] 歷史只有 {len(ALL)} 個月，需要 13 個月")
    MS0, MS = ALL[:1], ALL[1:]
    last_m, prev_m = MS[-1], MS[-2]
    col = lambda m, i: pd.Series({c: v[i] for c, v in hist[m].items()}, dtype=float)
    Y = pd.DataFrame({m: col(m, 4) for m in MS})
    R = pd.DataFrame({m: col(m, 2) for m in MS})
    L = pd.DataFrame({m: col(m, 3) for m in MS})
    R0 = pd.DataFrame({m: col(m, 2) for m in ALL})
    last, prev = hist[last_m], hist[prev_m]

    def r1(v): return None if pd.isna(v) else round(float(v), 1)
    def streak(s):
        n = 0
        for v in reversed(list(s)):
            if pd.notna(v) and v > 0: n += 1
            else: break
        return n

    def met(c, n=13):
        E = ALL[:n]
        hist_r = R0.loc[c, E[:-1]]; med = hist_r.median()
        cur, p = R0.loc[c, E[-1]], R0.loc[c, E[-2]]
        last3, base = R0.loc[c, E[-3:]], R0.loc[c, E[:-3]]; bm = base.median()
        def y3(ms):
            a, b = R.loc[c, ms].sum(), L.loc[c, ms].sum()
            return None if (b <= 0 or pd.isna(a) or pd.isna(b)) else (a / b - 1) * 100
        cur3, pre3 = y3(E[-3:]), y3(E[-6:-3])
        kind = ""
        if med > 0:
            if cur >= 2 * med and p < 1.3 * med: kind = "spike"      # 突起：疑似一次性
            elif bm > 0 and (last3 >= 1.2 * bm).all(): kind = "step"  # 墊高
            else: kind = "flat"
        mo, d = "", None
        if cur3 is not None and pre3 is not None:
            d = cur3 - pre3
            mo = "acc" if d >= 10 else ("dec" if d <= -10 else "keep")
        hi = int(pd.notna(cur) and pd.notna(hist_r.max()) and cur >= hist_r.max())   # 近 13 個月新高（含持平）
        return dict(hi=hi, k=kind, c3=None if cur3 is None else r1(cur3), p3=None if pre3 is None else r1(pre3),
                    d3=None if d is None else r1(d), mo=mo)

    def row(c, src, ys, n, unreported=False):
        t = src[c]
        d = dict(**met(c, n), c=c, n=t[0], i=t[1], y=ys, rv=round(t[2] / 1000), m=r1(pd.Series([t[5]])[0]),
                 a=r1(pd.Series([t[6]])[0]), s=streak(Y.loc[c] if not unreported else Y.loc[c][:-1]))
        sd = seen.get(last_m, {}).get(c, "")
        if sd and not unreported: d["nw"] = sd        # 第一次出現在公布名單的日期；頁面只在「今天」時顯示標籤
        if unreported: d["u"] = 1
        elif t[7]: d["o"] = t[7]
        else: d["o"] = ""
        return d

    x = [c for c, v in last.items() if v[1] != "金融業" and v[4] is not None and v[2] is not None and v[2] > 0 and c in Y.index and c in R0.index and not R0.loc[c, ALL].isna().any()]
    y, rv = Y.loc[x], R.loc[x]
    a, b, c3, c4 = MS[-1], MS[-2], MS[-3], MS[-4]
    g = {"all": x}
    g["turn"] = list(y.index[(y[b] <= 0) & (y[a] > 0)])
    g["long"] = list(y.index[(y > 0).all(axis=1)])
    g["up3"] = list(y.index[(rv[a] > rv[b]) & (rv[b] > rv[c3]) & (rv[c3] > rv[c4]) & (y[a] > 0)])
    g["acc"] = list(y.index[(y[c4] > 0) & (y[c4] < y[c3]) & (y[c3] < y[b]) & (y[b] < y[a])])
    g["neg"] = list(y.index[(y[b] > 0) & (y[a] <= 0)])
    D = {k: [row(c, last, [r1(v) for v in Y.loc[c]], 13) for c in v] for k, v in g.items()}
    D["hi"] = [r for r in D["all"] if r["hi"]]       # 營收創 13 個月新高

    un = [c for c, v in prev.items() if c not in last and v[1] != "金融業" and v[2] is not None and v[2] > 0
          and c in Y.index and not R0.loc[c, ALL[:12]].isna().any()]
    DA = []
    for c in un:
        ys = [r1(v) for v in Y.loc[c]]; ys[-1] = None
        DA.append(row(c, prev, ys, 12, True))

    mm = lambda m: int(m.split("/")[1])
    non_fin_prev = sum(1 for v in prev.values() if v[1] != "金融業")
    META = dict(rep=len(x), tot=non_fin_prev, lbl=f"{last_m.split('/')[0]} 年 {mm(last_m)} 月",
                m4=[mm(m) for m in MS[-4:]], span=f"{MS[0]}～{MS[-1]}", last=last_m, upd=dt.date.today().isoformat())
    js = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
    open(os.path.join(OUT_DIR, "revenue-data.js"), "w", encoding="utf-8").write(f"const MS={js(MS)};const D={js(D)};const META={js(META)};")
    open(os.path.join(OUT_DIR, "revenue-all.js"), "w", encoding="utf-8").write(f"var DA={js(DA)};")
    print(f"最新月份 {last_m}：已公布 {len(x)} 家；" + "、".join(f"{k} {len(v)}" for k, v in D.items() if k != "all") + f"；未公布 {len(DA)} 家")

if __name__ == "__main__":
    h_ = update_history()
    build(h_)
    try:                                               # 長期月營收（個股總覽 24 個月、創兩年新高）
        import rev_long
        rev_long.merge(h_)
    except Exception as e:
        print("[提醒] 長期月營收沒有更新：", type(e).__name__, e)
