# 日韓「最熱族群」＋成交值排行＋新聞：由 jpkr.py 呼叫，結果併進 data/jpkr.json。
# 日本：Yahoo! Japan 売買代金ランキング（前 100 名，排除 ETF）＋ 族群對照（自訂主題表，沒列到的用 JPX 33 業種）
# 韓國：Naver 金融 市值前段（KOSPI 前 200、KOSDAQ 前 100）用 現價×成交量 算成交值；主題漲幅用 Naver「테마별 시세」
# 最熱族群＝成交值加總最大的族群（錢最集中），同時給成交值加權漲跌。
# 新聞：富途新聞搜尋（同 news_collect.py），只留最近 20 小時、標題有提到該公司／市場的；有 GEMINI_API_KEY 再寫一句總結。
import json, os, re, sys, time, html, unicodedata, datetime as dt
import requests

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept-Language": "ja,ko;q=0.9,zh-TW;q=0.8"}

# ── 日本：代號 → (中文名, 族群)。常進成交值前段的大型股；其他股票用 JPX 33 業種 ──
JP = {
    "8035": ("東京威力", "半導體設備"), "6146": ("Disco", "半導體設備"), "6857": ("愛德萬", "半導體設備"),
    "6920": ("Lasertec", "半導體設備"), "6525": ("Kokusai", "半導體設備"), "7735": ("Screen", "半導體設備"),
    "6323": ("Rorze", "半導體設備"), "6315": ("TOWA", "半導體設備"), "7729": ("東京精密", "半導體設備"), "6728": ("ULVAC", "半導體設備"),
    "285A": ("鎧俠", "記憶體"), "6723": ("瑞薩", "IC／功率半導體"), "6963": ("羅姆", "IC／功率半導體"), "6526": ("Socionext", "IC／功率半導體"),
    "4063": ("信越化學", "半導體材料"), "3436": ("SUMCO", "半導體材料"), "4186": ("東京應化", "半導體材料"), "4004": ("Resonac", "半導體材料"),
    "3110": ("日東紡", "半導體材料"), "4062": ("Ibiden", "載板／電子零件"), "6976": ("太陽誘電", "載板／電子零件"), "6981": ("村田", "載板／電子零件"),
    "6762": ("TDK", "載板／電子零件"), "6971": ("京瓷", "載板／電子零件"), "6594": ("日本電產", "載板／電子零件"),
    "5803": ("藤倉", "電線／光通訊"), "5801": ("古河電工", "電線／光通訊"), "5802": ("住友電工", "電線／光通訊"),
    "7011": ("三菱重工", "國防／重工"), "7012": ("川崎重工", "國防／重工"), "7013": ("IHI", "國防／重工"),
    "9984": ("軟銀集團", "AI 投資／通訊"), "9434": ("軟銀", "AI 投資／通訊"), "9432": ("NTT", "AI 投資／通訊"), "9433": ("KDDI", "AI 投資／通訊"),
    "6701": ("NEC", "IT／電機"), "6702": ("富士通", "IT／電機"), "6501": ("日立", "IT／電機"), "6503": ("三菱電機", "IT／電機"), "6758": ("Sony", "IT／電機"),
    "6954": ("發那科", "FA／機器人"), "6273": ("SMC", "FA／機器人"), "6506": ("安川電機", "FA／機器人"), "6861": ("基恩斯", "FA／機器人"),
    "8306": ("三菱日聯", "銀行"), "8316": ("三井住友", "銀行"), "8411": ("瑞穗", "銀行"), "8308": ("理索納", "銀行"),
    "8604": ("野村", "證券／保險"), "8766": ("東京海上", "證券／保險"), "8725": ("MS&AD", "證券／保險"), "8630": ("SOMPO", "證券／保險"),
    "7203": ("豐田", "汽車"), "7267": ("本田", "汽車"), "6902": ("電裝", "汽車"), "7201": ("日產", "汽車"), "7269": ("鈴木", "汽車"),
    "7974": ("任天堂", "遊戲娛樂"), "9697": ("卡普空", "遊戲娛樂"), "9766": ("科樂美", "遊戲娛樂"), "6460": ("世嘉颯美", "遊戲娛樂"),
    "8058": ("三菱商事", "商社"), "8031": ("三井物產", "商社"), "8001": ("伊藤忠", "商社"), "8053": ("住友商事", "商社"), "8002": ("丸紅", "商社"),
    "9983": ("迅銷", "零售"), "4502": ("武田", "製藥"), "4568": ("第一三共", "製藥"), "4519": ("中外製藥", "製藥"),
    "9101": ("日本郵船", "海運"), "9104": ("商船三井", "海運"), "9107": ("川崎汽船", "海運"), "5713": ("住友金屬礦山", "非鐵金屬"),
}
S33 = {"水産・農林業": "水產農林", "鉱業": "礦業", "建設業": "營建", "食料品": "食品", "繊維製品": "紡織", "パルプ・紙": "造紙",
       "化学": "化學", "医薬品": "製藥", "石油・石炭製品": "石油煤炭", "ゴム製品": "橡膠", "ガラス・土石製品": "玻璃陶瓷", "鉄鋼": "鋼鐵",
       "非鉄金属": "非鐵金屬", "金属製品": "金屬製品", "機械": "機械", "電気機器": "電機", "輸送用機器": "汽車／運輸設備",
       "精密機器": "精密儀器", "その他製品": "其他製品", "電気・ガス業": "電力燃氣", "陸運業": "陸運", "海運業": "海運", "空運業": "空運",
       "倉庫・運輸関連業": "倉儲物流", "情報・通信業": "資訊通信", "卸売業": "商社", "小売業": "零售", "銀行業": "銀行",
       "証券、商品先物取引業": "證券／保險", "保険業": "證券／保險", "その他金融業": "其他金融", "不動産業": "不動產", "サービス業": "服務"}
