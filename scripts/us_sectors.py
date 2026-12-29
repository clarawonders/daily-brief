#!/usr/bin/env python3
"""美股強勢族群（2026-12-30，py：只看成交值前幾名會漏掉思科這種慢慢墊高的）→ data/us-sectors.json，盤前速覽 brief2.html 的「美股強勢族群」顯示。
名單是自己列的（G），不看成交值排名；純用收盤價算，不經過 AI。只存漲跌幅，不存股價。
規則：
  昨晚最強：族群裡上漲的要超過一半，依平均漲跌排前 3；都沒過半就不列，頁面寫「沒有族群過半上漲」
  連續走強：近 5 日平均也排在所有族群前 5，且是正的
  近 5 日最強：前 3 個族群（慢慢墊高的看這裡），一樣要過半上漲，免得一檔暴漲就上榜
  創一年新高：最後收盤 ≥ 前一年（至少 200 個交易日）所有收盤；用收盤價，不是盤中高點
  族群至少要有 3 檔抓得到才算；公司名對不上（代號換人）就不採用，紀錄裡會寫 [提醒]
對應台股：groups.json 的族群平均和成交最大三檔（前一個交易日收盤）。只是對照，不代表台股會跟。
輸出 {"at", "k": {速覽日期: {"d": 美股日期, "s": 昨晚最強, "w": 近 5 日最強, "h": 創新高, "hn": 創新高檔數, "n": 有抓到的檔數, "td": 台股日期}}}，留 30 天。
執行：news.yml（早上）；手動補跑用 us-sectors.yml。改名單只改 G，格式 名稱=代號=英文名片段。"""
import datetime as dt, json, os, re, sys, time
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(R); sys.path.insert(0, f"{R}/scripts")
OUT = "data/us-sectors.json"
G = [  # (族群, 對應台股族群（groups.json 的名稱，沒有就空白）, 個股)
    ("網通設備", "網通設備", "思科=CSCO=cisco Arista=ANET=arista Ciena=CIEN=ciena F5=FFIV=f5 Extreme=EXTR=extreme 諾基亞=NOK=nokia HPE=HPE=hewlett"),
    ("資安", "資安軟體／服務（含 PQC）", "CrowdStrike=CRWD=crowdstrike Palo_Alto=PANW=palo Fortinet=FTNT=fortinet Zscaler=ZS=zscaler Cloudflare=NET=cloudflare Okta=OKTA=okta SentinelOne=S=sentinel Rubrik=RBRK=rubrik"),
    ("光通訊", "光收發／光被動", "Lumentum=LITE=lumentum Coherent=COHR=coherent 康寧=GLW=corning Fabrinet=FN=fabrinet AAOI=AAOI=applied.opto Credo=CRDO=credo"),
    ("記憶體／儲存", "記憶體 IC／製造", "美光=MU=micron SanDisk=SNDK=sandisk 威騰=WDC=western.digital 希捷=STX=seagate"),
    ("AI 晶片", "IC 設計：ASIC／IP", "輝達=NVDA=nvidia 超微=AMD=advanced.micro 博通=AVGO=broadcom Marvell=MRVL=marvell Arm=ARM=arm"),
    ("半導體設備", "先進封裝設備", "應用材料=AMAT=applied.materials 科林研發=LRCX=lam 科磊=KLAC=kla 艾司摩爾=ASML=asml 泰瑞達=TER=teradyne Onto=ONTO=onto"),
    ("晶圓代工／封測", "晶圓代工", "台積電_ADR=TSM=taiwan.semi 英特爾=INTC=intel 格羅方德=GFS=globalfoundries 聯電_ADR=UMC=united.micro 日月光_ADR=ASX=ase Amkor=AMKR=amkor"),
    ("類比／功率半導體", "化合物半導體／磊晶", "德州儀器=TXN=texas ADI=ADI=analog 安森美=ON=on.semi|semiconductor 恩智浦=NXPI=nxp 微芯=MCHP=microchip MPS=MPWR=monolithic"),
    ("手機／射頻", "IC 設計：手機／網通／介面", "蘋果=AAPL=apple 高通=QCOM=qualcomm Skyworks=SWKS=skyworks Qorvo=QRVO=qorvo Cirrus=CRUS=cirrus"),
    ("AI 伺服器", "AI 伺服器代工", "戴爾=DELL=dell 美超微=SMCI=super.micro Celestica=CLS=celestica Jabil=JBL=jabil Flex=FLEX=flex"),
    ("電力設備／散熱", "重電／電力設備", "Vertiv=VRT=vertiv Eaton=ETN=eaton GE_Vernova=GEV=vernova nVent=NVT=nvent Hubbell=HUBB=hubbell Quanta=PWR=quanta"),
    ("核電／供電", "", "Constellation=CEG=constellation Vistra=VST=vistra Talen=TLN=talen Oklo=OKLO=oklo NuScale=SMR=nuscale Cameco=CCJ=cameco Bloom=BE=bloom"),
    ("太陽能", "太陽能", "First_Solar=FSLR=first.solar Enphase=ENPH=enphase Nextracker=NXT=next SolarEdge=SEDG=solaredge Sunrun=RUN=sunrun"),
    ("雲端巨頭", "AI 伺服器代工", "微軟=MSFT=microsoft Google=GOOGL=alphabet 亞馬遜=AMZN=amazon Meta=META=meta 甲骨文=ORCL=oracle"),
    ("AI 算力租賃", "AI 伺服器代工", "CoreWeave=CRWV=coreweave Nebius=NBIS=nebius IREN=IREN=iren Applied_Digital=APLD=applied.digital"),
    ("軟體", "", "Palantir=PLTR=palantir ServiceNow=NOW=servicenow Salesforce=CRM=salesforce Snowflake=SNOW=snowflake Datadog=DDOG=datadog Adobe=ADBE=adobe"),
    ("太空／衛星", "低軌衛星／太空", "SpaceX=SPCX=space Rocket_Lab=RKLB=rocket AST=ASTS=ast Planet=PL=planet Intuitive_Machines=LUNR=intuitive"),
    ("軍工／無人機", "軍工／無人機／航太", "AeroVironment=AVAV=aerovironment Kratos=KTOS=kratos 洛克希德馬丁=LMT=lockheed RTX=RTX=rtx 諾斯洛普=NOC=northrop"),
    ("機器人／自動化", "機器人／自動化", "特斯拉=TSLA=tesla 洛克威爾=ROK=rockwell Symbotic=SYM=symbotic 直覺手術=ISRG=intuitive Cognex=CGNX=cognex"),
    ("量子電腦", "資安軟體／服務（含 PQC）", "IonQ=IONQ=ionq Rigetti=RGTI=rigetti D-Wave=QBTS=d-wave QCI=QUBT=quantum"),
    ("連接器／被動元件", "連接器／線纜", "Amphenol=APH=amphenol TE=TEL=te.connect Vishay=VSH=vishay Littelfuse=LFUS=littelfuse"),
    ("汽車", "汽車零組件", "通用=GM=general.motors 福特=F=ford Rivian=RIVN=rivian Aptiv=APTV=aptiv"),
    ("航空", "航空", "達美=DAL=delta 聯合航空=UAL=united 美國航空=AAL=american 西南航空=LUV=southwest"),
    ("銀行", "金控", "摩根大通=JPM=morgan 高盛=GS=goldman 摩根士丹利=MS=morgan 美國銀行=BAC=bank.of.america"),
    ("製藥／生技", "新藥生技", "禮來=LLY=lilly 默克=MRK=merck Vertex=VRTX=vertex Amgen=AMGN=amgen Regeneron=REGN=regeneron"),
    ("鋼鐵", "鋼鐵", "Nucor=NUE=nucor Steel_Dynamics=STLD=steel Cliffs=CLF=cliffs"),
    ("銅礦", "電線電纜", "自由港=FCX=freeport 南方銅業=SCCO=southern Teck=TECK=teck Ero=ERO=ero"),
]
GS = [(g, t, [(a.replace("_", " "), b, c) for a, b, c in (x.split("=") for x in s.split())]) for g, t, s in G]


