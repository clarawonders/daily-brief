#!/usr/bin/env python3
"""盤前新聞篩選：擋掉雜訊、無關的陸股港股、純政治，並把同一件事的多則報導合併成一則。
規則詞放 data/news-filter.json；國際大廠、題材詞、判斷順序在這裡。news_collect.py 會呼叫 run()。
單獨執行可試跑某天：python scripts/news_filter.py 2026-12-18"""
import json, os, re, sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 國際上真正牽動台股的公司：標題提到就算相關
CO = r"輝達|NVIDIA|台積電|TSMC|美光|海力士|博通|AMD|超微|英特爾|Intel|高通|聯發科|ASML|應用材料|科林研發|東京威力|愛德萬|IBIDEN|揖斐電|日東紡|村田|TDK|信越|SUMCO|三星電機|LG伊諾特|Marvell|邁威爾|Coherent|Lumentum|康寧|安費諾|Vertiv|維諦|伊頓|Eaton|台達|GE Vernova|西門子能源|Bloom Energy|CoreWeave|Wolfspeed|意法|英飛凌|恩智浦|德州儀器|安森美|鎧俠|SanDisk|閃迪|西部數據|希捷|堀場|戴爾|美超微|Palantir|軟銀|Arm\b|鴻海|廣達|緯創|緯穎|英業達|仁寶|和碩|華碩|技嘉|微星|台達電|日月光|欣興|南電|景碩|臻鼎|台光電|台燿|聯茂|金像電|奇鋐|雙鴻|健策|世芯|創意電子|智原|力旺|信驊|祥碩|瑞昱|聯電|世界先進|力積電|南亞科|華邦電|旺宏|群聯|威剛|國巨|華新科|大立光|玉晶光|上銀|研華|川湖|貿聯|穎崴|旺矽|精測|京元電|環球晶|中砂|家登|弘塑|萬潤|友達|群創|聯亞|穩懋|宏捷科|光聖|波若威|上詮|華星光|中華電|長榮|陽明|萬海|鴻佰|崇越|撼訊|文曄|大聯大"
# 什麼都做的大公司：還要同時提到生意或科技才留
BIG = r"三星|蘋果|Apple|Meta|微軟|Google|谷歌|亞馬遜|AWS|OpenAI|Anthropic|特斯拉|SpaceX|甲骨文|Oracle|馬斯克|xAI|日本東麗|IBM|索尼"
BIZ = r"資本支出|資本開支|營收|財報|業績|獲利|毛利|指引|展望|IPO|上市|擴|投資|訂單|收購|入股|合作|採購|漲價|降價|均價|裁員|量產|出貨|供應|產能|代工|自研|晶片|半導體|記憶體|DRAM|HBM|NAND|LPDDR|AI|資料中心|機器人|Robotaxi|無人駕駛|自動駕駛|電力|買電|天然氣|發射|星鏈|美元|升|跌|回購|份額|手機產量"
TERM = r"半導體|晶片|晶圓|封裝|CoWoS|HBM|DRAM|D-RAM|NAND|記憶體|SSD|PCB|CCL|銅箔|基板|載板|玻纖|T-?glass|MLCC|被動元件|CPO|NPO|光模組|光通訊|矽光|共同封裝|ASIC|AI伺服器|AI 伺服器|伺服器|資料中心|液冷|散熱|固態變壓器|HVDC|800V|GPU|TPU|奈米|先進製程|低軌|銅價|稀土|出口管制|SoC|EUV|OLED|人形機器人"
# 題材詞（2026-12-22 補）：TERM 原本只有半導體和伺服器，網通、資安、工具機、軍工等族群的新聞會被當成「跟台股無關」。
# 12/07～12/21 的 PQC 網通換機潮，10 則真實標題有 9 則因此漏掉
TERM2 = r"PQC|後量子|抗量子|量子安全|網通|交換器|路由器|基地台|寬頻|FWA|Wi-?Fi ?[78]|換機潮|資安(股|概念|廠|業|族群|支出|需求|商機|升級|防護|法|產業|ETF|題材|設備|晶片|標準)|工業電腦|邊緣 ?AI|工具機|機器人(?!理財)|減速機|滾珠螺桿|軍工|無人機|國防(訂單|預算|產業)|重電|變壓器|強韌電網|BBU|連接器|連接線|銅纜|機殼|滑軌|探針卡|測試介面|封測|矽晶圓|磷化銦|InP|砷化鎵|化合物半導體|電源供應器|面板(廠|價|報價)|光學鏡頭|無塵室|廠務|太陽能|矽智財"
# 平常是雜訊，但和題材或台股公司一起出現就要留
SOFT = {"資安", "駭客", "漏洞", "密碼學", "韌體", "工作站", "防衛事業", "彈藥", "電子戰", "無人艦", "亮燈", "投信"}
# 兩個字的公司名容易和一般用語混在一起，只收族群名單裡的，並排除下面這些
AMB = set("世界 全新 創意 正文 合一 新興 光環 大億 中工 資通 佳能 宏泰 恩德 南亞 合機 和大 和椿 亞力 東台 力成 力致 大綜 中航 中天 中裕 中鴻 東陽 東元 全漢 安集 家登 高鋒 精材 長榮 台聚 福裕 達明 智擎".split())
MKT = r"電價|台股|台指|美股|費半|那斯達克|納指|道瓊|標普|KOSPI|日經|外資|投信|三大法人|融資|央行|聯準會|升息|降息|利率|通膨|CPI|非農|新台幣|台幣|匯率|美元|美債|殖利率|油價|原油|布油|布蘭特|油輪|金價|銅|營收|法說|股利|庫藏股|現增|減資|併購|國安基金|房市|信用管制|關稅|CPTPP|EFA|四巫日|牛市|熊市|AI末日|AI支出|資本支出|金管會"
# 陸股港股小公司的寫法
CN1 = r"[（(]\s*(?:\d{6}|0\d{4}|\d{4,5})(?:\.(?:SZ|SH|BJ|HK))?\s*[)）]"
CN2 = r"科創板|科創|北交所|創業板|A股|港股|滬指|深成指|恆指|恒指|恒生|新三板|連板|赴港|註冊資本|注冊資本|募投|㎡|投資者關係|互動平台|人民幣|貴安|國產車|東吳|開工！|實幹|證監局|警示函"
SUF = r"股份|科技|電子|集團|光電|智能|材料|新材|電氣|電器|集成|精密|能源|重工|機電|半導體|光子|通信|化工|建材"
GLOB = r"^(美光|三星|輝達|高盛|花旗|大摩|小摩|美銀|川普|馬斯克|黃仁勳|機構|報道|報導|外媒|韓媒|日媒|獨家|消息|市場傳聞|彭博|路透|快訊|更新|華爾街日報|CNBC|盧特尼克|楊金龍|央行|台股|美股|鴻海|臻鼎|SK|AMD|臺|台|分析師|專家|調查|研調|TrendForce|Omdia|IDC|此前|黃|蘇|魏)"
ADR = r"ADR\s*\d{0,2}日?(收盤)?(上漲|下跌|漲|跌)[\d.]+美元|折台股"
VOICE = r"川普|Trump|白宮|國會|參議員|眾議院|美參院|美眾院|總統"


