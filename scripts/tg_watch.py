#!/usr/bin/env python3
"""盤中 Telegram 通知：在 GitHub Actions 裡用瀏覽器打開戰情室，讀它的當日紀錄（window.LVLOG，和鈴鐺同一份），有新的就送出。
只送四種：大盤翻多／翻空警報、觀察族群點火、族群急拉、疫情消息（媒體標題每 5 分鐘、疾管署和 WHO 每 30 分鐘，規則在 epi_watch.py）。只陳述事實，不含建議。
每個交易日早上由排程提早啟動，等到 9 點開始，13:32 結束；休市自動結束。

Secrets：TG_TOKEN（@BotFather 給的）、TG_CHAT_ID。密鑰和訊息內容都不印在紀錄裡（公開 repo 的紀錄誰都看得到）。
TG_MODE=test：只送一則測試訊息。還沒有 TG_CHAT_ID 時，會把 chat ID 回覆給最近傳訊息給機器人的人。
"""
import datetime as dt, json, os, sys, time, urllib.request, urllib.error

TOKEN = os.environ.get("TG_TOKEN", "").strip()
CHAT = os.environ.get("TG_CHAT_ID", "").strip()
MODE = os.environ.get("TG_MODE", "watch")
URL = os.environ.get("LIVE_PAGE", "https://clarawonders.github.io/daily-brief/live.html")
KEEP = ("al", "g:", "jr:")
TZ = dt.timezone(dt.timedelta(hours=8))
now = lambda: dt.datetime.now(TZ)
hm = lambda: now().hour * 60 + now().minute
say = lambda *a: print(now().strftime("%H:%M:%S"), *a, flush=True)


def api(method, **kw):
    """呼叫 Telegram；錯誤只印代碼，不印網址（網址裡有 token）"""
    req = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/{method}", json.dumps(kw).encode(), {"Content-Type": "application/json"})
    for k in range(4):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r).get("result")
        except urllib.error.HTTPError as e:
            say(f"Telegram 回應錯誤 {e.code}（{method}）")
            if e.code in (400, 401, 403, 404):
                return None
        except Exception as e:
            say(f"Telegram 連線失敗（{type(e).__name__}）")
        time.sleep(3 * (k + 1))
    return None


def send(text, quiet=False):
    ok = api("sendMessage", chat_id=CHAT, text=text, disable_notification=quiet, disable_web_page_preview=True)
    say("已送出一則" if ok else "送出失敗")
    return bool(ok)


def test():
    if CHAT:
        sys.exit(0 if send("戰情室通知測試成功 ✅\n盤中會通知：大盤翻多／翻空警報、觀察族群點火、族群急拉。") else "送不出去：請檢查 TG_TOKEN、TG_CHAT_ID，並確認你已經先傳過訊息給機器人")
    up = api("getUpdates") or []
    ids = {u["message"]["chat"]["id"] for u in up if u.get("message", {}).get("chat", {}).get("type") == "private"}
    if not ids:
        sys.exit("機器人還沒收到任何訊息：先在 Telegram 傳一句話給你的機器人，再跑一次（token 錯誤也會這樣）")
    for i in ids:
        api("sendMessage", chat_id=i, text=f"你的 chat ID 是：\n{i}\n請把它存成 GitHub Secret「TG_CHAT_ID」。")
    say("已經把 chat ID 回覆在 Telegram 裡")


SITE = URL.rsplit("/", 1)[0]
EPI = {"t": 0.0, "t2": 0.0, "sent": set(), "known": None, "raw": [], "base": {}}
EPLV = {1: "只是消息，還沒升級", 2: "疫情升溫", 3: "疫情擴散"}


def epi_load():
    """今天早上的官方名單：known＝已經有的病名，base＝各自的官方等級（媒體先報、官方還沒發布的不算），raw＝最近 14 天的公告"""
    if EPI["known"] is not None:
        return
    try:
        with urllib.request.urlopen(SITE + "/news/epi.json", timeout=20) as r:
            j = json.load(r)
        A = j.get("a", [])
        EPI["known"], EPI["raw"] = {z["n"] for z in A}, j.get("raw", [])
        EPI["base"] = {z["n"]: z["lv"] for z in A if not any("媒體先報" in w for w in z.get("why", []))}
    except Exception:
        EPI["known"], EPI["base"] = set(), None             # 讀不到就拿第一次查到的當底


