/* 藏金閣：守夜鴞（頭部警報頁）。只照頁面上已經算好的狀態睜眼，不另外判斷、不寫看法、不透露規則。
   全睜＝真警報（#s 的 l4／l5），或轉弱確認中（#mb）；半睜＝注意、警戒（l2／l3），或近 40 個交易日亮過真警報（#m4）；其他閉眼。選圖上哪一天，眼睛就照那一天。
   圖：owl-shut.webp、owl-open.webp（同一構圖，只有眼睛不同）。 */
(function () {
  var s = document.getElementById("s"); if (!s) return;
  var h = s.parentNode, st = document.createElement("style"), o = document.createElement("div");
  st.textContent =
    ".hd.wo{align-items:center;gap:6px 14px}.hd.wo .big{flex:1 1 0;min-width:0}.hd.wo .why{flex:0 0 100%;order:3}" +
    "#owl{position:relative;flex:none;width:104px;height:104px;border-radius:14px;overflow:hidden;background:#0b0d16;box-shadow:0 0 0 1px rgba(185,138,62,.75)}" +
    "#owl img{position:absolute;inset:0;width:100%;height:100%;display:block}#owl .op{clip-path:inset(42% 0 58% 0);transition:clip-path .45s ease-in-out}" +
    "#owl.hf .op{clip-path:inset(32.500% 0 58% 0)}#owl.on .op{clip-path:inset(22% 0 50% 0)}#owl.on{box-shadow:0 0 0 1px #e0ad55,0 0 16px rgba(224,160,60,.55)}" +
    "@media(prefers-reduced-motion:reduce){#owl .op{transition:none}}";
  document.head.appendChild(st);
  o.id = "owl"; o.setAttribute("role", "img"); o.innerHTML = '<img src="owl-shut.webp" alt="" width="320" height="320"><img class="op" src="owl-open.webp" alt="" width="320" height="320">';
  h.classList.add("wo"); s.after(o);
  function lit(i) { var e = document.getElementById(i); return !!e && /\bmemo\b/.test(e.className) && !/\bno\b/.test(e.className) }
  function set() {
    var m = /\bl(\d)\b/.exec(s.className), l = m ? +m[1] : 0, c = l > 3 || lit("mb") ? "on" : l > 1 || lit("m4") ? "hf" : "";
    if (o.className !== c) o.className = c;
    o.setAttribute("aria-label", c === "on" ? "守夜鴞：睜眼，警報亮起或轉弱確認中" : c ? "守夜鴞：半睜眼，需要注意，或近期亮過警報" : "守夜鴞：閉眼，沒有警報");
    o.title = o.getAttribute("aria-label");
  }
  /* 資料超過 3 個工作天沒更新：直接寫出來，免得閉著眼被當成沒事 */
  var D = (window.TS || {}).d, L = D && D[D.length - 1];
  if (L) {
    var n = new Date(Date.now() + 288e5), q = new Date(L + "T00:00:00Z"), z = 0;
    while (q.setUTCDate(q.getUTCDate() + 1) <= n) if (q.getUTCDay() % 6) z++;
    if (z > 3) { var p = document.createElement("p"); p.className = "memo"; p.textContent = "資料停在 " + L.replace(/-/g, "/") + "，之後還沒更新，先不要當成沒有警報（連續假期除外）"; h.after(p); }
  }
  set(); ["s", "m4", "mb"].forEach(function (i) { var e = document.getElementById(i); if (e) new MutationObserver(set).observe(e, { attributes: true, attributeFilter: ["class"] }) });
})();