def jload(p, d):
    try:
        return json.load(open(f"{R}/{p}", encoding="utf-8"))
    except Exception:
        return d


def tw_names():
    """台灣上市櫃公司名稱（3 個字以上，避免跟一般詞混淆）"""
    try:
        t = open(f"{R}/chips-data.js", encoding="utf-8").read()
        S = json.JSONDecoder().raw_decode(t[t.index("=") + 1:].lstrip())[0]["S"]
        return {re.sub(r"[-*].*$", "", v[0]) for v in S.values() if len(re.sub(r"[-*].*$", "", v[0])) >= 3}
    except Exception:
        return set()


def tw_short():
    """族群名單（groups.json）裡兩個字的公司名：智邦、啟碁、中磊…"""
    try:
        G = json.load(open(f"{R}/groups.json", encoding="utf-8"))
        want = {c for cs in G["themes"].values() for c in cs}
        t = open(f"{R}/chips-data.js", encoding="utf-8").read()
        S = json.JSONDecoder().raw_decode(t[t.index("=") + 1:].lstrip())[0]["S"]
        n = {c: re.sub(r"[-*].*$", "", v[0]) for c, v in S.items()}
        n.update({c: re.sub(r"[-*].*$", "", v) for c, v in (G.get("names") or {}).items()})
        return {n[c] for c in want if len(n.get(c, "")) == 2} - AMB | {"啓碁"}
    except Exception:
        return set()


