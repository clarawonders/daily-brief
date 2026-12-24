#!/usr/bin/env python3
"""籌資風險標籤：替型態篩選頁的股票標上「可能辦現增／發可轉債」的疑慮。

六項檢查（中幾項就算幾分）：
  1 營業現金流為負        今年累計營業活動淨現金流 < 0
  2 自由現金流為負        今年累計（營業 + 投資活動）淨現金流 < 0
  3 負債比高              負債總計 ÷ 資產總計 > 55%
  4 短期償債吃緊          流動資產 ÷ 流動負債 < 1.2（代替「現金 vs 一年內借款」，開放資料沒有現金明細）
  5 擴產支出大            投資活動淨流出換算全年 ≥ 總資產的 10%
  6 近三年有籌資          近三年重大訊息有現增／可轉債／私募／海外存託憑證，或股本比一年前多 5% 以上
標籤：5 項以上＝高（🔴）、3～4 項＝留意（🟡）、近 180 天有籌資公告＝進行中（🔵）、資產負債表查不到＝資料不足（⚪）。
門檻是整理者設的經驗值，沒有經過回測；金融業不適用（資料來源本來就不含金融業）。

資料來源（都是官方公開資料，GitHub Actions 上抓得到）：
  證交所／櫃買中心開放資料：資產負債表（一般業）、每日重大訊息
  公開資訊觀測站：現金流量表彙總（抓不到時，1、2、5 項略過，其餘照算）
輸出：
  funding-data.js            var FUND={...}（pattern.html 讀這個；只有財報指標，不含個人篩選名單）
  data/funding-events.json   每天重大訊息中的籌資公告（持續累積，保留 3 年）
  data/funding-bs.json       每季資產負債摘要（持續累積，用來看股本與負債比變化）
本機測試：BS_TWSE_FILE / BS_TPEX_FILE / NEWS_TWSE_FILE / NEWS_TPEX_FILE / CF_FILE 指到檔案就不連網。
"""
import datetime as dt
import html as _h
import json
import os
import re

import requests

HDR = {"User-Agent": "Mozilla/5.0"}
SRC = {
    "bs_twse": ("BS_TWSE_FILE", "https://openapi.twse.com.tw/v1/opendata/t187ap07_L_ci"),
    "bs_tpex": ("BS_TPEX_FILE", "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap07_O_ci"),
    "news_twse": ("NEWS_TWSE_FILE", "https://openapi.twse.com.tw/v1/opendata/t187ap04_L"),
    "news_tpex": ("NEWS_TPEX_FILE", "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap04_O"),
}
MOPS_HOSTS = ("https://mopsov.twse.com.tw", "https://mops.twse.com.tw")
OUT = os.environ.get("FUND_OUT", "funding-data.js")
EVENTS = os.environ.get("FUND_EVENTS", "data/funding-events.json")
BSHIST = os.environ.get("FUND_BS", "data/funding-bs.json")
TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()

TH = dict(debt=55.0, cur=1.2, capex=10.0, cap_up=5.0, pending_days=180, years=3)
KW = (("現金增資", "現增"), ("轉換公司債", "可轉債"), ("私募", "私募"), ("存託憑證", "海外存託憑證"))
SKIP = ("子公司", "取得", "處分", "認購", "參與", "減資")   # 子公司增資、買別人的私募等，不是本公司向股東籌資


def get_json(key):
    env, url = SRC[key]
    if os.environ.get(env):
        return json.load(open(os.environ[env], encoding="utf-8"))
    try:
        r = requests.get(url, headers=HDR, timeout=(15, 90))
        r.raise_for_status()
        d = r.json()
        print(f"[{key}] {len(d)} 筆")
        return d
    except Exception as e:
        print(f"[提醒] {key} 抓取失敗：{type(e).__name__}: {str(e)[:120]}")
        return []


def pick(row, *names):
    for k, v in row.items():
        kk = k.strip()
        if any(kk == n for n in names):
            return v
    return None


def num(x):
    if x is None:
        return None
    s = str(x).replace(",", "").strip()
    if s in ("", "-", "--", "N/A"):
        return None
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    try:
        v = float(s)
        return -v if neg else v
    except ValueError:
        return None