JPX_XLSX = "https://www.jpx.co.jp/markets/statistics-equities/misc/tvdivq0000001vg2-att/data_j.xlsx"

# ── 韓國：代號 → (中文名, 族群) ──
KR = {
    "005930": ("三星電子", "記憶體／半導體"), "000660": ("SK 海力士", "記憶體／半導體"), "042700": ("韓美半導體", "半導體設備"),
    "403870": ("HPSP", "半導體設備"), "240810": ("圓益IPS", "半導體設備"), "058470": ("LEENO", "半導體設備"), "039030": ("EO Technics", "半導體設備"),
    "009150": ("三星電機", "電子零組件"), "011070": ("LG Innotek", "電子零組件"), "007660": ("ISU Petasys", "電子零組件"),
    "373220": ("LG 新能源", "二次電池"), "006400": ("三星 SDI", "二次電池"), "247540": ("Ecopro BM", "二次電池"), "086520": ("Ecopro", "二次電池"),
    "003670": ("浦項 Future M", "二次電池"), "051910": ("LG 化學", "二次電池"), "005490": ("POSCO 控股", "二次電池"),
    "329180": ("HD 現代重工", "造船"), "009540": ("HD 韓國造船海洋", "造船"), "010140": ("三星重工", "造船"), "042660": ("韓華海洋", "造船"),
    "012450": ("韓華航太", "國防"), "079550": ("LIG Nex1", "國防"), "064350": ("現代 Rotem", "國防"), "047810": ("韓國航太", "國防"),
    "034020": ("斗山能源", "核電"), "052690": ("韓電技術", "核電"), "267260": ("HD 現代電氣", "電力設備"), "010120": ("LS Electric", "電力設備"),
    "298040": ("曉星重工", "電力設備"), "005380": ("現代汽車", "汽車"), "000270": ("起亞", "汽車"), "012330": ("現代摩比斯", "汽車"),
    "207940": ("三星生物", "生技"), "068270": ("賽特瑞恩", "生技"), "196170": ("Alteogen", "生技"),
    "105560": ("KB 金融", "金融"), "055550": ("新韓金融", "金融"), "086790": ("韓亞金融", "金融"), "316140": ("友利金融", "金融"),
    "035420": ("Naver", "網路"), "035720": ("Kakao", "網路"), "028260": ("三星物產", "控股"), "402340": ("SK Square", "控股"),
}

num = lambda s: float(re.sub(r"[^\d.\-+]", "", s) or 0)


def get(url, enc=None, tries=3):
    for k in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=(10, 30))
            r.raise_for_status()
            return r.content.decode(enc, errors="replace") if enc else r.text
        except Exception as e:
            if k == tries - 1:
                print(f"  [提醒] 讀取失敗 {url[:80]}：{e}", flush=True)
            time.sleep(2 * (k + 1))
    return None


