#!/usr/bin/env python3
"""大盤融資與融資維持率（上市）：每天抓證交所融資融券餘額，估算維持率，輸出 margin-data.js 給 margin.html。

  data/margin-history.json = {"YYYY-MM-DD": {"loan": 融資金額餘額(仟元), "bal": 融資餘額(張), "mv": 擔保品市值(元), "cov": 有收盤價的融資餘額占比(%) }}
  第一次執行（天數太少）會往回補約 BACKFILL 個交易日，之後每天只補缺的幾天。

估算方式（不是官方數字）
  融資維持率 ≈ Σ（每檔融資餘額股數 × 當日收盤價） ÷ 融資金額餘額
  融資金額餘額＝證交所「信用交易統計」的「融資金額(仟元)今日餘額」；每檔融資餘額＝「融資融券彙總」各檔今日餘額。
  收盤價取 data/prices.json（只有 4 位數代號，5 位數 ETF 沒有收盤價，會算進 cov 的缺口）。

櫃買（上櫃）同樣算法，資料來自櫃買中心 margin_bal_result；存在 hist[日期]["o"]，網頁欄位 ol／omv／orr。
資料來源：證交所 融資融券餘額 MI_MARGN  https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN
欄位名稱官方偶爾會改，所以用欄位名稱找，找不到會把實際欄位印出來（腳本失敗不影響其他更新）。
本機測試：MARGIN_TWSE_FILE 指到 json、MARGIN_DATE 指定日期，就不連網。
"""
import signal, json, os, re, sys, time, datetime as dt
import requests

HIST = os.environ.get("MARGIN_HIST", "data/margin-history.json")
PRICES = os.environ.get("PRICES_FILE", "data/prices.json")
INDEX = os.environ.get("INDEX_FILE", "revenue-index.js")
OUT = os.environ.get("MARGIN_OUT", "margin-data.js")
KEEP = int(os.environ.get("MARGIN_KEEP", "800"))
TARGET = int(os.environ.get("MARGIN_TARGET", "810"))      # 往回看幾個平日（約 3 年）
CHUNK = int(os.environ.get("MARGIN_CHUNK", "200"))        # 每次最多處理幾天，歷史分幾次補齊
SLEEP = float(os.environ.get("MARGIN_SLEEP", "1.5"))
HDR = {"User-Agent": "Mozilla/5.0"}


def rget(url, params=None, **_ignored):
    """requests.get 加上重試：逾時（連線 15 秒、讀取 45 秒）、5xx 錯誤會重試 3 次，避免卡住或被對方暫時性錯誤（如 525）打斷。"""
    last = None
    for i in range(3):
        try:
            r = requests.get(url, params=params, timeout=(15, 45), headers=HDR)
            if r.status_code >= 500:
                raise requests.HTTPError(f"{r.status_code} Server Error")
            return r
        except Exception as e:
            last = e
            time.sleep(2 * (i + 1))
    raise last


def num(s):
    try:
        return float(str(s).replace(",", "").strip())
    except ValueError:
        return None


def jsvar(path):
    t = open(path, encoding="utf-8").read()
    return json.loads(t[t.index("{"):t.rindex("}") + 1])


def clean(s):
    return str(s).replace(" ", "").replace("　", "").replace("\n", "")


def pairs_of(j):
    """把各種版面的 json 整理成 [(fields, data)]"""
    out = []
    for t in j.get("tables") or []:
        if t.get("fields") and t.get("data"):
            out.append((t["fields"], t["data"]))
    for fk, dk in (("fields", "data"), ("creditFields", "creditList")):
        if j.get(fk) and j.get(dk):
            out.append((j[fk], j[dk]))
    return out


def twse_day(d):
    """d: date → {"loan": 仟元, "bal": {代號: 融資今日餘額(張)}}；休市或尚未公布回傳 {}"""
    p = os.environ.get("MARGIN_TWSE_FILE")
    if p:
        j = json.load(open(p, encoding="utf-8"))
    else:
        r = rget("https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN",
                         params=dict(date=d.strftime("%Y%m%d"), selectType="ALL", response="json"), timeout=60, headers=HDR)
        r.raise_for_status()
        j = r.json()
    if j.get("stat") not in (None, "OK"):
        return {}
    bal = {}
    seen = []
    for fields, data in pairs_of(j):
        f = [clean(x) for x in fields]
        seen.append(fields)
        if f[0] == "項目":
            ti = next((i for i, x in enumerate(f) if "今日餘額" in x), None)
            for row in data:
                if "融資金額" in clean(row[0]) and ti is not None:
                    loan = num(row[ti])
        elif f[0] in ("代號", "股票代號"):
            ti = next((i for i, x in enumerate(f) if x == "今日餘額"), None)
            if ti is None or sum(1 for x in f if x == "今日餘額") < 2:
                sys.exit(f"[錯誤] 融資融券彙總找不到融資／融券各自的「今日餘額」欄位；實際欄位：{fields}")
            for row in data:
                c = str(row[0]).strip()
                v = num(row[ti])               # 第一個「今日餘額」＝融資（單位：交易單位＝張）
                if c and v is not None:
                    bal[c] = v
    if not bal and loan is None:
        return {}
    if loan is None or not bal:
        sys.exit(f"[錯誤] 融資資料不完整（融資金額={loan}，檔數={len(bal)}）；實際欄位：{seen}")
    return {"loan": loan, "bal": bal}