# ---------- 資產負債表 ----------
def load_bs():
    """回傳 (年度, 季別, {代號: dict})；兩個市場合併，取資料裡最新的年季。"""
    out, yq = {}, None
    for key in ("bs_twse", "bs_tpex"):
        raw = get_json(key)
        before = len(out)
        if raw and isinstance(raw[0], dict):
            print(f"[{key}] 欄位：", "、".join(k.strip() for k in list(raw[0])[:12]))
        for r in raw:
            c = str(pick(r, "公司代號", "SecuritiesCompanyCode") or "").strip()
            if not re.fullmatch(r"\d{4}", c):
                continue
            y, q = num(pick(r, "年度", "Year")), num(pick(r, "季別", "Season"))
            if y is None or q is None:
                continue
            d = dict(n=str(pick(r, "公司名稱", "CompanyName") or "").strip(), y=int(y), q=int(q),
                     ta=num(pick(r, "資產總計", "資產總額")), tl=num(pick(r, "負債總計", "負債總額")),
                     ca=num(pick(r, "流動資產")), cl=num(pick(r, "流動負債")), cap=num(pick(r, "股本")))
            if d["ta"] is None or d["tl"] is None:
                continue
            out[c] = d
            if yq is None or (d["y"], d["q"]) > yq:
                yq = (d["y"], d["q"])
        print(f"[{key}] 解析 {len(out) - before} 家")
    return yq, out


# ---------- 現金流量表彙總（公開資訊觀測站） ----------
def _cells(tr):
    return [re.sub(r"\s+", "", _h.unescape(re.sub(r"<[^>]+>", "", c)))
            for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, flags=re.S | re.I)]


def parse_cf(text):
    """解析彙總表：每個產業一張表，表頭找「營業活動」「投資活動」欄位。回傳 {代號: (營業, 投資)}，單位千元。"""
    out = {}
    for tb in re.findall(r"<table[^>]*>.*?</table>", text, flags=re.S | re.I):
        trs = re.findall(r"<tr[^>]*>.*?</tr>", tb, flags=re.S | re.I)
        io = ii = None
        for tr in trs:
            cs = _cells(tr)
            if io is None:
                for j, c in enumerate(cs):
                    if "營業活動" in c and io is None:
                        io = j
                    if "投資活動" in c and ii is None:
                        ii = j
                continue
            if cs and re.fullmatch(r"\d{4}", cs[0]) and len(cs) > max(io, ii or 0):
                op = num(cs[io])
                inv = num(cs[ii]) if ii is not None else None
                if op is not None:
                    out[cs[0]] = (op, inv)
    return out


def load_cf(y, q):
    if os.environ.get("CF_FILE"):
        raw = open(os.environ["CF_FILE"], "rb").read()
        return parse_cf(raw.decode("utf-8", errors="replace"))
    out = {}
    for typek, label in (("sii", "上市"), ("otc", "上櫃")):
        got = False
        for host in MOPS_HOSTS:
            url = f"{host}/mops/web/ajax_t163sb20"
            data = dict(encodeURIComponent=1, step=1, firstin=1, off=1, isQuery="Y", TYPEK=typek, year=y, season=f"{q:02d}")
            try:
                r = requests.post(url, data=data, headers={**HDR, "Referer": f"{host}/mops/web/t163sb20"}, timeout=(15, 90))
                t = r.content.decode("utf-8", errors="replace")
                if "營業活動" not in t:
                    t = r.content.decode("big5hkscs", errors="replace")
                part = parse_cf(t)
                print(f"[現金流] {label} {y}Q{q} {url} -> HTTP {r.status_code}，解析 {len(part)} 家")
                if part:
                    out.update(part)
                    got = True
                    break
                print("[現金流] 開頭內容：", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))[:150])
            except Exception as e:
                print(f"[現金流] {label} {url} 失敗：{type(e).__name__}: {str(e)[:100]}")
        if not got:
            print(f"[提醒] {label} 現金流量表沒抓到，這個市場的第 1、2、5 項略過")
    return out


# ---------- 綜合損益表彙總：最近一季有沒有虧損 ----------
def parse_is(text):
    """每個產業一張表，表頭找「歸屬於母公司業主」的淨利（找不到才用本期淨利）。回傳 {代號: 今年累計淨利（千元）}"""
    out = {}
    for tb in re.findall(r"<table[^>]*>.*?</table>", text, flags=re.S | re.I):
        ix = None
        for tr in re.findall(r"<tr[^>]*>.*?</tr>", tb, flags=re.S | re.I):
            cs = _cells(tr)
            if ix is None:
                own = [j for j, c in enumerate(cs) if "母公司業主" in c and "綜合損益" not in c and "淨利" in c]
                net = [j for j, c in enumerate(cs) if c.startswith("本期") and "淨利" in c]
                if own or net:
                    ix = (own or net)[0]
                continue
            if cs and re.fullmatch(r"\d{4}", cs[0]) and len(cs) > ix:
                v = num(cs[ix])
                if v is not None:
                    out[cs[0]] = v
    return out