# ── 日本 ──
def jpx_sectors():
    """代號 → 33 業種。JPX 每月更新一次；存一份在 data/jpx-sectors.json，超過 25 天才重抓"""
    p = f"{R}/data/jpx-sectors.json"
    try:
        old = json.load(open(p, encoding="utf-8"))
        if (time.time() - old.get("at", 0)) < 25 * 86400 and old.get("m"):
            return old["m"]
    except Exception:
        old = {}
    try:
        import io, openpyxl
        r = requests.get(JPX_XLSX, headers=UA, timeout=(10, 60))
        r.raise_for_status()
        ws = openpyxl.load_workbook(io.BytesIO(r.content), read_only=True).active
        rows = ws.iter_rows(values_only=True)
        head = [str(h or "") for h in next(rows)]
        ic, i33 = head.index("コード"), head.index("33業種区分")
        m = {str(x[ic]).strip(): str(x[i33]).strip() for x in rows if x[ic] and x[i33] and str(x[i33]).strip() != "-"}
        json.dump({"at": time.time(), "m": m}, open(p, "w", encoding="utf-8"), ensure_ascii=False)
        print(f"  JPX 業種表：{len(m)} 檔", flush=True)
        return m
    except Exception as e:
        print(f"  [提醒] JPX 業種表更新失敗，用舊的：{e}", flush=True)
        return old.get("m", {})


def jp_rank():
    """Yahoo! Japan 売買代金ランキング前 100 名（兩頁），排除 ETF／REIT"""
    out = []
    for page in (1, 2):
        h = get(f"https://finance.yahoo.co.jp/stocks/ranking/tradingValueHigh?market=all&term=daily&page={page}")
        if not h:
            break
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
            m = re.search(r'href="https://finance\.yahoo\.co\.jp/quote/([0-9A-Z]{4})\.T"[^>]*>(.*?)</a>', tr, re.S)
            if not m:
                continue
            txt = re.sub(r"<[^>]+>", "\n", tr)
            if re.search(r"ETF|ETN|REIT|上場投信", txt):
                continue
            pct = re.search(r"([+\-]?\d+(?:\.\d+)?)\s*%", txt)            # 數字和 % 在不同標籤裡，中間會有換行
            vals = re.findall(r"\d{1,3}(?:,\d{3}){3,}", txt)          # 売買代金：至少 1,000,000,000 円
            if not pct or not vals:
                continue
            out.append({"c": m.group(1), "jn": re.sub(r"\(株\)|（株）", "", unicodedata.normalize("NFKC", html.unescape(re.sub(r"<[^>]+>", "", m.group(2))))).strip(),
                        "p": float(pct.group(1)), "v": num(vals[-1]) / 1e8})   # 億円
        time.sleep(1)
    print(f"  日本成交值排行：{len(out)} 檔", flush=True)
    return out


def yahoo_rank(codes, sfx):
    """備援：排行頁抓不到時，用對照表裡的股票自己算成交值（收盤×成交量，Yahoo chart API，和 jpkr.py 同一個接口）。
    範圍只有對照表那幾十檔，占比是「占追蹤股」，不是占全市場。最後一根不是今天的不算。"""
    out, today = [], dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date().isoformat()
    for c in codes:
        try:
            r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{c}.{sfx(c)}", params={"range": "10d", "interval": "1d"},
                             headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
            x = r.json()["chart"]["result"][0]
            q, off = x["indicators"]["quote"][0], x["meta"].get("gmtoffset", 0)
            b = [(dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date().isoformat(), cl, v) for t, cl, v in zip(x.get("timestamp") or [], q["close"], q["volume"]) if cl]
            if len(b) >= 2 and b[-1][0] == today and b[-1][2]:
                out.append({"c": c, "jn": c, "kn": c, "p": (b[-1][1] / b[-2][1] - 1) * 100, "v": b[-1][1] * b[-1][2] / 1e8})
        except Exception:
            pass
        time.sleep(0.25)
    print(f"  備援成交值：{len(out)}／{len(codes)} 檔", flush=True)
    return sorted(out, key=lambda x: -x["v"]) if len(out) >= len(codes) * .6 else []


KQ = {"403870", "240810", "058470", "039030", "247540", "086520", "196170"}      # 對照表裡屬於 KOSDAQ 的


