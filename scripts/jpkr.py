# 亞股盤後對照：抓日、韓、中指數、匯率與對照個股的當日漲跌，加密存成 data/jpkr.json（{"d": 日期, "jkx": 密文}，做法見 seal.py；密碼＝PAGE_PASSWORD，沒設定就不存）。
# 日韓 14:30、A 股 15:00 收盤（台北時間），放在 daily-trade.yml 的 digest.py 之前跑（16:30 時都已收）。
# 來源：Yahoo Finance chart API（和 brief_auto.py 抓美股同一個接口，不需金鑰）。
# 抓不到的個股會跳過並印出，不會讓整份失敗；某一國休市時，該國的資料會標 off（不拿舊收盤充當今天）。
import json, os, sys, time, datetime as dt
import requests

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
TPE = dt.timezone(dt.timedelta(hours=8))

# 指數：名稱、代號、市場
IDX = [("日經", "^N225", "jp"), ("KOSPI", "^KS11", "kr"), ("KOSDAQ", "^KQ11", "kr"),
       ("上證", "000001.SS", "cn"), ("深證成指", "399001.SZ", "cn"), ("科創50", "000688.SS", "cn")]
# 匯率：Yahoo 的 JPY=X、KRW=X、CNY=X 是「1 美元換多少」，數字變大＝日圓／韓元／人民幣貶值
FX = [("日圓", "JPY=X", "jp"), ("韓元", "KRW=X", "kr"), ("人民幣", "CNY=X", "cn")]
# 對照個股：名稱、代號、市場、對照的台股族群（要和 sector-index.js 的族群名稱一字不差）
# 族群也可以給 tuple＝候選名稱，會挑第一個在 sector-index.js 裡存在的；都不存在會印提醒
ST = [
    ("SK 海力士", "000660.KS", "kr", "記憶體 IC／製造"),
    ("三星電子", "005930.KS", "kr", "記憶體模組／控制"),
    ("韓美半導體", "042700.KS", "kr", "先進封裝設備"),
    ("三星電機", "009150.KS", "kr", "被動元件"),
    ("東京威力", "8035.T", "jp", "先進封裝設備"),
    ("Disco", "6146.T", "jp", "先進封裝設備"),
    ("愛德萬", "6857.T", "jp", "探針卡／測試介面"),
    ("鎧俠", "285A.T", "jp", "記憶體模組／控制"),
    ("信越化學", "4063.T", "jp", "矽晶圓"),
    ("SUMCO", "3436.T", "jp", "矽晶圓"),
    ("Ibiden", "4062.T", "jp", "ABF 載板"),
    ("太陽誘電", "6976.T", "jp", "被動元件"),
    ("村田製作所", "6981.T", "jp", "被動元件"),
    ("日東紡", "3110.T", "jp", "玻纖布／電子材料"),
    ("軟銀集團", "9984.T", "jp", "AI 伺服器代工"),
    # 中國（A 股）：和台股供應鏈連動最直接的科技股
    ("中際旭創", "300308.SZ", "cn", "光收發／光被動"),
    ("新易盛", "300502.SZ", "cn", "光收發／光被動"),
    ("天孚通信", "300394.SZ", "cn", "光收發／光被動"),
    ("工業富聯", "601138.SS", "cn", "AI 伺服器代工"),
    ("寒武紀", "688256.SS", "cn", "IC 設計：ASIC／IP"),
    ("中芯國際", "688981.SS", "cn", ("晶圓代工", "晶圓代工與先進封裝", "半導體")),
    ("北方華創", "002371.SZ", "cn", ("半導體設備", "半導體設備／廠務", "先進封裝設備")),
    ("長電科技", "600584.SS", "cn", ("封測", "先進封測", "先進封裝設備")),
    ("兆易創新", "603986.SS", "cn", "記憶體 IC／製造"),
    ("瀾起科技", "688008.SS", "cn", "記憶體模組／控制"),
    ("深南電路", "002916.SZ", "cn", "ABF 載板"),
    ("滬電股份", "002463.SZ", "cn", ("PCB 硬板", "PCB", "PCB／硬板", "伺服器 PCB", "印刷電路板")),
    ("勝宏科技", "300476.SZ", "cn", ("PCB 硬板", "PCB", "PCB／硬板", "伺服器 PCB", "印刷電路板")),
    ("生益科技", "600183.SS", "cn", ("CCL 銅箔基板", "CCL／銅箔基板", "銅箔基板", "CCL", "玻纖布／電子材料")),
]