class Filter:
    def __init__(self):
        C = jload("data/news-filter.json", {})
        self.rep = C.get("replace", {})
        self.cn = [self.norm(w) for w in C.get("keep_cn", [])]
        self.drop = [self.norm(w) for w in C.get("drop", [])]
        self.pun = [self.norm(w) for w in C.get("pundit", [])]
        self.op = [self.norm(w) for w in C.get("opinion", [])]
        self.pol = C.get("politics_ok", [])
        self.tw = tw_names()
        self.tw2 = tw_short()

    def norm(self, t):
        for a, b in self.rep.items():
            if a == "長鑫存儲":
                continue
            t = t.replace(a, b)
        return t

    def focus(self, t):
        """重點追蹤的個股：只擋喊盤和 ADR 價格，其他都留"""
        return "投顧名嘴" if any(w in t for w in self.pun) else "雜訊" if re.search(ADR, t) else None

    def why(self, t, src, voices):
        """回傳 None＝留；否則回傳擋掉的原因"""
        if re.search(ADR, t):
            return "ADR 價格"
        hot = re.search(TERM2, t) or any(n in t for n in self.tw2)
        for w in self.drop:
            if w in t and not (w in SOFT and hot):
                return "雜訊：" + w
        for w in self.pun:
            if w in t:
                return "投顧名嘴"
        if not re.search(r"法說|財報|營收|央行.*(升息|降息)|出口管制", t) and (any(w in t for w in self.op) or re.search(r"？$", t)):
            return "評論猜測"
        futu = not src or src == "富途"
        cn = any(w in t for w in self.cn)
        co = re.search(CO, t)
        tw = any(n in t for n in self.tw) or any(n in t for n in self.tw2)
        big = re.search(BIG, t)
        term, biz, mkt = re.search(TERM, t) or re.search(TERM2, t), re.search(BIZ, t), re.search(MKT, t)
        if futu:
            if re.search(r"目標價|評級|最高看至|買入|增持評|首選股", t):
                return "券商評等"
            if re.search(r"美股異動|股價.{0,12}(發生了什麼|詳情)|^\W*(收評|午評)", t):
                return "盤中異動"
            m = re.match(r"^(.{2,8}?)[：:]", t)                 # 「某某股份：公司……」＝公司回答投資人
            if m and not any(w in m.group(1) for w in self.cn) and not re.match(GLOB, m.group(1)) and not re.search(CO, m.group(1)) and re.search(r"[：:].{0,6}(公司|現階段|目前|因|預計|產品|擬|已|不涉及|截至|\d{4}年|主業|暖通|機器人|新能源|併購)", t):
                return "無關陸股"
            if not cn and (re.search(CN1, t) or re.search(CN2, t)):
                return "無關陸股"
            if not cn and not co and not tw and not big and re.search(r"佈局|布局|定增|概念|熱點|擴產是|份有限", t):
                return "無關陸股"
            if not cn and not co and not tw:
                m = re.search(r"([\u4e00-\u9fff]{2,4})(" + SUF + r")", t)
                if m and not big and re.search(r"擴產|併購|入股|概念|漲超|漲停|訂單|機器人|認證|回應", t):
                    return "無關陸股"
        if re.search(VOICE, t) and not any(w in t for w in self.pol) and not mkt:
            return "純政治"
        if "黃仁勳" in (voices or []) or re.search(r"馬斯克|特斯拉|SpaceX", t) and re.search(r"AI|晶片|博通|機器人|星鏈|資料中心|IPO|營收|量產|無人駕駛|Robotaxi|Optimus|訂單|頻寬", t):
            return None
        if cn or co or tw or term or (big and biz):
            return None
        if mkt and (not futu or re.search(r"美股|納指|費半|聯準會|央行|銅價|油價|原油|升息|降息|收盤|要聞|頭條", t)):
            return None
        return "跟台股無關"