def epi_official(tick=time.time):
    """每 30 分鐘查疾管署、WHO：等級比早上高才送，已經在名單裡的病也算。查不到就跳過，下次再查"""
    if tick() - EPI["t2"] < 1790:
        return
    EPI["t2"] = tick()
    try:
        import epi_watch as E
        epi_load()
        items, ok = E.official(EPI["raw"], int(tick()), tries=1)
        say(f"疾管署 {ok['cdc']} 則、WHO {ok['who']} 則")
        if not ok["cdc"] and not ok["who"]:
            return
        A = E.judge(items, int(tick()))
        if EPI["base"] is None:
            EPI["base"] = {z["n"]: 1 for z in A}
        for z in E.risen(A, EPI["base"]):
            was = EPI["base"].get(z["n"], 0)
            f = lambda i: dt.datetime.fromtimestamp(i["ts"], TZ).strftime("%m/%d %H:%M")
            j, i = z["j"], z["i"][0]
            t = [f"🦠 {'官方疫情升級' if was else '官方新疫情消息'}：{z['n']}（{EPLV[z['lv']]}）"]
            if z["why"]:
                t.append("依據：" + "、".join(z["why"]))
            if j["dn"] and z["lv"] < 2:                      # 升級後不列：那些多半是較早公告裡的說法
                t.append("往虛驚：" + "、".join(j["dn"]))
            up = [x for x in j["up"] if x not in z["why"]]
            if up:
                t.append("要留意：" + "、".join(up))
            if send("\n".join(t + [f"{f(i)} {i['src']}：{i['t']}", i["u"]])):
                EPI["base"][z["n"]] = z["lv"]
                EPI["known"].add(z["n"])
    except Exception as e:
        say(f"官方疫情查詢失敗（{type(e).__name__}）")


def epi_scan(tick=time.time):
    epi_official(tick)
    epi_early(tick)


def epi_early(tick=time.time):
    """疫情早期消息：每種病一天最多送一次；早上官方名單已經有的不再送。出錯就算了，不影響其他通知"""
    if tick() - EPI["t"] < 290:
        return
    EPI["t"] = tick()
    try:
        import epi_watch
        epi_load()
        for name, L in epi_watch.early(epi_watch.headlines()).items():
            if name in EPI["sent"] or name in EPI["known"]:
                continue
            f = lambda z: dt.datetime.fromtimestamp(z["ts"], TZ).strftime("%m/%d %H:%M")
            if send(f"🦠 疫情早期消息：{name}（媒體先報，疾管署還沒發布）\n" + "\n".join(f"{f(z)} {z['src']}：{z['t']}\n{z['u']}" for z in L[:3])):
                EPI["sent"].add(name)
    except Exception as e:
        say(f"疫情消息掃描失敗（{type(e).__name__}）")


pc = lambda v: "—" if v is None else f"{v:+.1f}%"


def text(L, new, late):
    A = {a["k"]: a for a in L["A"]}
    out = ["（啟動較晚，補送先前的紀錄）"] if late else []
    for e in sorted(new, key=lambda e: (e["t"], e["n"])):
        if e["k"].startswith("al"):
            out.append(f"{'🔴' if e['s'] > 0 else '🟢'} {e['t']} {e['x']}")
        elif e["k"].startswith("jr:"):
            out.append(f"⚡ {e['t']} {e['x']}")
        else:
            out.append(f"🔥 {e['t']} {e['x']}")
            a = A.get(e["k"][2:])
            if a and a.get("c"):
                c = a["c"]
                out.append(f"　族群 {pc(c['r'])}，比全市場中位數 {pc(c['x'])}，{round(c['w'] * 100)}% 成員贏" + (f"，前 10 日點火 {a['fd']} 次" if a["fd"] else ""))
    out.append(f"加權 {pc(L['tw'])}　櫃買 {pc(L['otc'])}（{L['t'][:5]}）")
    return "\n".join(out)