def tpex_day(d):
    """櫃買（上櫃）：→ {"loan": 融資金額(仟元), "bal": {代號: 融資今日餘額(張)}}；沒資料回傳 {}。
    ※ 櫃買的回傳格式我在開發時連不上驗證，這裡盡量用欄位名稱找；找不到會印出實際內容，不會中斷其他更新。"""
    p = os.environ.get("MARGIN_TPEX_FILE")
    if p:
        j = json.load(open(p, encoding="utf-8"))
    else:
        roc = f"{d.year - 1911}/{d.month:02d}/{d.day:02d}"
        r = rget("https://www.tpex.org.tw/web/stock/margin_trading/margin_balance/margin_bal_result.php",
                         params=dict(l="zh-tw", o="json", d=roc), timeout=60, headers=HDR)
        r.raise_for_status()
        j = r.json()
    tabs = []
    loan = None
    for t in j.get("tables") or []:
        tabs.append((t.get("fields") or [], t.get("data") or t.get("aaData") or []))
        # 整體融資金額放在 summary：['', '融資金(仟元)', 前日餘額, 資買, 資賣, 現償, 今日餘額, ...]，欄位順序跟 fields 一致
        f0 = [clean(x) for x in (t.get("fields") or [])]
        ti0 = f0.index("資餘額") if "資餘額" in f0 else 6
        for row in t.get("summary") or []:
            if len(row) > 1 and "融資金" in clean(row[1]):
                v = num(row[ti0]) if ti0 < len(row) else None
                if v:
                    loan = v
    if j.get("aaData"):
        tabs.append((j.get("fields") or [], j["aaData"]))
    bal = {}
    for fields, data in tabs:
        f = [clean(x) for x in fields]
        for row in data:
            if not row:
                continue
            c0 = clean(row[0])
            if "融資金額" in c0:                      # 信用交易統計：融資金額(仟元)
                ti = next((i for i in range(len(f) - 1, -1, -1) if "餘額" in f[i]), None)
                v = num(row[ti]) if ti is not None and ti < len(row) else next((num(x) for x in reversed(row[1:]) if num(x) is not None), None)
                if v is not None:
                    loan = v
            elif re.fullmatch(r"\d{4}", c0) and len(row) > 6:      # 各檔明細：4 位數代號
                ti = next((i for i, x in enumerate(f) if x == "資餘額"), None)
                if ti is None:
                    ti = next((i for i, x in enumerate(f) if "資餘額" in x and "券" not in x and not x.startswith("前")), 6)   # 沒欄位名稱時假設第 7 欄＝資餘額
                v = num(row[ti])
                if v is not None:
                    bal[c0] = v
    if not bal and loan is None:
        return {}
    if loan is None or not bal:
        print(f"[提醒] 櫃買融資資料不完整（融資金額={loan}，檔數={len(bal)}），略過櫃買；回傳頂層欄位：{list(j.keys())}；表格欄位：{[t[0] for t in tabs][:3]}")
        return {}
    return {"loan": loan, "bal": bal}


def weekdays_back(end, n):
    d, out = end, []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= dt.timedelta(days=1)
    return sorted(out)


def calc(day, closes):
    """day: twse_day 結果；closes: {代號: 收盤價} → 彙總"""
    tot = sum(day["bal"].values())
    mv = cov = 0.0
    for c, b in day["bal"].items():
        px = closes.get(c)
        if px:
            mv += b * 1000 * px
            cov += b
    return {"loan": day["loan"], "bal": round(tot), "mv": round(mv), "cov": round(cov / tot * 100, 1) if tot else 0}