# 新聞類型：依序比對，第一個符合的就是（網頁照這個順序排，事實價值高的在前）
KIND = [
    ("政策・管制", r"出口管制|管制|實體清單|黑名單|禁令|禁售|制裁|關稅|貿易|補貼|走私|聽證|國會|參院|眾院|參議員|議員|司法部|商務部|經濟部|法案|調查|盧特尼克|內鬼|盜賣|白宮|監管|起訴|豁免|川普|稀土"),
    ("行情・總經", r"美股|台股|台指|道瓊|納指|那指|費半|KOSPI|收盤|盤後|盤中|(?<!港)股市(?!值)|央行|聯準會|升息|降息|利率|油價|原油|金價|銅價|金銅|台幣|匯率|通膨|CPI|隔夜要聞|大宗商品"),
    ("財報・法說", r"法說|財報|財季|營收|獲利|盈利|毛利|EPS|每股收益|業績|指引|展望|10-K|10-Q|年報|季報|股利|股息|回購|庫藏股|資本支出|資本開支|在手訂單"),
    ("價格・供需", r"漲價|降價|跌價|價格|均價|報價|合約價|現貨|缺貨|供不應求|短缺|吃緊|售罄|庫存|供應受限|供應疑慮|長約|份額|市占|出貨量|需求|產量|料大漲"),
    ("訂單・擴產", r"訂單|擴產|擴建|建廠|設廠|晶圓廠|封裝廠|產能|量產|入股|收購|併購|合作|攜手|簽|投資|採購|認購|股權|合資|協議|協定|供貨|出貨|試產|交付|代工|設計|開發|推出|發佈|發表|新一代|路線|自研|通過|認證|加入|導入|融資|貸款|付款|租賃|租|買下|購入|出售|擴廠|設.{0,4}廠|廠房|投產|新廠|加碼|投建|啟動|展示|公佈|披露|標準獲批|取得|供應(?!鏈)"),
]


# 題材（對應台股族群）：一則可以屬於多個題材
THEME = [
    ("AI伺服器", r"伺服器|輝達|NVIDIA|GB\d00|Rubin|Blackwell|H200|B200|鴻海|鴻佰|廣達|緯創|緯穎|英業達|戴爾|美超微|資料中心|CoreWeave"),
    ("自研晶片", r"ASIC|TPU|自研|博通|Marvell|邁威爾|世芯|創意電子|智原|聯發科|客製化晶片"),
    ("記憶體", r"記憶體|DRAM|D-RAM|HBM|NAND|SSD|LPDDR|美光|海力士|鎧俠|SanDisk|閃迪|長鑫|長江存儲|南亞科|華邦電|旺宏|群聯|威剛|KV ?Cache|存儲"),
    ("晶圓代工・設備", r"台積電|TSMC|晶圓廠|晶圓代工|奈米|先進製程|14A|18A|晶背供電|ASML|光刻機|EUV|應用材料|科林|東京威力|堀場|MFC|中芯|聯電|世界先進|力積電|靜電吸盤|光罩|英特爾.{0,12}代工"),
    ("先進封裝・測試", r"封裝|CoWoS|日月光|京元電|穎崴|旺矽|精測|探針|測試座|愛德萬|玻璃基板"),
    ("PCB・載板・被動", r"PCB|CCL|銅箔|基板|載板|玻纖|T-?glass|MLCC|被動元件|欣興|南電|景碩|臻鼎|台光電|台燿|金像電|國巨|IBIDEN|村田|三星電機|LG伊諾特|建滔|深南|滬電|勝宏"),
    ("光通訊", r"CPO|NPO|光模組|光通訊|光通信|矽光|共同封裝|Lumentum|Coherent|中際旭創|新易盛|天孚|波若威|上詮|華星光|聯亞|IOWN|以光代電"),
    ("電力・散熱", r"液冷|散熱|電力|供電(?!路)|電價|800V|HVDC|固態變壓器|變壓器|天然氣管|發電|電網|維諦|Vertiv|伊頓|Vernova|奇鋐|雙鴻|台達電|電廠|用電"),
    ("機器人・電動車", r"機器人|Optimus|特斯拉|自動駕駛|無人駕駛|Robotaxi|FSD|比亞迪|電動車"),
    ("低軌衛星", r"SpaceX|星鏈|衛星|低軌|火箭|藍色起源"),
    ("網通・資安", r"PQC|後量子|抗量子|量子安全|網通|交換器|路由器|基地台|寬頻|FWA|Wi-?Fi ?[78]|資安|智邦|啟碁|啓碁|中磊|智易|合勤|普萊德|神準|明泰|友訊|立端|中華資安|安碁|思科|Cisco|Arista"),
    ("工業電腦・工具機", r"工業電腦|邊緣 ?AI|工具機|滾珠螺桿|減速機|研華|樺漢|新漢|上銀|大銀微|亞德客"),
    ("軍工・無人機", r"軍工|無人機|國防|漢翔|雷虎|亞航|龍德|彈藥|無人艦"),
    ("手機・PC", r"手機|iPhone|蘋果|高通|驍龍|SoC|筆電|\bPC\b|AMD|Nova Lake|小米|聯想|OLED|面板|玉晶光|大立光"),
]


