/* 造訪統計：Cloudflare Web Analytics（2026-12-28）。數字在 dash.cloudflare.com 的 Web Analytics 看。
   不計算自己：用要排除的裝置開一次 index.html?count=0；要恢復就開 index.html?count=1。只記在那台裝置的瀏覽器。
   journal.html 存有 GitHub 權杖和交易紀錄，不要載入這個檔。 */
(function () {
  if (window.__stats || location.hostname !== "clarawonders.github.io" || /journal\.html$/.test(location.pathname)) return;
  window.__stats = 1;
  var m = /[?&]count=([01])(?:&|$)/.exec(location.search), off = false;
  try {
    if (m) m[1] === "0" ? localStorage.setItem("no-count", "1") : localStorage.removeItem("no-count");
    off = localStorage.getItem("no-count") === "1";
  } catch (e) { off = !!m && m[1] === "0"; }
  if (m) alert(off ? "這台裝置不會計入造訪統計" : "這台裝置會計入造訪統計");
  if (off) return;
  var s = document.createElement("script");
  s.type = "module";
  s.src = "https://static.cloudflareinsights.com/beacon.min.js";
  s.setAttribute("data-cf-beacon", '{"token": "fb1036e80b93456b8a4a89a47d123ab1"}');
  document.head.appendChild(s);
})();