def resolve_groups():
    """把 ST 的族群換成 sector-index.js 裡真的有的名稱；找不到就保留第一個候選並印提醒。"""
    keys = set()
    try:
        t = open(f"{R}/sector-index.js", encoding="utf-8").read()
        keys = set(json.JSONDecoder().raw_decode(t[t.index("=") + 1:].lstrip())[0]["g"])
    except Exception as e:
        print("  [提醒] 讀不到 sector-index.js，族群名稱無法檢查：", e)
    out = []
    for n, sym, mk, g in ST:
        cand = g if isinstance(g, tuple) else (g,)
        hit = next((c for c in cand if c in keys), None)
        if keys and not hit:
            print(f"  [提醒] {n} 的台股族群 {'／'.join(cand)} 都不在 sector-index.js，台股漲跌會是空的，請改成正確名稱")
        out.append((n, sym, mk, hit or cand[0]))
    return out


def chart(sym):
    """回傳 (最後一根日 K 的當地日期, 收盤, 前一根收盤)；失敗回傳 None"""
    for k in range(2):
        try:
            r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}",
                             params={"range": "10d", "interval": "1d"},
                             headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
            res = r.json()["chart"]["result"][0]
            off = res["meta"].get("gmtoffset", 0)
            ts, cl = res.get("timestamp") or [], res["indicators"]["quote"][0]["close"]
            bars = [(dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date().isoformat(), c) for t, c in zip(ts, cl) if c]
            if len(bars) >= 2:
                return bars[-1][0], bars[-1][1], bars[-2][1]
        except Exception as e:
            if k:
                print(f"  {sym} 讀取失敗：{e}", flush=True)
        time.sleep(1.5)
    return None


def main():
    today = dt.datetime.now(TPE).date().isoformat()
    out = {"d": today, "off": [], "idx": [], "fx": [], "st": [], "miss": []}
    seen = {"jp": set(), "kr": set(), "cn": set()}
    rows = []
    for n, sym, mk in IDX:
        x = chart(sym)
        if x:
            seen[mk].add(x[0])
            rows.append(("idx", n, sym, mk, x))
        time.sleep(0.4)
    # 指數最後一根不是今天＝該國今天休市（或還沒收），該國個股就不列
    live = {mk: today in s for mk, s in seen.items()}
    out["off"] = [mk for mk, ok in live.items() if not ok]
    for n, sym, mk in FX:
        x = chart(sym)
        if x:
            rows.append(("fx", n, sym, mk, x))
        time.sleep(0.4)
    for n, sym, mk, g in resolve_groups():
        if not live[mk]:
            continue
        x = chart(sym)
        if x and x[0] == today:
            rows.append(("st", n, sym, mk, x, g))
        else:
            out["miss"].append(n)
        time.sleep(0.4)
    for r in rows:
        kind, n, sym, mk, (d, c, p) = r[:5]
        pct = round((c / p - 1) * 100, 2)
        if kind == "idx" and d == today:
            out["idx"].append([n, round(c, 2), pct])
        elif kind == "fx":
            out["fx"].append([n, round(c, 2), pct])
        elif kind == "st":
            out["st"].append([n, sym, pct, r[5]])
        print(f"  {n} {sym}: {c:,.2f}（{pct:+.2f}%）{d}", flush=True)
    if out["off"]:
        print("  今天休市：", "、".join({"jp": "日本", "kr": "韓國", "cn": "中國"}[m] for m in out["off"]))
    if out["miss"]:
        print("  [提醒] 沒抓到：", "、".join(out["miss"]))
    try:                                               # 新聞和一句話總結（失敗不影響上面的對照）
        import jpkr_hot
        jpkr_hot.collect(out, live)
    except Exception as e:
        print("  [提醒] 亞股新聞失敗：", e)
    os.makedirs(f"{R}/data", exist_ok=True)
    import seal
    if not seal.pw():
        sys.exit("[錯誤] 沒有設定 PAGE_PASSWORD，亞股資料不存（不放明文）")
    json.dump({"d": today, "jkx": seal.lock(out)}, open(f"{R}/data/jpkr.json", "w", encoding="utf-8"), separators=(",", ":"))
    print(f"亞股對照：指數 {len(out['idx'])}、個股 {len(out['st'])}／{len(ST)}")


if __name__ == "__main__":
    main()