def series(sym):
    """[收盤…], 最後日期, 公司名；失敗回傳原因"""
    import requests
    err = ""
    for k in range(3):
        try:
            r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}", params={"range": "1y", "interval": "1d"}, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
            if r.status_code == 404:
                return "查無代號"
            r.raise_for_status()
            return parse(r.json()["chart"]["result"][0], time.time())
        except Exception as e:
            err = f"{type(e).__name__} {str(e)[:60]}"; time.sleep(1.5 * (k + 1))
    return err


def parse(x, now):
    m = x["meta"]; off = m.get("gmtoffset", 0); day = lambda t: dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date().isoformat()
    b = {day(t): c for t, c in zip(x.get("timestamp") or [], x["indicators"]["quote"][0]["close"]) if c}
    end = (((m.get("currentTradingPeriod") or {}).get("regular")) or {}).get("end")
    if end and now < end + 600:                       # 還沒收盤的那天不用
        b.pop(day(end), None)
    d = sorted(b)
    return ([b[k] for k in d], d[-1], m.get("longName") or m.get("shortName") or "") if len(d) > 5 else "日線不夠"


def calc(P, mkt=None):
    """P：{代號: (收盤…, 日期, 名稱)} → 一天的結果"""
    last = max((v[1] for v in P.values()), default=None)
    P = {k: v for k, v in P.items() if v[1] == last}          # 停牌、資料沒更新的不算
    pc = lambda c, n: round((c[-1] / c[-1 - n] - 1) * 100, 2)
    X = []
    for g, t, L in GS:
        a = [(n, pc(P[s][0], 1), pc(P[s][0], 5)) for n, s, _ in L if s in P]
        if len(a) >= 3:
            X.append({"g": g, "t": t, "p": round(sum(x[1] for x in a) / len(a), 2), "w": round(sum(x[2] for x in a) / len(a), 2), "u": sum(x[1] > 0 for x in a), "wu": sum(x[2] > 0 for x in a), "n": len(a), "a": sorted(a, key=lambda x: -x[1])})
    W = sorted((x for x in X if x["wu"] * 2 > x["n"]), key=lambda x: -x["w"]); top5 = {x["g"] for x in W[:5] if x["w"] > 0}; S = []
    for x in sorted((x for x in X if x["u"] * 2 > x["n"] and x["p"] > 0), key=lambda x: -x["p"])[:3]:
        tp, ts = mkt.grp(x["t"]) if mkt and x["t"] else (None, [])
        S.append({"g": x["g"], "p": x["p"], "u": x["u"], "n": x["n"], "k": int(x["g"] in top5), "s": [[n, p] for n, p, _ in x["a"][:3]], "t": re.split(r"（", x["t"])[0], "tp": tp, "ts": ts})
    H, seen = [], set()
    for g, _, L in GS:
        for n, s, _ in L:
            c = P[s][0] if s in P else []
            if s not in seen and len(c) > 200 and c[-1] >= max(c[:-1]):
                seen.add(s); H.append([n, g, pc(c, 1), pc(c, 5)])
    H.sort(key=lambda x: -x[3])
    return {"d": last, "s": S, "w": [[x["g"], x["w"]] for x in W[:3] if x["w"] > 0], "h": H[:30], "hn": len(H), "n": len(P), "td": mkt.d if mkt else ""}