def themes(t):
    t = re.sub(r"晶背供電", "晶背", t) if "晶背供電" in t else t
    return [k for k, w in THEME if re.search(w.replace("晶背供電", "晶背"), t)][:3]


def kind(t):
    if re.search(r"財季|財報|營收|EPS|每股收益|法說|10-K", t) and not re.search(r"美股|台股|道瓊", t):
        return "財報・法說"
    return next((k for k, w in KIND if re.search(w, t)), "其他產業")


def grams(t):
    s = re.sub(r"[\W_]+|\d+", "", t)
    return {s[i:i + 2] for i in range(len(s) - 1)}


STOP = grams("輝達台積電美光三星電子海力士川普馬斯克黃仁勳晶片人工智慧資料中心台股美股表示預計消息公司市場分析師")
ALIAS = {"NVIDIA": "輝達", "TSMC": "台積電", "Intel": "英特爾", "超微": "AMD", "邁威爾": "Marvell", "谷歌": "Google", "AWS": "亞馬遜", "Oracle": "甲骨文", "Apple": "蘋果", "長存": "長江存儲"}
EARN = r"財報|財季|Q[1-4]|季度|業績|營收|盈利|EPS|每股收益|指引|毛利率"
CLICK = r"曝|！.*！|？|它」|竟|恐|慘|爆|瘋|狂|關鍵|1事|詳情|你需要"


def topics(items):
    """替每則標上「事件」：先用規則（財報、美股行情、台股行情、兩家公司之間的事），再找當天一再出現的詞（人名、事件名）"""
    F = Filter(); names = re.compile("|".join([CO, BIG] + [re.escape(w) for w in sorted(F.cn, key=len, reverse=True)]))
    K = {}
    for i, x in enumerate(items):
        t = x["t"]; c = []
        for w in names.findall(t):
            w = ALIAS.get(w, w); w = "鴻海" if w == "鴻佰" else w
            if w not in c:
                c.append(w)
        k = []
        if re.search(r"內鬼|盜賣|遭竊|竊取|竊輝達", t):
            k.append("鴻佰內鬼")
        if len(c) == 1 and re.search(EARN, t):
            k.append(c[0] + "財報")
        if re.search(r"美股|道瓊|費半|那斯達克|那指|納指|三大指數|股市盤中|晶片股|半導體類股", t) and re.search(r"漲|跌|收|開盤|反彈|反攻|飆|強彈|掌", t):
            k.append("美股行情")
        if re.search(r"台股|台指", t) and re.search(r"漲|跌|點|彈|萬|拉", t):
            k.append("台股行情")
        if re.search(r"央行", t) and re.search(r"升息|降息|半碼", t):
            k.append("央行利率")
        if re.search(r"黑名單|實體清單|封殺.*企業", t):
            k.append("出口管制黑名單")
        if re.search(r"油輪|油價|原油|布蘭特", t):
            k.append("油價")
        if len(c) >= 2 and re.search(r"入股|合作|收購|協議|長約|合約|訂單|縮減|削減|自研|共同|攜手", t):
            k.append("＋".join(sorted(c[:2])))
        if "台積電" in c and re.search(r"德州|得州|亞利桑那|2奈米廠", t):
            k.append("台積電美國廠")
        K[i] = k
    # 當天大事：同一個人名／事件詞出現在 8 則以上標題（公司、題材、常用詞先挖掉，避免不同事情被併在一起）
    cnt = {}
    bad = re.compile("|".join([CO, BIG, TERM, BIZ, MKT]) + r"|[\u4e00-\u9fff]?資料中心|人形|機器人?|先進|封裝|獨家|消息稱?|報[道導]|首席執行官|執行長|創始人|彭博社?|表示|公司|市場|預計|美國|中國|台灣|韓國|日本|川普|黃仁勳|全球|需求|價格|手機|分析師?|子公司|股票|智慧|大規模|億美元|萬億")
    for i, x in enumerate(items):
        s = re.sub(r"[^\u4e00-\u9fff]", " ", bad.sub(" ", x["t"]))
        for w in {s[a:a + n] for n in (3, 4) for a in range(len(s) - n + 1)}:
            if " " not in w and not re.search(r"[的了將與在是和年月以為]", w):
                cnt.setdefault(w, set()).add(i)
    for w in sorted((w for w, v in cnt.items() if len(v) >= 8), key=lambda w: (-len(cnt[w]), -len(w))):
        for i in cnt[w]:
            K[i].append("詞:" + w)
    size = {}
    for k in K.values():
        for w in set(k):
            size[w] = size.get(w, 0) + 1
    return [next((w for w in K[i] if size[w] >= 2), None) for i in range(len(items))]


