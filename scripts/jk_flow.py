#!/usr/bin/env python3
"""日韓法人金流：韓國 KOSPI／KOSDAQ 當日外資、機構、個人淨買賣（pykrx，資料來源 KRX），存 data/jk-flow.json。
放在 daily-trade.yml 的 digest.py 之前；需要先 pip install pykrx。
抓不到（休市、KRX 擋、套件壞掉）就不寫檔，digest.py 照常跑，首頁「金」那行會顯示尚未接上。
用法：python scripts/jk_flow.py [YYYY-MM-DD]（不給日期＝台北今天）"""
import json, os, sys, datetime as dt
from zoneinfo import ZoneInfo

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{R}/data/jk-flow.json"


def kr_flow(day, market, label):
    """回傳 {f 外資, i 機構, p 個人, u 單位, lbl}，金額換算成億韓元。"""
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
    return {"f": round(f / 1e8), "i": round(i / 1e8), "p": round(p / 1e8), "u": "億韓元", "lbl": label}


def main():
    day = sys.argv[1] if len(sys.argv) > 1 else dt.datetime.now(ZoneInfo("Asia/Taipei")).date().isoformat()
    out = {"d": day}
    for key, mkt, lbl in (("kr", "KOSPI", "KOSPI"), ("kq", "KOSDAQ", "KOSDAQ")):
        try:
            v = kr_flow(day, mkt, lbl)
            if v:
                out[key] = v
        except Exception as e:
            print(f"[提醒] {lbl} 法人金流抓取失敗：", e)
    if len(out) == 1:
        print("日韓金流：", day, "沒有資料（休市或抓取失敗），不更新")
        return
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("日韓金流：", json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
