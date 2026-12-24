/* 藏金閣：守夜鴞（頭部警報頁）。只照頁面上已經算好的狀態睜眼，不另外判斷、不寫看法、不透露規則。
   讀 #s 的 class：l0／l1／沒資料＝閉眼，l2／l3（注意、警戒）＝半睜，l4／l5（真警報）＝全睜。選圖上哪一天，眼睛就照那一天。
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
  function set() {
    var m = /\bl(\d)\b/.exec(s.className), l = m ? +m[1] : 0, c = l > 3 ? "on" : l > 1 ? "hf" : "";
    if (o.className !== c) o.className = c;
    o.setAttribute("aria-label", c === "on" ? "守夜鴞：睜眼，警報亮起" : c ? "守夜鴞：半睜眼，需要注意" : "守夜鴞：閉眼，沒有警報");
    o.title = o.getAttribute("aria-label");
  }
  set(); new MutationObserver(set).observe(s, { attributes: true, attributeFilter: ["class"] });
})();