# ── 韓國 ──
def kr_rank():
    """Naver 市值排行（KOSPI 2 頁＋KOSDAQ 1 頁，每頁 50 檔）用 現價×成交量 算成交值"""
    out = []
    for sosok, pages in ((0, (1, 2, 3, 4)), (1, (1, 2))):
        for page in pages:
            h = get(f"https://finance.naver.com/sise/sise_market_sum.naver?sosok={sosok}&page={page}", "cp949")
            if not h:
                continue
            for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
                m = re.search(r'code=(\d{6})"[^>]*class="tltle"[^>]*>([^<]+)</a>', tr)
                if not m:
                    continue
                nums = re.findall(r'<td class="number[^"]*">\s*(.*?)\s*</td>', tr, re.S)
                nums = [re.sub(r"<[^>]+>|\s", "", x) for x in nums]
                # 預設欄位：現價、漲跌、漲跌幅、面額、市值、上市股數、外資比例、成交量、PER、ROE
                try:
                    price, pct, vol = num(nums[0]), num(nums[2].replace("%", "")), num(nums[7])
                except Exception:
                    continue
                if "하락" in tr and pct > 0:
                    pct = -pct
                out.append({"c": m.group(1), "kn": m.group(2).strip(), "p": pct, "v": price * vol / 1e8})   # 億韓元
            time.sleep(0.8)
    out.sort(key=lambda x: -x["v"])
    print(f"  韓國成交值估算：{len(out)} 檔", flush=True)
    return out[:100]


def kr_themes():
    """Naver 테마별 시세（漲幅排序第 1 頁）：主題名、漲跌幅、上漲／下跌家數、主導股"""
    h = get("https://finance.naver.com/sise/theme.naver", "cp949")
    out = []
    if not h:
        return out
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
        m = re.search(r'type=theme&(?:amp;)?no=(\d+)"[^>]*>([^<]+)</a>', tr)
        if not m:
            continue
        pc = re.search(r"([+\-]?\d+\.\d+)%", tr)
        cnt = [int(x) for x in re.findall(r'<td class="number[^"]*">\s*(\d+)\s*</td>', tr)]
        lead = re.findall(r'code=(\d{6})"[^>]*>([^<]+)</a>', tr)
        if pc:
            out.append({"no": m.group(1), "kn": m.group(2).strip(), "p": float(pc.group(1)),
                        "up": cnt[0] if len(cnt) >= 3 else None, "dn": cnt[2] if len(cnt) >= 3 else None,
                        "lead": [KR.get(c, (n.strip(),))[0] for c, n in lead[:2]]})
    print(f"  韓國主題：{len(out)} 個", flush=True)
    return out


def hot(rows, name_of, group_of):
    """依族群加總成交值，給占比、加權漲跌、主力股"""
    tot = sum(r["v"] for r in rows) or 1
    G = {}
    for r in rows:
        g = group_of(r)
        x = G.setdefault(g, {"g": g, "v": 0, "pv": 0, "s": []})
        x["v"] += r["v"]; x["pv"] += r["v"] * r["p"]; x["s"].append([name_of(r), round(r["p"], 2), round(r["v"])])
    out = []
    for x in G.values():
        out.append({"g": x["g"], "sh": round(x["v"] / tot * 100, 1), "p": round(x["pv"] / x["v"], 2) if x["v"] else 0,
                    "n": len(x["s"]), "s": sorted(x["s"], key=lambda s: -s[2])[:4]})
    return sorted(out, key=lambda x: -x["sh"])


# ── 新聞 ──
def news(keys):
    """keys：[(搜尋詞, [標題要包含的字，空＝不限])]；回傳去重後最近 20 小時的標題"""
    try:
        from news_collect import get as fsearch, ts, clean
    except Exception as e:
        print("  [提醒] 新聞模組載入失敗：", e)
        return []
    cut, seen, out = time.time() - 20 * 3600, set(), []
    for kw, must in keys:
        data = fsearch(kw) or []
        for it in data:
            t, title = ts(it.get("publish_time")), clean(it.get("title"))
            if not t or t < cut or not title or title in seen:
                continue
            if must and not any(w.lower() in title.lower() for w in must):
                continue
            seen.add(title)
            out.append({"k": kw, "t": title, "u": it.get("url", ""), "ts": int(t)})
        time.sleep(1)
    out.sort(key=lambda x: -x["ts"])
    print(f"  日韓新聞：{len(out)} 則", flush=True)
    return out[:40]