def twse_closes(d):
    """證交所當日全部收盤價 {代號: 價}（只在 prices.json 沒有那天時才用，補舊資料）"""
    r = rget("https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX",
                     params=dict(date=d.strftime("%Y%m%d"), type="ALLBUT0999", response="json"), timeout=60, headers=HDR)
    r.raise_for_status()
    j = r.json()
    out = {}
    for fields, data in pairs_of(j):
        f = [clean(x) for x in fields]
        ci = next((i for i, x in enumerate(f) if "證券代號" in x), None)
        pi = next((i for i, x in enumerate(f) if x == "收盤價"), None)
        if ci is None or pi is None:
            continue
        for row in data:
            v = num(row[pi])
            if v:
                out[str(row[ci]).strip()] = v
    return out


def tpex_closes(d):
    """櫃買當日全部收盤價 {代號: 價}。先用新站（tables 格式），不行再用舊網址。"""
    out = {}
    r = rget("https://www.tpex.org.tw/www/zh-tw/afterTrading/otc",
                     params=dict(date=d.strftime("%Y/%m/%d"), type="EW", response="json"), timeout=60, headers=HDR)
    r.raise_for_status()
    j = r.json()
    for t in j.get("tables") or []:
        f = [clean(x) for x in (t.get("fields") or [])]
        ci = next((i for i, x in enumerate(f) if x in ("代號", "股票代號")), None)
        pi = next((i for i, x in enumerate(f) if x in ("收盤", "收盤價")), None)
        if ci is None or pi is None:
            continue
        for row in t.get("data") or []:
            v = num(row[pi])
            if v:
                out[str(row[ci]).strip()] = v
    if out:
        return out
    roc = f"{d.year - 1911}/{d.month:02d}/{d.day:02d}"
    r = rget("https://www.tpex.org.tw/web/stock/aftertrading/daily_close_quotes/stk_quote_result.php",
                     params=dict(l="zh-tw", o="json", d=roc), timeout=60, headers=HDR)
    r.raise_for_status()
    for row in r.json().get("aaData") or []:
        v = num(row[2]) if len(row) > 2 else None
        if v:
            out[str(row[0]).strip()] = v
    return out


def main():
    hist = json.load(open(HIST, encoding="utf-8")) if os.path.exists(HIST) else {}
    P = json.load(open(PRICES, encoding="utf-8"))
    idx = {d: i for i, d in enumerate(P["dates"])}
    off = set(P.get("off", []))
    today = dt.date.fromisoformat(os.environ["MARGIN_DATE"]) if os.environ.get("MARGIN_DATE") else dt.date.today()
    want = weekdays_back(today, TARGET)
    offline = bool(os.environ.get("MARGIN_TWSE_FILE"))
    added = done = otc_fail = 0
    t0 = time.time()
    def _alarm(sig, frm):
        raise TimeoutError('單日處理超過 5 分鐘，放棄這一天')
    if hasattr(signal, 'SIGALRM'):
        signal.signal(signal.SIGALRM, _alarm)
    BUDGET = float(os.environ.get("MARGIN_BUDGET_MIN", "90")) * 60      # 超過這個分鐘數就先存檔收工，避免被 Actions 強制中斷而什麼都沒存
    for k, h in list(hist.items()):                       # 之前價格不齊（涵蓋率太低）的日子，這次重算
        if h.get("x"):
            continue
        if h.get("cov", 100) < 90:
            del hist[k]
            print(f"{k} 上市價格涵蓋率只有 {h.get('cov')}%，重抓")
        elif "o" in h and h["o"].get("cov", 0) < 90:
            del h["o"]
            print(f"{k} 櫃買價格涵蓋率只有 {h['o'].get('cov')}%，重算")
    for k in filter(None, (x.strip() for x in os.environ.get("MARGIN_REDO", "").split(","))):
        if k in hist and "o" in hist[k]:                  # 指定要重算櫃買的日子（價格修復之後用）
            del hist[k]["o"]
            print(f"{k} 櫃買資料清掉，這次重算")
    # 由新到舊處理；每次最多處理 CHUNK 天（歷史會一批批補齊，補完之後每天只處理新的）
    for d in reversed(want):
        if time.time() - t0 > BUDGET:
            print(f"已執行超過 {BUDGET / 60:.0f} 分鐘，先存檔；剩下的下次再補")
            break
        if hasattr(signal, 'SIGALRM'):
            signal.alarm(300)                            # 單日最多 5 分鐘，卡住就放棄這一天
        key = d.isoformat()
        h = hist.get(key)
        if key in off or (h and h.get("x")):
            continue
        if h and "o" in h:
            continue
        if h is None:                                     # 只有「新抓上市資料的天數」才算進每次的上限
            if done >= CHUNK:
                if otc_fail >= 3:
                    break
                continue                                  # 上限到了：新日期不再抓，但還是處理已有上市資料、缺櫃買的天數
            done += 1
        elif otc_fail >= 3:
            continue                                      # 櫃買連續失敗：這次跑不再重試
        fetched = []
        def fetch_closes():
            if not fetched:
                c = twse_closes(d)
                if not offline:
                    time.sleep(SLEEP)
                c.update(tpex_closes(d))
                if not offline:
                    time.sleep(SLEEP)
                fetched.append(c)
            return fetched[0]
        def calc_good(day):
            """先用 prices.json 的收盤價；涵蓋率不到 90% 就改用當天重新抓的全市場收盤價，取涵蓋率較高的"""
            best = None
            if key in idx:
                best = calc(day, {c: v[idx[key]] for c, v in P["c"].items() if idx[key] < len(v)})
            if best is None or best["cov"] < 90:
                r2 = calc(day, fetch_closes())
                if best is None or r2["cov"] > best["cov"]:
                    best = r2
            return best
        try:
            if h is None:
                day = twse_day(d)
                if not offline:
                    time.sleep(SLEEP)
                if not day:
                    if (today - d).days >= 4:                 # 太舊還沒資料＝休市日，記起來不再查
                        hist[key] = {"x": 1}
                    print(f"{key} 沒有融資資料（休市或尚未公布）")
                    continue
                h = hist[key] = calc_good(day)
                added += 1
                print(f"{key} 上市 融資金額 {h['loan'] / 1e5:.0f} 億、維持率約 {h['mv'] / (h['loan'] * 1000) * 100:.1f}%、價格涵蓋 {h['cov']}%")
        except SystemExit:
            raise
        except Exception as e:
            print(f"[提醒] {key} 上市抓取失敗：{e}")
            continue
        try:                                                   # 櫃買：缺的才補，失敗不影響上市
            od = tpex_day(d)
            if not offline:
                time.sleep(SLEEP)
            if od:
                h["o"] = calc_good(od)
                o = h["o"]
                print(f"{key} 櫃買 融資金額 {o['loan'] / 1e5:.0f} 億、維持率約 {o['mv'] / (o['loan'] * 1000) * 100:.1f}%、價格涵蓋 {o['cov']}%")
                otc_fail = 0
            else:
                otc_fail += 1
                print(f"{key} 櫃買沒有融資資料" + ("（連續失敗 3 次，這次不再重試櫃買）" if otc_fail >= 3 else ""))
        except Exception as e:
            otc_fail += 1
            print(f"[提醒] {key} 櫃買抓取失敗：{e}")
        if (done + len(hist)) % 40 == 0:
            save(hist, 0)
    if hasattr(signal, 'SIGALRM'):
        signal.alarm(0)
    save(hist, added)


