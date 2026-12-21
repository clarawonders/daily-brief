#!/usr/bin/env python3
"""日韓法人金流：韓國 KOSPI／KOSDAQ 當日外資、機構、個人淨買賣，存 data/jk-flow.json。
資料來源：先抓 Naver 財經「투자자별 매매동향」（不用登入）；抓不到且有設 KRX_ID／KRX_PW（GitHub Secrets）才改用 pykrx（KRX）。
放在 daily-trade.yml 的 digest.py 之前；需要先 pip install requests pykrx。
抓不到（休市、KRX 擋、套件壞掉）就不寫檔，digest.py 照常跑，首頁「金」那行會顯示尚未接上。
用法：python scripts/jk_flow.py [YYYY-MM-DD]（不給日期＝台北今天）"""
import json, os, sys, datetime as dt
from zoneinfo import ZoneInfo

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{R}/data/jk-flow.json"


def naver_flow(day, sosok, label):
    """Naver 財經 investorDealTrendDay：單位本來就是億韓元。欄位：날짜｜개인｜외국인｜기관계｜…"""
    import re, requests
    r = requests.get("https://finance.naver.com/sise/investorDealTrendDay.naver",
                     params={"bizdate": day.replace("-", ""), "sosok": sosok},
                     headers={"User-Agent": "Mozilla/5.0", "Referer": "https://finance.naver.com/"}, timeout=20)
    r.raise_for_status()
    r.encoding = "euc-kr"
    want = day[2:].replace("-", ".")                      # 2026-12-21 → 26.12.21
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", r.text, re.S):
        tds = [re.sub(r"<[^>]+>|\s|&nbsp;", "", x) for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(tds) >= 4 and tds[0] == want:
            p, f, i = (float(x.replace(",", "")) for x in tds[1:4])
            return {"f": round(f), "i": round(i), "p": round(p), "u": "億韓元", "lbl": label, "src": "Naver"}
    dates = re.findall(r"\d\d\.\d\d\.\d\d", r.text)[:3]
    print(f"[提醒] Naver {label} 找不到 {want} 這天（頁面最新：{dates or '沒有日期，可能被擋或改版'}）")
    return None


def krx_flow(day, market, label):
    """pykrx（KRX）：需要 KRX_ID／KRX_PW；金額換算成億韓元。"""
    from pykrx import stock
    ymd = day.replace("-", "")
    df = stock.get_market_trading_value_by_investor(ymd, ymd, market)
    if df is None or df.empty:
        return None
    col = "순매수" if "순매수" in df.columns else df.columns[-1]       # 淨買賣
    g = lambda k: float(df.loc[k, col]) if k in df.index else 0.0
    f, i, p = g("외국인"), g("기관합계"), g("개인")                    # 外資、機構合計、個人
    if not any((f, i, p)):
        return None
    return {"f": round(f / 1e8), "i": round(i / 1e8), "p": round(p / 1e8), "u": "億韓元", "lbl": label, "src": "KRX"}


def main():
    day = sys.argv[1] if len(sys.argv) > 1 else dt.datetime.now(ZoneInfo("Asia/Taipei")).date().isoformat()
    out = {"d": day}
    has_krx = bool(os.environ.get("KRX_ID") and os.environ.get("KRX_PW"))
    for key, sosok, mkt, lbl in (("kr", "01", "KOSPI", "KOSPI"), ("kq", "02", "KOSDAQ", "KOSDAQ")):
        v = None
        try:
            v = naver_flow(day, sosok, lbl)
        except Exception as e:
            print(f"[提醒] Naver {lbl} 抓取失敗：", e)
        if not v and has_krx:
            try:
                v = krx_flow(day, mkt, lbl)
            except Exception as e:
                print(f"[提醒] KRX {lbl} 抓取失敗：", e)
        if v:
            out[key] = v
    if len(out) == 1:
        print("日韓金流：", day, "沒有資料（休市或抓取失敗），不更新")
        return
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("日韓金流：", json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