def main(series=series):
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))); day = f"{now:%Y-%m-%d}"
    A = {s: (n, w) for _, _, L in GS for n, s, w in L}; P, bad, t0 = {}, [], time.time()
    for i, (s, (n, w)) in enumerate(A.items(), 1):
        x = series(s)
        if isinstance(x, str):
            bad.append(f"{n} {s}：{x}")
        elif x[2] and not re.search(w, x[2], re.I):
            bad.append(f"{n} {s}：名稱是 {x[2]}，不採用")
        else:
            P[s] = x
        if i % 10 == 0 or i == len(A):
            print(f"[{i}/{len(A)}] {'█' * (i * 20 // len(A)):<20} {i * 100 // len(A):3}%　約剩 {(time.time() - t0) / i * (len(A) - i):.0f} 秒", flush=True)
        time.sleep(.3 if series is globals()["series"] else 0)
    for b in bad:
        print("  [提醒]", b, flush=True)
    if len(P) < len(A) * .6:
        sys.exit(f"[錯誤] 只抓到 {len(P)}／{len(A)} 檔，不更新")
    import brief_v2 as V
    D = calc(P, V.Mkt())
    try:
        K = json.load(open(OUT, encoding="utf-8"))["k"]
    except Exception:
        K = {}
    K[day] = D; K = {k: K[k] for k in sorted(K)[-30:]}
    json.dump({"at": f"{now:%Y-%m-%d %H:%M}", "k": K}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"美股 {D['d']}：" + "、".join(f"{x['g']} {x['p']:+.1f}%" for x in D["s"]) + f"；創一年新高 {D['hn']} 檔；抓到 {len(P)}／{len(A)}", flush=True)


if __name__ == "__main__":
    main()