def merge(items):
    """同一件事只留一則代表，其他收進 x['m']（最多 8 則）"""
    tp = topics(items)
    for x, k in zip(items, tp):
        x["_k"] = k
        x["_r"] = x.get("sc", 0) - (6 if re.search(CLICK, x["t"]) else 0) + (2 if 14 <= len(x["t"]) <= 42 else 0) - (2 if x.get("o") else 0) - (3 if "快訊" in x["t"] or "更新：" in x["t"] else 0)
    out = []
    for x in sorted(items, key=lambda x: (-x["_r"], -x["ts"])):
        g = grams(x["t"]); h = g - STOP
        for y in out:
            n, s = len(g & y["_g"]), len(h & y["_h"])
            if (x["_k"] and x["_k"] == y["_k"]) or n and (n / min(len(g), len(y["_g"])) >= .5 or s >= 5 and s / max(1, min(len(h), len(y["_h"]))) >= .34):
                y["_m"].append(x)
                for f in ("g", "k", "p"):
                    y[f] = y.get(f, []) + [v for v in x.get(f, []) if v not in y.get(f, [])]
                break
        else:
            x["_g"], x["_h"], x["_m"] = g, h, []
            out.append(x)
    for x in items:
        x.pop("_r", None)
    for x in out:
        m = sorted(x.pop("_m"), key=lambda z: -z["ts"])
        for f in ("_g", "_h"):
            x.pop(f)
        k = x.pop("_k"); x.pop("_x", None)
        if m:
            x["c"] = len(m) + 1
            x["m"] = [{"t": z["t"], "u": z["u"], "src": z.get("src", "富途")} for z in m[:8]]
            x["sc"] = x.get("sc", 0) + min(8, len(m))          # 很多家都報的排前面
            if k and not k.startswith("詞:"):
                x["tp"] = k
    return sorted(out, key=lambda x: -x["ts"])


