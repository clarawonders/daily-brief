#!/usr/bin/env python3
"""處置股：處置中、哪天出關、快被處置。來源是證交所、櫃買中心的公布資料，只收股票（四碼代號），權證和可轉債不收。

輸出：data/punish.json      網頁讀的最新清單
        at 更新時間（台北）
        p  處置中或即將開始 [{c 代號, n 名稱, m 上市／上櫃, a 公布日, s 開始, e 最後一天, o 恢復正常交易的第一天, x 累計次數, r 原因, w 措施}]
        w  注意次數累計、可能達處置標準 [{c, n, m, t 官方說明}]
        src 每個來源的狀況 {ok 這次有沒有抓到, at 最後一次抓到的時間, n 筆數, f 欄位, url}；ok 是 false 時，清單沿用上次的，網頁要寫出來，不能當成沒有處置股
      data/punish-log.json  歷次處置紀錄（2026-08-10 新制起），以後看出關前後的表現用
處置規則 2026-08-10 改過（5 或 7 個營業日、約 2 分鐘撮合），天數一律讀官方起訖日，不自己推算。
o 用 data/calendar-fixed.json 的台股休市日算；颱風假等臨時休市時，官方會改訖日，下次抓就會更新。"""
import datetime as dt, json, os, re, sys, time
import requests

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPE = dt.timezone(dt.timedelta(hours=8))
OUT, LOG = "data/punish.json", "data/punish-log.json"
NEW = dt.date(2026, 8, 10)                       # 新制上路，歷史從這天補起
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
SWG = "https://www.tpex.org.tw/openapi/swagger.json"
F = {"c": ("證券代號", "代號", "SecuritiesCompanyCode", "Code"), "n": ("證券名稱", "名稱", "CompanyName", "Name"), "a": ("公布日期", "Date"),
     "x": ("累計", "NumberOfAnnouncement"), "d": ("處置起迄時間", "處置起訖時間", "起迄", "起訖", "DispositionPeriod", "Period"),
     "r": ("處置條件", "處置原因", "ReasonsOfDisposition", "DispositionReasons", "Reason"), "w": ("處置措施", "DispositionMeasures", "Measure")}


def jload(p, d):
    try:
        return json.load(open(f"{R}/{p}", encoding="utf-8"))
    except Exception:
        return d


def get(url, params=None):
    for k in range(3):
        try:
            r = requests.get(url, params=params, timeout=(15, 60), headers=H)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            print(f"   第 {k+1} 次失敗：{str(e)[:120]}", flush=True)
            time.sleep(4 * (k + 1))
    return None


def clean(v):
    """去掉標籤，和櫃買接在股名後面的連結（../../mainboard/…）"""
    s = re.sub(r"\(\.\./[^)]*\)", "", re.sub(r"<[^>]+>", "", str(v if v is not None else "")))
    return re.sub(r"\s+", " ", s).strip()


def table(j):
    """三種格式都轉成 [{欄位: 值}]：開放資料的清單、證交所 fields/data、櫃買 tables。格式看不懂回傳 None（和「0 筆」分開）"""
    if isinstance(j, list):
        return [{str(k): clean(v) for k, v in x.items()} for x in j if isinstance(x, dict)]
    if not isinstance(j, dict):
        return None
    T = j.get("tables") if isinstance(j.get("tables"), list) else [j]
    out, seen = [], False
    for t in T:
        f, d = (t or {}).get("fields"), (t or {}).get("data")
        if isinstance(d, list) and (f or not d):
            seen = True
            out += [dict(zip([clean(a) for a in f or []], map(clean, x))) for x in d]
    if not seen and re.search(r"沒有符合|查無|無資料", str(j.get("stat", ""))):
        return []
    return out if seen else None


def pick(x, names):
    for n in names:                              # 先找完全相同的欄位，再找包含的
        for exact in (True, False):
            for k, v in x.items():
                if (k == n) if exact else (n.lower() in k.lower()):
                    return v
    return ""