def load_is(y, q):
    """某一季的今年累計淨利，上市＋上櫃"""
    if os.environ.get("IS_FILE"):
        return parse_is(open(os.environ["IS_FILE"].format(y=y, q=q), encoding="utf-8").read())
    out = {}
    for typek, label in (("sii", "上市"), ("otc", "上櫃")):
        for host in MOPS_HOSTS:
            data = dict(encodeURIComponent=1, step=1, firstin=1, off=1, isQuery="Y", TYPEK=typek, year=y, season=f"{q:02d}")
            try:
                r = requests.post(f"{host}/mops/web/ajax_t163sb04", data=data, headers={**HDR, "Referer": f"{host}/mops/web/t163sb04"}, timeout=(15, 90))
                t = r.content.decode("utf-8", errors="replace")
                if "營業毛利" not in t:         # 網頁上「公司代號」中間有換行，找它會誤判成 Big5
                    t = r.content.decode("big5hkscs", errors="replace")
                part = parse_is(t)
                print(f"[損益表] {label} {y}Q{q} -> HTTP {r.status_code}，解析 {len(part)} 家", flush=True)
                if part:
                    out.update(part)
                    break
                print("[損益表] 開頭內容：", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))[:150])
            except Exception as e:
                print(f"[損益表] {label} 失敗：{type(e).__name__}: {str(e)[:100]}")
    return out


def quarter_loss(y, q):
    """最近一季單季虧損的公司 {代號: 單季淨損（億元）}；抓不到回傳 None。單季＝今年累計減掉前一季的累計"""
    now = load_is(y, q)
    before = load_is(y, q - 1) if q > 1 and now else {}
    if not now or (q > 1 and not before):
        print("[提醒] 損益表沒抓齊，這次不更新「最近一季虧損」標籤")
        return None
    one = {c: v - before[c] if q > 1 else v for c, v in now.items() if q == 1 or c in before}
    loss = {c: round(v / 1e5, 2) for c, v in one.items() if v < 0}
    print(f"[損益表] {y}Q{q} 單季：{len(one)} 家，虧損 {len(loss)} 家")
    return loss


# ---------- 籌資公告紀錄 ----------
def roc_date(s):
    s = re.sub(r"\D", "", str(s or ""))
    if len(s) == 7:
        return dt.date(int(s[:3]) + 1911, int(s[3:5]), int(s[5:7]))
    if len(s) == 8:
        return dt.date(int(s[:4]), int(s[4:6]), int(s[6:8]))
    return None


