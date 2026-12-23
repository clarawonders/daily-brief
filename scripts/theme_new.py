#!/usr/bin/env python3
"""「新題材」判定，給型態篩選（top100.py）和篩選紀錄（pattern_log.py）共用。
一個概念股同時符合兩點，就算新題材：
  ・近 20 個交易日亮過 ★ 主流或 △ 轉強觀察（sector-marks.js，和族群指數頁同一套；△ 從 2025/11 底才有）
  ・族群自己近 240 日還沒從低點漲到 2.5 倍（漲過的是舊題材再亮，回測大跌機率明顯較高，不算）
回測（2022/3～2026/12，之後 20 日）：均線型態 221 筆，平均比加權 +5.3%、跌逾 15% 的 3%；低基期 124 筆，+0.2%、12%。
概念股名單是現在整理的，成績會偏高。"""
import json, os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOOK, CAP = 20, 2.5


class Themes:
    def __init__(self, D, C):
        """D、C＝longpx.load() 的日期和收盤價；要判定的日子之前至少要有 240 天"""
        G = json.load(open(f"{R}/groups.json", encoding="utf-8"))["themes"]
        s = open(f"{R}/sector-marks.js", encoding="utf-8").read(); S = json.loads(s[s.index("{"):s.rindex("}") + 1])
        self.D, self.d, self.S, self.i, self.by, self.lv, self._m = D, S["d"], S, {d: i for i, d in enumerate(S["dates"])}, {}, {}, {}
        for g, cs in G.items():
            cs = [c for c in cs if c in C]
            if len(cs) < 3 or g not in S["g"]: continue
            v = [100.0]
            for t in range(1, len(D)):
                r = [C[c][t] / C[c][t - 1] - 1 for c in cs if C[c][t] and C[c][t - 1]]
                r = [x for x in r if abs(x) <= .106]                       # 超過漲跌停的是除權息、減資，不計
                v.append(v[-1] * (1 + (sum(r) / len(r) if r else 0)))
            self.lv[g] = v
            for c in cs: self.by.setdefault(c, []).append(g)

    def mult(self, g, t):
        """近 240 日曾從低點漲到幾倍"""
        if (g, t) not in self._m:
            w = self.lv[g][max(0, t - 239):t + 1]; lo, m = w[0], 1
            for x in w: lo = min(lo, x); m = max(m, x / lo)
            self._m[g, t] = m
        return self._m[g, t]

    def lit(self, g, t):
        """近 20 日亮過什麼：★、△ 或 None"""
        i = self.i.get(self.D[t])
        if i is None: return None
        if any(x in "23" for x in self.S["g"][g][max(0, i - LOOK + 1):i + 1]): return "★"
        j = i - self.S["w0"]
        return "△" if j >= 0 and "1" in self.S["w"].get(g, "")[max(0, j - LOOK + 1):j + 1] else None

    def new(self, c, t):
        """這檔股票在第 t 天屬於哪個新題材：[族群, ★或△]；不是就回傳 None。★ 優先"""
        L = [[g, k] for g in self.by.get(c, []) if (k := self.lit(g, t)) and self.mult(g, t) < CAP]
        return min(L, key=lambda x: "★△".index(x[1])) if L else None