UPW = r"領漲|帶動|推升|走強|走高|強勢|上漲|大漲|勁揚|收高|飆"
DNW = r"領跌|拖累|走弱|走低|弱勢|下跌|大跌|重挫|收低|收黑|受挫"


WHY = re.compile(r"漲|跌|領升|升逾|買入|賣出|買超|賣超|成交|資金|財報|業績|營收|獲利|盈利|訂單|需求|報價|價格|出口|關稅|制裁|升息|降息|評級|缺貨|短缺|供應|產能|擴產|減產|庫存|併購|收購|合併|補貼")
NOWHY = re.compile(r"人才|大學|獎金|捐|贊助|辦公大樓|信託|運營啟動|運營啓動|典禮|徵才|招聘")


def why_ok(why):
    """族群為什麼熱：只留和股價、供需、財報有關的；人才培養、獎金這類新聞不能當原因，寧可不寫"""
    return {k: v for k, v in (why or {}).items() if WHY.search(v) and not NOWHY.search(v)}


def ai_bad(a, J):
    """AI 摘要和當天漲跌對不上就回傳原因：跌的股票寫成帶動上漲（或相反）、指數有漲有跌卻寫全面。成交值第一不等於領漲。"""
    P = {}
    for r in J.get("st") or []:
        P[r[0]] = r[2]
    for r in (J.get("jp_top") or []) + (J.get("kr_top") or []):
        P[r[0]] = r[2]
    for t in [a.get("one", "")] + [f"{k}{v}" for k, v in (a.get("why") or {}).items()]:
        for s in re.split(r"[，。；,;]", re.sub(r"[【】]", "", t)):
            s = s.replace(" ", "")
            for n, p in P.items():
                if n.replace(" ", "") in s:
                    if p < 0 and re.search(UPW, s) and not re.search(DNW, s):
                        return f"{n} 當天 {p:+.1f}%，卻寫「{s}」"
                    if p > 0 and re.search(DNW, s) and not re.search(UPW, s):
                        return f"{n} 當天 {p:+.1f}%，卻寫「{s}」"
    ix = [x[2] for x in J.get("idx") or [] if x[0] in ("日經", "KOSPI", "KOSDAQ")]
    if ix and re.search(r"全面|同步|齊[漲跌]", a.get("one", "")) and min(ix) < 0 < max(ix):
        return "日韓指數有漲有跌，卻寫全面"
    return None


def ai_summary(J):
    """Gemini 寫一句總結＋各熱族群一行原因；只能用材料裡的標題"""
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key or not J.get("news"):
        return None
    mat = {"指數": J.get("idx"), "個股當日漲跌%": {r[0]: r[2] for r in J.get("st") or []}, "日本最熱族群": [[h["g"], h["sh"], h["p"], [s[0] for s in h["s"]]] for h in J.get("jp_hot", [])[:5]],
           "韓國最熱族群": [[h["g"], h["sh"], h["p"], [s[0] for s in h["s"]]] for h in J.get("kr_hot", [])[:5]],
           "韓國主題漲幅前段": [[t["kn"], t["p"]] for t in J.get("kr_th", [])[:6]],
           "新聞標題": [x["t"] for x in J["news"][:30]]}
    prompt = ("你是台股研究助理。以下是今天日股、韓股收盤資料（族群格式：名稱、成交值占比%、成交值加權漲跌%、主力股）與新聞標題。\n"
              "用繁體中文（台灣用語）輸出 JSON：{\"one\":\"一句話總結今天日韓盤勢（50 字內），把 2～3 個最熱族群用【】框起來\","
              "\"why\":{\"族群名稱\":\"這個族群今天為什麼熱（25 字內）\"}}。\n"
              "規則：只能用材料裡的事實；成交額第一不等於領漲，寫誰帶動漲跌前要先核對它的漲跌%；why 只寫有標題明確提到該族群或其主力股的，找不到就不要放；why 必須是會影響股價的事（財報、訂單、報價、供需、政策、資金進出），人才培養、獎金、活動、蓋辦公室不算；不預測走勢、不做買賣建議。\n\n"
              + json.dumps(mat, ensure_ascii=False))
    for model in [os.environ.get("GEMINI_MODEL", "") or "gemini-flash-latest", "gemini-flash-lite-latest"]:
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                              params={"key": key}, timeout=(15, 90),
                              json={"contents": [{"parts": [{"text": prompt}]}],
                                    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}})
            a = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            if isinstance(a, dict) and a.get("one"):
                a = {"one": str(a["one"])[:80], "why": why_ok({k: str(v)[:40] for k, v in (a.get("why") or {}).items()})}
                bad = ai_bad(a, J)
                if bad:
                    print(f"  [提醒] 日韓 AI 摘要不採用（{model}）：{bad}", flush=True)
                    continue
                return a
        except Exception as e:
            print(f"  [提醒] Gemini {model} 失敗：{e}", flush=True)
    return None