# 對盤勢展望的影響：只看「會不會改變大家對後面的看法」，不看有幾家在報
LEAD = r"台積電|TSMC|輝達|NVIDIA|美光|海力士|三星|博通|AMD|超微|甲骨文|微軟|Google|Meta|亞馬遜|AWS|蘋果|OpenAI|ASML|英特爾|鴻海|聯發科|廣達|台達電|日月光"
GIANT = r"台積電|TSMC|輝達|NVIDIA|美光|海力士|博通|甲骨文|微軟|Google|Meta|亞馬遜|AWS|ASML|三星"
KEYP = r"DRAM|NAND|HBM|記憶體|晶圓代工|先進製程|先進封裝|CoWoS|載板|CCL|銅箔|玻纖|MLCC|光模組|AI ?晶片|GPU|伺服器"
IMPACT = [
    ("貨幣政策", 10, lambda t: re.search(r"央行|聯準會|\bFed\b|FOMC|日銀|日本央行", t) and re.search(r"升息|降息|半碼|[1１一]碼|按兵不動|鷹派|鴿派|縮表|利率決議|凍漲", t) or re.search(r"(CPI|PCE|PPI|非農|通膨).{0,12}(高於|低於|升|降|優於|意外)", t)),
    ("出口管制", 10, lambda t: re.search(r"出口管制|晶片.{0,2}(管制|法案|許可|授權)|稀土.{0,6}(管制|反制)|管制.{0,4}(升級|擴大|納|放寬)|黑名單|實體清單|封殺|禁令|禁售|制裁|豁免|暫停出貨|喊卡|關稅", t) and re.search(LEAD + r"|AI|晶片|半導體|台灣|台企|台廠|台積|製程|稀土", t)),
    ("需求展望", 10, lambda t: re.search(LEAD + r"|中國三大|中國科技大廠|雲端|CSP", t) and re.search(r"指引|財測|展望|(台積電|美光|輝達|海力士|三星|博通|甲骨文|微軟|廣達|鴻海).{0,6}示警|降溫|砍單|減量|降價|下修|上修|上調|下調|延期|延後|延誤|售罄|供不應求|供過於求|長約|資本支出|資本開支|供需", t)),
    ("價格供需", 8, lambda t: re.search(KEYP, t) and re.search(r"漲價|降價|跌價|缺貨|供不應求|供過於求|轉跌|轉漲|翻倍|合約價|均價|拉長|售罄|飆漲", t)),
    ("規範・換機", 8, lambda t: re.search(TERM2, t) and re.search(r"新規|規範|標準|強制|期限|提前.{0,6}20\d\d|淘汰|汰換|換機|上路|採購令", t)),
    ("龍頭財報", 7, lambda t: re.search(GIANT, t) and re.search(r"財報|財季|業績|營收|獲利|毛利|Q[1-4]", t)),
    ("重大投資", 6, lambda t: re.search(GIANT, t) and re.search(r"(晶圓廠|新廠|建廠|擴產|擴建|量產|入股|收購|併購)", t) and re.search(r"億|兆|奈米|HBM|量產|座", t)),
    ("龍頭事件", 6, lambda t: re.search(GIANT + r"|鴻海|鴻佰", t) and re.search(r"暴跌|重挫|腰斬|起訴|傳票|辭|復職|走私|外流|遭竊|內鬼|調查|聽證", t)),
    ("地緣政治", 6, lambda t: re.search(r"海峽|開戰|停火|遇襲|台海|軍演|川習|習近平|G20", t) and re.search(r"油|台|晶片|貿易|關稅|AI", t)),
    ("資金面", 6, lambda t: re.search(r"國安基金|斷頭|維持率|信用管制|流動性", t) and not re.search(r"房", t)),
]
WEAK = r"除權|除息|派股息|有戲|市[占佔]率|份額|排名|龍頭寶座|徵才|得獎|10-K|10-Q|前瞻|選舉|基準測試|股價仍|歸咎|臨近|潛在|午間|要聞|綜述|名單上|偶像|祕訣|成功|內幕|反擊|搬出|互槓|滅火|重申|房貸|購屋|投資人不敢|信心票|有趣|洞見|看漲|看跌|增持|減持|加碼買|空頭|受訪|盧秀燕|希拉蕊|塔塔|多倫多|兩極|搶人|差距|創始人|料將|登場|Siri|舊聞|獲得極大|取代輝達|大考|聚焦|讚台積|難擋|徵"
VIEW = r"陸行之|葉育碩|專家|分析師|分析：|機構|富國|大摩|小摩|高盛|花旗|美銀|摩根|美國銀行|里昂|Counterpoint|認為|或將|有望|可望|恐|傳聞|？"
RECAP = r"盤前|盤後|收盤|開盤|盤中|早盤|收紅|收黑|收漲|收跌|翻紅|連\d漲|漲逾|點\b|ADR"


def impact(x):
    """回傳（分數, 影響面）；0 分以下不會上榜"""
    t = x["t"]
    hit = sorted(((w, n) for n, w, f in IMPACT if f(t)), reverse=True)
    if not hit:
        return 0, ""
    s = hit[0][0] + sum(w for w, _ in hit[1:]) * .25
    s += min(x.get("c", 1), 10) * .5                       # 幾家在報只是小加分
    s += 2 if re.search(r"台灣|台企|台廠|台積電|鴻海|台股", t) else 0
    s += 1 if re.search(r"\d", t) else 0
    s += 2 if re.search(r"降溫|示警|下修|減量|砍單|下調|延期|逆風", t) else 0      # 看法轉弱的訊號不能漏
    if hit[0][1] == "貨幣政策":                             # 已經發生的決議＞事前猜測；台灣央行多加一點
        s += 3 if re.search(r"突襲|意外|預防性|宣布|壓軸|終止|拍板", t) else 0
        s += 2 if re.search(r"央行", t) and not re.search(r"歐|英|日本|日銀|韓|美國|聯準會", t) else 0
        s -= 5 if re.search(r"料|預期|預測|估|是否|登場|總裁|官員|需再", t) else 0
    s -= 9 if re.search(WEAK, t) else 0
    s -= 4 if re.search(VIEW, t) else 0
    s -= 15 if re.search(RECAP, t) and not re.search(r"示警|指引|升息|降息|管制", t) else 0
    s -= 5 if re.search(r"走私|內鬼|遭竊|聽證|復職", t) and not re.search(r"管制|黑名單|封殺|暫停|起訴", t) else 0
    s -= 5 if re.search(r"韓[元圓]", t) and not re.search(r"兆韓", t) else 0      # 韓國小供應商的小訂單
    return round(s, 1), hit[0][1]


