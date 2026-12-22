/* 觀訊閣・頁面分組標籤（大盤方向／選股）。要調整分組只改這個檔。 */
(function () {
  var G = [
    { k: "mkt", t: "🧭 看大盤方向", p: [["live.html", "戰情室"], ["market.html", "大盤籌碼"], ["top-signal.html", "頭部警報"], ["highprice.html", "高價股"], ["sector.html", "族群指數"]] },
    { k: "pick", t: "🎯 選股", p: [["screen.html", "綜合選股"], ["stock.html", "股價創高"], ["top100.html", "前 100 名"], ["pattern.html", "型態篩選"], ["revenue.html", "月營收轉折"], ["chips.html", "個股總覽"], ["chiprank.html", "法人排行"]] }
  ];
  var cur = (location.pathname.split("/").pop() || "index.html").toLowerCase();
  var grp = null;
  G.forEach(function (g) { g.p.forEach(function (p) { if (p[0] === cur) grp = g; }); });
  var host = document.getElementById("gn");
  if (!host || !grp) return;
  if (!document.getElementById("gn-css")) {
    var st = document.createElement("style");
    st.id = "gn-css";
    st.textContent =
      ".gn{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;margin:4px 0 14px}" +
      ".gn .gt{font-size:12.5px;color:var(--mu);margin-right:2px;white-space:nowrap}" +
      ".gn .gs{font-size:12px;color:var(--mu);text-decoration:none;margin-left:auto;white-space:nowrap}" +
      ".gn .gs:hover{color:var(--ac)}" +
      ".gn a.gp{display:inline-block;padding:5px 13px;border-radius:999px;border:1px solid var(--ln);background:var(--pn);color:var(--tx);text-decoration:none;font-size:13.5px;white-space:nowrap}" +
      ".gn a.gp:hover{border-color:var(--ac)}" +
      ".gn a.gp.on{background:var(--ac);border-color:var(--ac);color:#fff;font-weight:700}" +
      "@media(max-width:560px){.gn{gap:6px}.gn .gt{width:100%}.gn a.gp{padding:4px 11px;font-size:13px}.gn .gs{display:none}}";
    document.head.appendChild(st);
  }
  var other = G.filter(function (g) { return g !== grp; })[0];
  var h = '<span class="gt">' + grp.t + "</span>";
  grp.p.forEach(function (p) {
    h += '<a class="gp' + (p[0] === cur ? ' on" aria-current="page' : "") + '" href="' + p[0] + '">' + p[1] + "</a>";
  });
  if (other) h += '<a class="gs" href="' + other.p[0][0] + '">切到 ' + other.t + " →</a>";
  host.className = "gn";
  host.innerHTML = h;
})();