def dates(s):
    o = []
    for y, m, d in re.findall(r"(\d{3,4})[/\-.年]?(\d{2})[/\-.月]?(\d{2})", s):
        try:
            o.append(dt.date(int(y) + (1911 if int(y) < 1911 else 0), int(m), int(d)))
        except ValueError:
            pass
    return o


def holidays():
    j = jload("data/calendar-fixed.json", {})
    H_ = set()
    for v in j.values() if isinstance(j, dict) else [j]:
        for x in v if isinstance(v, list) else []:
            if isinstance(x, dict) and str(x.get("t", "")).startswith("台股休市"):
                a = dt.date.fromisoformat(x["d"]); b = dt.date.fromisoformat(x.get("e") or x["d"])
                while a <= b:
                    H_.add(a); a += dt.timedelta(1)
    return H_


def nxt(d, hol):
    d += dt.timedelta(1)
    while d.weekday() > 4 or d in hol:
        d += dt.timedelta(1)
    return d


def stock(c):
    return bool(re.fullmatch(r"[1-9]\d{3}", c))


def punish(rows, mk, hol):
    """整理處置清單；股票起訖日解析不了就回傳 None，寧可算這次失敗，也不要漏掉"""
    out, bad = [], 0
    for x in rows:
        c = pick(x, F["c"])
        if not stock(c):
            continue
        D = dates(pick(x, F["d"])); A = dates(pick(x, F["a"]))
        if len(D) < 2 or D[1] < D[0]:
            bad += 1; print("   起訖日看不懂：", x, flush=True); continue
        n = re.search(r"\d+", pick(x, F["x"]))
        out.append({"c": c, "n": pick(x, F["n"]), "m": mk, "a": A[0].isoformat() if A else "", "s": D[0].isoformat(), "e": D[1].isoformat(),
                    "o": nxt(D[1], hol).isoformat(), "x": int(n.group()) if n else None, "r": pick(x, F["r"])[:60], "w": pick(x, F["w"])[:30]})
    return None if bad and not out else out


def warn(rows, mk):
    out = {}
    for x in rows:
        c = pick(x, F["c"])
        if stock(c):
            t = max((v for v in x.values() if re.search(r"次|連續|累計", v)), key=len, default="")
            out[c] = {"c": c, "n": pick(x, F["n"]), "m": mk, "t": re.sub(r"(次)(?=\d{2,3}年)", r"\1；", t)[:120]}
    return list(out.values())


def spans(a, b):
    while a <= b:
        e = min(a + dt.timedelta(27), b); yield a, e; a = e + dt.timedelta(1)


def tpex_paths():
    """櫃買開放資料的路徑從官方說明檔找，名稱改了也不用改程式"""
    P = (get(SWG) or {}).get("paths") or {}
    d = w = None
    for p, v in P.items():
        s = json.dumps(v, ensure_ascii=False)
        g = (v or {}).get("get") or {}
        h = f"{g.get('summary','')} {g.get('description','')}"
        if "處置" not in h and "注意" not in h or "興櫃" in h or "esb" in p:
            continue
        print(f"   櫃買說明檔：{p} {h.strip()[:60]}", flush=True)
        if "注意" in h and re.search(r"累計|處置標準", h):
            w = w or p
        elif "處置" in h and "注意" not in h:
            d = d or p
    B = "https://www.tpex.org.tw/openapi/v1"
    full = lambda p: p and (B + p if not p.startswith("/openapi") else "https://www.tpex.org.tw" + p)
    return full(d), full(w)