EVENT = [r"日銀|日本央行|日本.*升息", r"黑名單|實體清單|封殺", r"晶背供電|出口管制台灣未獲", r"暫停出貨|停發|喊卡|暫停向中國", r"央行.*半碼|半碼.*央行", r"鴻佰|內鬼", r"聽證|作證", r"德州|得州.*(廠|奈米)"]


def top5(items, order=None):
    """今天最重要的 5 件事：對盤勢展望影響最大的。order＝AI 排好的 [(項目, 影響說明)]，沒有就用規則分數。不夠格就少放，不硬湊"""
    for x in items:
        for k in ("top", "im", "why"):
            x.pop(k, None)
    out = []
    if order:
        for x, w in order[:5]:
            out.append(x); x["top"], x["im"] = len(out), impact(x)[1]
            if w:
                x["why"] = w
        return out
    n = {}
    R = sorted(((impact(x), x) for x in items), key=lambda z: (-z[0][0], -z[1]["ts"]))
    for (s, k), x in R:
        if s < 6 or n.get(k, 0) >= 2:
            continue
        co = set(re.findall(LEAD, x["t"])); g = grams(x["t"]) - STOP
        ev = next((e for e in EVENT if re.search(e, x["t"])), None)
        if any(ev and re.search(ev, y["t"]) or k == y["im"] and co & set(re.findall(LEAD, y["t"])) or len(g & (grams(y["t"]) - STOP)) >= 3 or x.get("tp") and x.get("tp") == y.get("tp") for y in out):
            continue                                       # 同一件事、同一家公司的同一面向不重複
        n[k] = n.get(k, 0) + 1
        out.append(x); x["top"], x["im"] = len(out), k
        if len(out) == 5:
            break
    return out


def run(items, log=True, pick=True, story=()):
    F = Filter(); keep, cut = [], {}
    for x in items:
        x["t"] = F.norm(x["t"])
        w = F.focus(x["t"]) if x.get("f") else F.why(x["t"], x.get("src"), x.get("p"))
        if w and w.split("：")[0] in ("純政治", "跟台股無關", "評論猜測") and any(s["rx"].search(x["t"]) for s in story):
            w = None                              # 追蹤主線的新聞不當成無關消息擋掉（雜訊、喊盤照擋）
        if w:
            cut.setdefault(w.split("：")[0], []).append(x)
        else:
            keep.append(x)
    out = merge(keep)
    names = [n for n in F.tw if len(n) >= 3] + list(F.tw2)
    for x in out[:]:                              # 分不出類型、也對不到任何台股題材，又只有一家報導的：不收
        if not x.get("f") and kind(x["t"] + " " + x.get("tp", "")) == "其他產業" and not themes(x["t"]) and not x.get("c") and not any(n in x["t"] for n in names):
            out.remove(x); cut.setdefault("無題材", []).append(x)
    for x in out:
        x["z"] = themes(x["t"])
        x["y"] = kind(x["t"] + " " + x.get("tp", ""))
    if pick:
        top5(out)
    if log:
        print(f"篩選：{len(items)} 則 → 留 {len(keep)} 則 → 合併同一件事後 {len(out)} 則；擋掉 " + "、".join(f"{k} {len(v)}" for k, v in sorted(cut.items(), key=lambda z: -len(z[1]))), flush=True)
    return out, cut


if __name__ == "__main__":
    J = json.load(open(f"{R}/news/{sys.argv[1]}.json", encoding="utf-8"))
    out, cut = run(J["items"])
    for k, v in cut.items():
        print(f"\n## 擋掉・{k}"); [print("  ", x["t"][:70]) for x in v]
    print("\n## 留下")
    for k in ["財報・法說", "訂單・擴產", "價格・供需", "政策・管制", "行情・總經", "其他產業"]:
        L = [x for x in out if x["y"] == k]
        print(f"\n# {k} {len(L)}")
        [print("  ", f"[{x['c']}]" if x.get("c") else "   ", x["t"][:80], "|", x.get("src", "富途")) for x in L]