def watch(clock=hm, nap=time.sleep, chrome=None, hook=None):
    from playwright.sync_api import sync_playwright
    if clock() > 13 * 60 + 30:
        say("已經收盤，不監看")
        return
    while clock() < 8 * 60 + 59:
        left = 8 * 60 + 59 - clock()
        say(f"等開盤，還有 {left} 分鐘")
        epi_scan()
        nap(min(left, 5) * 60)
    with sync_playwright() as p:
        b = p.chromium.launch(**(chrome or {"channel": "chrome"}))
        c = b.new_context(viewport={"width": 1600, "height": 900}, service_workers="block", timezone_id="Asia/Taipei", locale="zh-TW")
        if os.environ.get("WAR_PASS", "").strip():           # 戰情室上鎖後，先放好密碼（gate.js 會讀）；只放在自己的網站
            c.add_init_script("if(location.hostname===%s)try{localStorage.setItem('war-key',%s)}catch(e){}" % (json.dumps(SITE.split("/")[2]), json.dumps(os.environ["WAR_PASS"].strip())))
        g = c.new_page()
        if hook:
            hook(g)

        def load():
            for k in range(5):
                try:
                    g.goto(URL, wait_until="domcontentloaded", timeout=60000)
                    return True
                except Exception as e:
                    say(f"打開戰情室失敗（{type(e).__name__}），第 {k + 1} 次")
                    nap(15)
            return False
        load()
        sent, hello, first, stale, wait = set(), False, True, 0, 0
        today = now().strftime("%Y%m%d")
        while clock() <= 13 * 60 + 32:
            nap(30)
            epi_scan()
            try:
                L = g.evaluate("()=>window.LVLOG?{...window.LVLOG,age:Date.now()-window.LVLOG.at}:null")
            except Exception as e:
                L = None
                say(f"讀取失敗（{type(e).__name__}）")
            live = L and L["qd"] == today and not L["nx"]
            if not L or L["age"] > 5 * 60e3 or (not live and clock() >= 9 * 60 + 5):
                stale += 1
                if not live and L and clock() >= 9 * 60 + 25 and L["qd"] and L["qd"] != today:
                    say("報價日期不是今天，當作休市，結束")
                    break
                if stale % 10 == 0:                    # 約 5 分鐘沒更新就重新打開頁面
                    say("資料沒更新，重新打開頁面")
                    load()
                if not live:
                    continue
            else:
                stale = 0
            if not live:
                continue
            if first and clock() >= 9 * 60 + 20 and L.get("df", 0) < (clock() - 9 * 60) / 5 * .6 and wait < 12:
                wait += 1                              # 晚啟動：等盤中紀錄載完，時間才不會標錯（最多等 6 分鐘）
                continue
            if not hello:
                hello = True
                send("開始監看 👀 今天的觀察族群：\n" + "、".join(a["nm"] for a in L["A"]), quiet=True)
            new = [e for e in L["E"] if e["k"].startswith(KEEP) and e["k"] not in sent]
            if new and send(text(L, new, first and clock() >= 9 * 60 + 20)):
                sent |= {e["k"] for e in new}
            first = False
            if clock() % 30 == 0:
                say(f"監看中，已送 {len(sent)} 件")
                nap(31)
        say(f"結束，今天共送 {len(sent)} 件")
        b.close()


if __name__ == "__main__":
    if MODE != "test" and not (TOKEN and CHAT):
        say("還沒設定 TG_TOKEN／TG_CHAT_ID，今天不監看")      # 排程不算失敗，免得每天收到錯誤信
        sys.exit(0)
    if not TOKEN:
        sys.exit("沒有 TG_TOKEN：請先到 repo 的 Settings → Secrets and variables → Actions 新增")
    if MODE == "test":
        test()
    else:
        watch()