def main():
    now = dt.datetime.now(TPE); T = now.date(); at = now.strftime("%Y-%m-%d %H:%M"); hol = holidays()
    old = jload(OUT, {}); log = {k: {**x, "n": clean(x["n"])} for k, x in jload(LOG, {}).items()}; src = {}; P, W = [], []
    osrc = old.get("src") or {}
    td, tw = tpex_paths()

    def note(k, url, rows, n):
        src[k] = {"ok": n is not None, "at": at if n is not None else (osrc.get(k) or {}).get("at", ""), "n": n if n is not None else (osrc.get(k) or {}).get("n", 0),
                  "f": list(rows[0])[:14] if rows else (osrc.get(k) or {}).get("f", []), "url": url}
        print(f"[{len(src)}/4] {k}：" + (f"股票 {n} 筆" if n is not None else "沒抓到，沿用上次的清單"), flush=True)

    for mk, url, fmt, back in (("上市", "https://www.twse.com.tw/rwd/zh/announcement/punish", "%Y%m%d", "https://openapi.twse.com.tw/v1/announcement/punish"),
                               ("上櫃", "https://www.tpex.org.tw/www/zh-tw/bulletin/disposal", "%Y/%m/%d", td)):
        rows, use = [], url                      # 這個市場還沒有紀錄時，從新制第一天補起
        S = list(spans(T - dt.timedelta(10) if any(x["m"] == mk for x in log.values()) else NEW, T + dt.timedelta(20)))
        for i, (a, b) in enumerate(S, 1):
            r = table(get(url, {"startDate": a.strftime(fmt), "endDate": b.strftime(fmt), "response": "json"}))
            print(f"   {mk}處置 {i}/{len(S)}（{i*100//len(S)}%）{a}～{b}：{'失敗' if r is None else str(len(r)) + ' 筆（含權證）'}", flush=True)
            if r is None:
                rows = None; break
            rows += r; time.sleep(3)
        L = punish(rows, mk, hol) if rows is not None else None
        if L is None and back:                   # 網站那份失敗，改用開放資料（只有目前的，沒有歷史）
            rows, use = table(get(back)), back
            L = punish(rows, mk, hol) if rows is not None else None
        note(mk + "處置", use, rows, None if L is None else len({(x["c"], x["s"]) for x in L}))
        P += L if L is not None else [x for x in old.get("p", []) if x["m"] == mk]
    for mk, url in (("上市", "https://openapi.twse.com.tw/v1/announcement/notetrans"), ("上櫃", tw)):
        rows = table(get(url)) if url else None
        L = warn(rows, mk) if rows is not None else None
        note(mk + "快被處置", url or "", rows, None if L is None else len(L))
        W += L if L is not None else [x for x in old.get("w", []) if x["m"] == mk]
    if not any(v["ok"] for v in src.values()):
        print("四個來源都失敗，不動舊檔"); sys.exit(1)

    U = {}
    for x in P:                                  # 同一檔同一天開始的留最新一次（訖日可能順延）
        U[x["c"] + "-" + x["s"]] = x
    for k, x in U.items():
        log[k] = {**{a: x[a] for a in ("n", "m", "a", "s", "e", "o", "x", "r", "w")}}
    cur = {}
    for x in sorted(U.values(), key=lambda x: x["e"]):   # 還沒恢復正常的；同一檔連續處置看最後一段
        if x["o"] > T.isoformat():
            y = cur.get(x["c"]); cur[x["c"]] = {**x, "s": min(x["s"], y["s"])} if y else x
    p = sorted(cur.values(), key=lambda x: (x["o"], x["c"])); w = sorted((x for x in W if x["c"] not in cur), key=lambda x: x["c"])
    os.makedirs(f"{R}/data", exist_ok=True)
    json.dump({"at": at, "p": p, "w": w, "src": src}, open(f"{R}/{OUT}", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(f"{R}/{LOG}", "w", encoding="utf-8") as f:
        f.write("{\n" + ",\n".join(json.dumps(k) + ":" + json.dumps(log[k], ensure_ascii=False, separators=(",", ":")) for k in sorted(log, key=lambda k: (log[k]["s"], k))) + "\n}\n")
    print(f"\n處置中 {len(p)} 檔：" + "、".join(f"{x['n']}（{x['o'][5:].replace('-','/')} 恢復）" for x in p))
    print(f"快被處置 {len(w)} 檔：" + "、".join(x["n"] for x in w)); print(f"歷次紀錄共 {len(log)} 筆")
    for k, v in src.items():
        if not v["ok"]:
            print(f"::warning::{k} 沒抓到")


if __name__ == "__main__":
    main()