def save(hist, added):
    if not any("loan" in h for h in hist.values() if isinstance(h, dict)) and os.path.exists(HIST):
        try:
            old = json.load(open(HIST, encoding="utf-8"))
        except Exception:
            old = {}
        if any("loan" in h for h in old.values()):         # 這次一天都沒抓到，但原本有資料：不覆蓋，避免把好的歷史清空
            print("[警告] 這次沒有任何有效資料，保留原本的檔案不覆蓋")
            return
    keys = [k for k in sorted(hist) if not hist[k].get("x") and "loan" in hist[k]][-KEEP:]
    keep = set(keys) | {k for k in hist if hist[k].get("x")}
    hist2 = {k: hist[k] for k in sorted(keep) if k >= (keys[0] if keys else "")}
    os.makedirs(os.path.dirname(HIST) or ".", exist_ok=True)
    json.dump(hist2, open(HIST, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    ix = {}
    if os.path.exists(INDEX):
        try:
            I = jsvar(INDEX)
            ix = dict(zip(I["d"], I["t"]))
        except Exception as e:
            print("[提醒] 讀不到加權指數，略過：", e)
    days = []
    for k in keys:
        h = hist2[k]
        days.append(dict(d=k, loan=round(h["loan"] / 1e5, 1), mv=round(h["mv"] / 1e8, 1), r=round(h["mv"] / (h["loan"] * 1000) * 100, 2),
                         bal=h["bal"], cov=h["cov"], ix=ix.get(k)))
        o = h.get("o")
        if o and o.get("loan"):
            days[-1].update(ol=round(o["loan"] / 1e5, 1), omv=round(o["mv"] / 1e8, 1), orr=round(o["mv"] / (o["loan"] * 1000) * 100, 2), ocov=o["cov"])
    obj = dict(d=keys[-1] if keys else None, days=days)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("var MG=" + json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + ";")
    print(f"存檔：新增 {added} 天，目前共 {len(keys)} 天（{keys[0] if keys else '-'} ～ {keys[-1] if keys else '-'}）")


if __name__ == "__main__":
    main()
