/* 亞股盤後的鎖。密碼在 Cloudflare Worker「twse-snap」的 Secret「PASS」，這裡沒有密碼。
   2026-12-29 起戰情室、聽主流停用，那個 Worker 只剩 /lock（檢查密碼），不再抓報價。
   密碼記在這台裝置的 localStorage「war-key」（名稱沿用舊的，已解鎖的裝置不用重輸）。要放在頁面第一個 <script>。 */
(function () {
  var K = "war-key", raw = window.fetch.bind(window), bad = false, mem = "";
  var key = function () { try { return localStorage.getItem(K) || ""; } catch (e) { return mem; } };
  var asia = /\/asia\.html$/.test(location.pathname), hide = null, need = /\/asia\.html$/.test(location.pathname);
  function check(k) {                                             /* true 可以看、false 密碼不對、null 連不上 */
    return raw("https://twse-snap.rainwords29.workers.dev/lock", { cache: "no-store", headers: k ? { "x-key": k } : {}, signal: AbortSignal.timeout(9000) })
      .then(function (r) { return r.json(); }).then(function (j) { return typeof j.ok === "boolean" ? j.ok : null; }).catch(function () { return null; });
  }
  function ask(msg) {
    if (!need || document.getElementById("gate")) return;
    if (!document.body) return document.addEventListener("DOMContentLoaded", function () { ask(msg); });
    var d = document.createElement("div"); d.id = "gate";
    d.innerHTML = '<style>#gate{position:fixed;inset:0;z-index:99999;display:grid;place-items:center;padding:20px;background:var(--bg,#eef1f8);color:var(--tx,#141a2e)}#gate form{width:min(340px,100%);display:grid;gap:12px;padding:24px;border:1px solid var(--ln,#dfe4f0);border-radius:20px;background:var(--pn,#fff);box-shadow:0 18px 44px -26px rgba(38,51,107,.5)}#gate b{font-size:20px}#gate input{font:inherit;font-size:16px;padding:10px 13px;border:1px solid var(--ln,#dfe4f0);border-radius:11px;background:var(--alt,#f3f5fb);color:inherit;width:100%;box-sizing:border-box}#gate button{font:inherit;font-size:16px;font-weight:700;padding:10px;border:0;border-radius:11px;background:#3350e0;color:#fff;cursor:pointer}#gate p{margin:0;font-size:14px;color:var(--mu,#5b6480);min-height:1.5em}#gate a{font-size:14px;color:var(--ac,#3b5bfd);text-align:center;text-decoration:none}</style>' +
      '<form><b>' + (asia ? "亞股盤後" : "戰情室") + '</b><input type="password" autocomplete="current-password" aria-label="密碼" placeholder="輸入密碼" required><button>進入</button><p role="status"></p><a href="index.html">回首頁</a></form>';
    document.body.appendChild(d); document.documentElement.style.overflow = "hidden";
    var i = d.querySelector("input"), p = d.querySelector("p"), b = d.querySelector("button"); p.textContent = msg || "輸入一次，這台裝置之後會記住"; i.focus();
    d.querySelector("form").onsubmit = function (e) {
      e.preventDefault(); var k = i.value.trim();
      if (/[^\x21-\x7e]/.test(k)) { p.textContent = "密碼只有英文、數字和符號，請確認輸入法"; return; }
      b.disabled = true; p.textContent = "確認中…";
      check(k).then(function (ok) {
        b.disabled = false;
        if (ok === null) { p.textContent = "暫時連不上，請再試一次"; return; }
        if (!ok) { p.textContent = "密碼不對"; i.select(); return; }
        try { localStorage.setItem(K, k); } catch (e) {} location.reload();
      });
    };
  }
  /* 還沒有密碼：確認完之前先不顯示內容，免得閃一下 */
  if (need && !key()) { hide = document.createElement("style"); hide.textContent = "body>*:not(#gate){visibility:hidden!important}"; document.head.appendChild(hide); }
  if (need) check(key()).then(function (ok) { if (ok !== false && !(asia && ok === null && !key())) { if (hide) hide.remove(); } else if (ok === null) return ask(""); if (ok === false && !bad) { bad = true; ask(key() ? "密碼已經換了，請輸入新的密碼" : ""); } });
})();