def names_zh(raw):
    """對照表沒有的日文／韓文公司名，用 Gemini 翻成中文（沒有金鑰或失敗就保留原文）"""
    raw = [n for n in dict.fromkeys(raw) if n and re.search(r"[\u3040-\u30ff\uac00-\ud7a3]", n)]
    if not raw:
        return {}
    try:
        from news_collect import translate
        return {k: v for k, v in (translate(raw) or {}).items() if len(v) <= 16}
    except Exception as e:
        print("  [提醒] 公司名翻譯失敗：", e)
        return {}


def collect(J, live):
    """J＝jpkr.py 的輸出；live＝{'jp':今天有開盤, 'kr':...}。直接把結果寫進 J"""
    keys = [("日股", []), ("日經", ["日經", "日股", "日本股"]), ("韓股", []), ("KOSPI", ["KOSPI", "韓股", "韓國股"])]
    if live.get("jp"):
        try:
            sec = jpx_sectors()
            rows = jp_rank()
            if len(rows) < 20:
                rows = yahoo_rank(list(JP), lambda c: "T"); J["jp_src"] = "list"
            if rows:
                zh = names_zh([r["jn"] for r in rows[:40] if r["c"] not in JP])
                nm = lambda r: JP[r["c"]][0] if r["c"] in JP else zh.get(r["jn"], r["jn"])
                grp = lambda r: JP[r["c"]][1] if r["c"] in JP else S33.get(sec.get(r["c"], ""), "其他")
                J["jp_top"] = [[nm(r), r["c"], round(r["p"], 2), round(r["v"]), grp(r)] for r in rows[:10]]
                J["jp_hot"] = hot(rows, nm, grp)[:8]
                for h in J["jp_hot"][:3]:
                    keys.append((h["s"][0][0], [h["s"][0][0]]))
        except Exception as e:
            print("  [提醒] 日本熱族群失敗：", e)
    if live.get("kr"):
        try:
            rows = kr_rank()
            if len(rows) < 20:
                rows = yahoo_rank(list(KR), lambda c: "KQ" if c in KQ else "KS"); J["kr_src"] = "list"
            if rows:
                zh = names_zh([r["kn"] for r in rows[:40] if r["c"] not in KR])
                nm = lambda r: KR[r["c"]][0] if r["c"] in KR else zh.get(r["kn"], r["kn"])
                grp = lambda r: KR[r["c"]][1] if r["c"] in KR else "其他"
                J["kr_top"] = [[nm(r), r["c"], round(r["p"], 2), round(r["v"]), grp(r)] for r in rows[:10]]
                J["kr_hot"] = [h for h in hot(rows, nm, grp) if h["g"] != "其他"][:8]
                for h in J["kr_hot"][:3]:
                    keys.append((h["s"][0][0], [h["s"][0][0].replace(" ", "")]))
        except Exception as e:
            print("  [提醒] 韓國熱族群失敗：", e)
        try:
            th = kr_themes()
            if th:
                J["kr_th"] = sorted(th, key=lambda t: -t["p"])[:8]
                try:                                     # 韓文主題名翻成中文（沒有金鑰就保留韓文）
                    from news_collect import translate
                    tr = translate([t["kn"] for t in J["kr_th"]]) or {}
                    for t in J["kr_th"]:
                        t["n"] = tr.get(t["kn"]) or t["kn"]
                except Exception as e:
                    print("  [提醒] 主題翻譯失敗：", e)
        except Exception as e:
            print("  [提醒] 韓國主題失敗：", e)
    J["news"] = news(keys)
    a = ai_summary(J)
    if a:
        J["ai"] = a
