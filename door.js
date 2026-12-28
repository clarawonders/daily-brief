/* 藏起戰情室、亞股盤後、型態篩選的入口（2026-12-28 py 要求）。只有解鎖過的裝置看得到：
   戰情室、聽主流、亞股盤後（含首頁那張卡片）看 localStorage「war-key」（gate.js 存的），型態篩選看「pat-pw」。
   index.html?me=1＝這台裝置三個入口都顯示；?me=0＝取消。這只是不讓人看到入口，真正的鎖是各頁的密碼。
   從手機桌面捷徑打開時沒有網址列，改成在首頁連點標題「藏金閣」5 下，效果同 ?me=1；再連點 5 下取消。
   切換列在 gnav.js 用同一套條件。要放在 <head> 或內容之前，畫面才不會閃一下。 */
(function () {
  var g = function (k) { try { return localStorage.getItem(k) || ""; } catch (e) { return ""; } }, m = /[?&]me=([01])(?:&|$)/.exec(location.search);
  if (m) { try { m[1] === "1" ? localStorage.setItem("door", "1") : localStorage.removeItem("door"); } catch (e) {} history.replaceState(null, "", location.pathname + location.hash); }
  var all = g("door") === "1", W = all || !!g("war-key"), P = all || !!g("pat-pw"), no = [];
  if (!W) no.push('a[href^="live.html"]', 'a[href^="listen.html"]', 'a[href^="asia.html"]', '#jkc', '[data-door=w]');
  if (!P) no.push('a[href^="pattern.html"]', '[data-door=p]');
  var word = [!W && "戰情室|聽主流|亞股", !P && "型態篩選|核心策略|題材雷達|週線大底|均線糾結"].filter(Boolean).join("|");
  /* 更新紀錄：提到藏起來那頁的項目不列；首頁那句話也換成還看得到的第一項 */
  window.DOOR = { w: W, log: function (L) {
    if (!word) return L;
    var R = new RegExp(word), U = /^(live|listen|asia|pattern)\.html/, bad = function (i) { return R.test(i[1]) || (i[2] && U.test(i[2]) && (/^p/.test(i[2]) ? !P : !W)); };
    return L.map(function (x) { var it = x.it.filter(function (i) { return !bad(i); }); return Object.assign({}, x, { it: it, top: R.test(x.top || "") && it[0] ? it[0][1] : x.top }); }).filter(function (x) { return x.it.length; });
  } };
  document.addEventListener("DOMContentLoaded", function () {
    var t = document.getElementById("t1"), n = 0, last = 0; if (!t) return;
    t.style.cssText += ";touch-action:manipulation;-webkit-user-select:none;user-select:none";
    t.addEventListener("click", function () {
      var now = Date.now(); n = now - last < 900 ? n + 1 : 1; last = now; if (n < 5) return; n = 0;
      try { g("door") === "1" ? localStorage.removeItem("door") : localStorage.setItem("door", "1"); } catch (e) {} location.reload();
    });
  });
  if (!no.length) return;
  var s = document.createElement("style");
  s.textContent = no.join(",") + "{display:none!important}" + (!W && !P ? "@media(min-width:861px){.xnav.nv2{grid-template-columns:repeat(3,minmax(0,1fr))!important}}" : "");
  (document.head || document.documentElement).appendChild(s);
  /* 簡易版的疫情那行留著看，只是不連過去 */
  if (!W) document.addEventListener("DOMContentLoaded", function () { var e = document.getElementById("ep"); if (e) e.removeAttribute("href"); });
})();
