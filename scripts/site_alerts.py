#!/usr/bin/env python3
"""容量與到期提醒：超過門檻或快到期時，在 repo 開一則 Issue（同標題只開一次），並寫 data/site-status.json 給事件日曆頁顯示。
門檻和到期日都在 data/reminders.json。"""
import datetime as dt, json, os, subprocess

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()
REPO = os.environ.get("GITHUB_REPOSITORY", "")


def gh(*a):
    r = subprocess.run(["gh", *a], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr.strip()[:200])
    return r.stdout


def due(cfg, mb, today):
    """回傳現在該提醒的 [(標題, 說明)]"""
    out = []
    hit = [x for x in cfg.get("repo_mb", []) if mb and mb >= x]
    if hit:
        out.append((f"網站容量已超過 {max(hit)} MB", f"目前約 {mb} MB，GitHub 建議上限是 1 GB（1000 MB）。請 Claude 把大檔改成舊年份封存，或清掉舊的修改紀錄。"))
    for x in cfg.get("items", []):
        d = dt.date.fromisoformat(x["d"])
        if d - dt.timedelta(days=x.get("before", 14)) <= today <= d + dt.timedelta(days=30):
            out.append((f"{x['t']}（{x['d']}）", x.get("how", "")))
    return out


def main():
    cfg = json.load(open(f"{R}/data/reminders.json", encoding="utf-8"))
    mb = None
    try:
        mb = round(int(gh("api", f"repos/{REPO}", "--jq", ".size")) / 1000)
        print(f"repo 約 {mb} MB")
    except Exception as e:
        print(f"[提醒] 讀不到容量：{e}")
    L = due(cfg, mb, TODAY)
    p = f"{R}/data/site-status.json"
    try:
        old = json.load(open(p, encoding="utf-8")).get("mb")
    except Exception:
        old = None
    json.dump({"mb": mb or old, "alerts": [t for t, _ in L]}, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    if not L:
        return print("沒有要提醒的事")
    have = {x["title"] for x in json.loads(gh("issue", "list", "-R", REPO, "--state", "all", "--limit", "500", "--json", "title"))}
    for t, b in L:
        if t in have:
            print(f"已提醒過：{t}")
        else:
            gh("issue", "create", "-R", REPO, "--title", t, "--body", b)
            print(f"已開提醒：{t}")


if __name__ == "__main__":
    main()