def update_events():
    E = json.load(open(EVENTS, encoding="utf-8")) if os.path.exists(EVENTS) else {"events": []}
    have = {(e["c"], e["d"], e["t"]) for e in E["events"]}
    add = 0
    for key in ("news_twse", "news_tpex"):
        for r in get_json(key):
            c = str(pick(r, "公司代號", "SecuritiesCompanyCode") or "").strip()
            t = str(pick(r, "主旨", "Subject") or "").strip()
            if not re.fullmatch(r"\d{4}", c) or not t or any(s in t for s in SKIP):
                continue
            kind = next((k for w, k in KW if w in t), None)
            if not kind:
                continue
            d = roc_date(pick(r, "發言日期", "Date")) or TODAY
            rec = dict(c=c, n=str(pick(r, "公司名稱", "CompanyName") or "").strip(), d=d.isoformat(), k=kind, t=t[:80])
            if (rec["c"], rec["d"], rec["t"]) not in have:
                E["events"].append(rec)
                have.add((rec["c"], rec["d"], rec["t"]))
                add += 1
    cut = (TODAY - dt.timedelta(days=365 * TH["years"] + 5)).isoformat()
    E["events"] = sorted((e for e in E["events"] if e["d"] >= cut), key=lambda e: (e["d"], e["c"]))
    E["updated"] = TODAY.isoformat()
    os.makedirs(os.path.dirname(EVENTS) or ".", exist_ok=True)
    json.dump(E, open(EVENTS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"籌資公告：新增 {add} 筆，共 {len(E['events'])} 筆")
    return E["events"]


def update_bs_hist(yq, bs):
    H = json.load(open(BSHIST, encoding="utf-8")) if os.path.exists(BSHIST) else {"q": {}}
    if yq:
        H["q"][f"{yq[0]}Q{yq[1]}"] = {c: [round(d["tl"] / d["ta"] * 100, 1) if d["ta"] else None, d["cap"]]
                                      for c, d in bs.items() if (d["y"], d["q"]) == yq}
        keys = sorted(H["q"], key=lambda k: tuple(map(int, k.split("Q"))))[-12:]
        H["q"] = {k: H["q"][k] for k in keys}
        json.dump(H, open(BSHIST, "w", encoding="utf-8"), separators=(",", ":"))
    return H


def prev_q(key, back):
    y, q = map(int, key.split("Q"))
    for _ in range(back):
        y, q = (y, q - 1) if q > 1 else (y - 1, 4)
    return f"{y}Q{q}"


# ---------- 評分 ----------
def yi(v):
    """千元 → 億元字串"""
    return f"{v / 1e5:+.1f} 億".replace("+", "")


def run():
    yq, bs = load_bs()
    if not bs:
        print("[提醒] 資產負債表沒抓到，這次不更新標籤")
        return
    y, q = yq
    cf = load_cf(y, q)
    events = update_events()
    H = update_bs_hist(yq, bs)
    key = f"{y}Q{q}"
    old = H["q"].get(prev_q(key, 4), {})
    last = H["q"].get(prev_q(key, 1), {})
    pend_cut = (TODAY - dt.timedelta(days=TH["pending_days"])).isoformat()
    ev_by = {}
    for e in events:
        ev_by.setdefault(e["c"], []).append(e)

    F = {}
    for c, d in bs.items():
        hits, info = [], []
        stale = (d["y"], d["q"]) != yq
        dr = d["tl"] / d["ta"] * 100 if d["ta"] else None
        if dr is not None:
            up = last.get(c, [None])[0]
            trend = "" if up is None else ("↑" if dr > up + 0.5 else ("↓" if dr < up - 0.5 else ""))
            if dr > TH["debt"]:
                hits.append(f"負債比 {dr:.0f}%{trend}")
            else:
                info.append(f"負債比 {dr:.0f}%{trend}")
        cr = d["ca"] / d["cl"] if d["ca"] is not None and d["cl"] else None
        if cr is not None:
            (hits if cr < TH["cur"] else info).append(f"流動比 {cr:.2f}")
        if c in cf and not stale:
            op, inv = cf[c]
            if op < 0:
                hits.append(f"營業現金流 {yi(op)}")
            else:
                info.append(f"營業現金流 {yi(op)}")
            if inv is not None:
                fcf = op + inv
                if fcf < 0:
                    hits.append(f"自由現金流 {yi(fcf)}")
                if inv < 0 and d["ta"] and -inv * 4 / q / d["ta"] * 100 >= TH["capex"]:
                    hits.append(f"投資支出大（年化占資產 {-inv * 4 / q / d['ta'] * 100:.0f}%）")
        mine = ev_by.get(c, [])
        cap0 = old.get(c, [None, None])[1]
        capup = (d["cap"] / cap0 - 1) * 100 if d["cap"] and cap0 else None
        if mine:
            last_e = mine[-1]
            hits.append(f"近三年籌資 {len(mine)} 次（最近 {last_e['d']} {last_e['k']}）")
        elif capup is not None and capup >= TH["cap_up"]:
            hits.append(f"股本一年增 {capup:.0f}%")
        n = len(hits)
        lv = "r" if n >= 5 else ("y" if n >= 3 else "")
        pend = [e for e in mine if e["d"] >= pend_cut]
        rec = {"l": lv, "h": hits}
        if pend:
            rec["p"] = f"{pend[-1]['d']} {pend[-1]['k']}：{pend[-1]['t']}"
        if c not in cf or stale:
            rec["x"] = 1     # 現金流沒有資料（第 1、2、5 項沒算）
        if lv or pend:
            F[c] = rec
    obj = dict(d=TODAY.isoformat(), q=key, cf=bool(cf), n=len(bs), f=F, th=TH, a=",".join(sorted(bs)))
    try:
        loss = quarter_loss(y, q)
    except Exception as e:
        loss = None
        print(f"[提醒] 損益表處理失敗：{type(e).__name__}: {str(e)[:100]}")
    if loss is None and os.path.exists(OUT):        # 這次沒抓到：同一季就沿用上次的
        try:
            s = open(OUT, encoding="utf-8").read()
            o = json.loads(s[s.index("{"):s.rindex("}") + 1])
            loss = o.get("ls") if o.get("q") == key else None
        except Exception:
            pass
    if loss is not None:
        obj["ls"] = loss
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("var FUND=" + json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + ";")
    cnt = {k: sum(1 for v in F.values() if v["l"] == k) for k in ("r", "y")}
    print(f"OK 財報 {key}，{len(bs)} 家；現金流 {len(cf)} 家；高 {cnt['r']}、留意 {cnt['y']}、進行中 {sum(1 for v in F.values() if 'p' in v)}")


if __name__ == "__main__":
    run()
