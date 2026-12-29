/* 亞股資料解密（2026-12-29）。digest/日期.json、home-digest.js 裡的亞股只有密文 jkx（scripts/seal.py 產生），用和型態篩選同一組密碼解開，
   記在這台裝置的 localStorage「pat-pw」。已經解鎖過型態篩選的裝置不用再輸入。index.html、brief2.html、asia.html 共用。
   JKX.open(H)：解得開就把明文放進 H.jk，一律回傳 H。JKX.ask(H, 完成後要做的事)：在 #jkc 顯示密碼框（asia.html 用）。 */
(function () {
  var u = function (s) { return Uint8Array.from(atob(s), function (c) { return c.charCodeAt(0); }); };
  var saved = function () { try { return localStorage.getItem("pat-pw") || ""; } catch (e) { return ""; } };
  async function dec(X, pw) {
    var S = crypto.subtle, km = await S.importKey("raw", new TextEncoder().encode(pw), "PBKDF2", false, ["deriveKey"]);
    var key = await S.deriveKey({ name: "PBKDF2", salt: u(X.s), iterations: X.n, hash: "SHA-256" }, km, { name: "AES-GCM", length: 256 }, false, ["decrypt"]);
    var x = await S.decrypt({ name: "AES-GCM", iv: u(X.i) }, key, u(X.c));
    return new Response(new Blob([x]).stream().pipeThrough(new DecompressionStream("gzip"))).json();
  }
  window.JKX = {
    open: async function (H) {
      var pw = saved();
      if (H && !H.jk && H.jkx && pw) try { H.jk = await dec(H.jkx, pw); } catch (e) {}
      return H;
    },
    ask: function (H, done) {
      var box = document.getElementById("jkc"); box.hidden = false;
      box.innerHTML = '<form style="display:grid;gap:12px;width:min(340px,100%);margin:28px auto;padding:24px;border:1px solid var(--ln);border-radius:20px;background:var(--pn)"><b style="font-size:20px">亞股盤後</b>' +
        '<input type="password" autocomplete="current-password" aria-label="密碼" placeholder="輸入密碼" required style="font:inherit;font-size:16px;padding:10px 13px;border:1px solid var(--ln);border-radius:11px;background:var(--alt);color:inherit;width:100%">' +
        '<button style="font:inherit;font-size:16px;font-weight:700;padding:10px;border:0;border-radius:11px;background:#3350e0;color:#fff;cursor:pointer">進入</button><p role="status" style="margin:0;font-size:14px;color:var(--mu)">和型態篩選同一組密碼，輸入一次會記住</p></form>';
      var f = box.querySelector("form"), i = f.querySelector("input"), p = f.querySelector("p"), b = f.querySelector("button");
      if (!window.crypto || !crypto.subtle || !window.DecompressionStream) { p.textContent = "這個瀏覽器太舊，請更新後再開"; b.disabled = true; return; }
      f.onsubmit = async function (e) {
        e.preventDefault(); b.disabled = true; p.textContent = "確認中…"; var pw = i.value.trim();
        try { H.jk = await dec(H.jkx, pw); } catch (x) { b.disabled = false; p.textContent = "密碼不對"; i.select(); return; }
        try { localStorage.setItem("pat-pw", pw); } catch (x) {}
        done(H);
      };
    }
  };
})();
