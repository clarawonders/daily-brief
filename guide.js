/* 藏金閣：首頁右下角的抽屜。有沒看過的更新才出現一格發光的抽屜，點開看這次更新了什麼。
   內容直接讀 changelog.js 最新一天，不用另外寫；要放在 changelog.js 後面。打開看過就收起來，之後從頁尾的更新按鈕（#ftu）再拉開；舊試看頁沒有 #ftu，用小抽屜（#gdm）。
   script 標籤加 data-preview＝試看用，每次打開首頁都出現。只介紹網站更新，不講行情。 */
(function () {
  var me = document.currentScript, pre = me && me.hasAttribute("data-preview"), D = (window.CL || [])[0], v = window.CLV;
  if (!D) return;
  /* 銜金獸：guide.webp＝影片第一格、guide-end.webp＝最後一格（不播影片時用這張，牠會看著你）、guide.mp4＝4 秒動態 */
  var nc = navigator.connection, still = (nc && nc.saveData) || matchMedia("(prefers-reduced-motion:reduce)").matches;
  function seen() { try { return localStorage.getItem("cl-seen") === v; } catch (e) { return false; } }
  var M = +D.d.slice(5, 7), A = +D.d.slice(8), st = document.createElement("style"), b = document.createElement("aside"), fu = document.getElementById("ftu"), back = false;
  st.textContent =
    "#gdm{display:inline-flex;align-items:center;gap:7px;padding:7px 0;border:0;background:none;font:inherit;color:var(--mu);cursor:pointer}#gdm:hover{color:var(--ac)}#gdm:focus-visible{outline:2px solid var(--ac);outline-offset:2px}" +
    "#cgl #gdm i{position:relative;width:24px;height:16px;border-radius:2px;border:1px solid #2a150b;background:linear-gradient(#7a4828,#4f2916);box-shadow:0 -1px 0 #e0ad55}#cgl #gdm i::after{content:'';position:absolute;left:50%;top:5px;width:8px;height:5px;margin-left:-4px;border:1.5px solid #e0ad55;border-top:0;border-radius:0 0 5px 5px}" +
    "#gdb{position:fixed;z-index:60;right:max(12px,env(safe-area-inset-right));bottom:max(12px,env(safe-area-inset-bottom));width:min(372px,calc(100vw - 24px));display:flex;flex-direction:column;align-items:flex-end;pointer-events:none;line-height:1.55}#gdb>*{pointer-events:auto}" +
    "#gdb.aw:not(.on){visibility:hidden}#gdb.aw:not(.on)>*{pointer-events:none}" +
    "#gdb button,#gdb a{font:inherit;cursor:pointer}#gdb button:focus-visible,#gdb a:focus-visible{outline:2px solid #ffd98a;outline-offset:2px}" +
    /* 抽屜面板 */
    "#gdb .dw{position:relative;width:164px;height:66px;padding:0;border:1px solid #1c0f08;border-radius:5px;color:#f3dfb4;background:repeating-linear-gradient(2deg,rgba(0,0,0,.13) 0 1px,transparent 1px 5px),linear-gradient(#6b3d22,#472413);box-shadow:inset 0 0 0 4px #54301b,inset 0 0 0 5px #2a150b,0 -5px 20px rgba(255,190,84,.75),0 8px 20px rgba(10,8,20,.38);transition:width .28s ease,transform .15s}" +
    "#gdb .dw::before{content:'';position:absolute;left:5px;right:5px;top:-4px;height:4px;border-radius:3px 3px 0 0;background:linear-gradient(90deg,#c97f22,#ffe7a6 50%,#c97f22)}" +
    "#gdb .dw:hover{transform:translateY(2px)}#gdb.on .dw{width:100%;border-radius:0 0 8px 8px;box-shadow:inset 0 0 0 4px #54301b,inset 0 0 0 5px #2a150b,0 8px 20px rgba(10,8,20,.38)}" +
    "#gdb .lb{position:absolute;left:50%;top:10px;transform:translateX(-50%);padding:1px 10px;font-size:13px;font-weight:700;white-space:nowrap;color:#33200f;background:#ecd6a2;border:1.5px solid #a87a34;border-radius:2px}" +
    "#gdb .rg{position:absolute;left:50%;top:38px;width:22px;height:17px;margin-left:-11px;border:3px solid #c1924a;border-top-color:#8a6229;border-radius:4px 4px 11px 11px}" +
    /* 抽屜裡的內容 */
    "#gdb .in{width:100%;max-height:calc(100dvh - 104px);overflow:auto;color:#f1e8d6;background:#17100b;border:1px solid #a87a34;border-bottom:0;border-radius:12px 12px 0 0;box-shadow:0 -6px 34px rgba(10,8,20,.45)}#gdb .in[hidden]{display:none}" +
    "#gdb .ph{position:relative}#gdb .ph img{display:block;width:100%;height:auto;aspect-ratio:4/3;object-fit:cover}#gdb .ph video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:0;transition:opacity .2s}#gdb .ph video.p{opacity:1}#gdb .ph::after{content:'';position:absolute;inset:62% 0 0;background:linear-gradient(transparent,#17100b)}" +
    "#gdb .ph span{position:absolute;left:10px;top:9px;padding:1px 8px;font-size:12px;border-radius:5px;color:#fff;background:rgba(12,8,5,.72)}" +
    "#gdb .tx{position:relative;margin-top:-34px;padding:0 16px 16px}#gdb .tx b{display:block;font-size:17px;color:#f2cd83}#gdb ul{list-style:none;margin:8px 0 14px;padding:0}#gdb li{display:grid;grid-template-columns:36px minmax(0,1fr);gap:8px;font-size:14.5px;padding:5px 0}#gdb li em{font-style:normal;font-size:13px;color:#d3a657;line-height:1.7}" +
    "#gdb .a{display:flex;gap:8px}#gdb .a>*{font-size:14px;min-height:40px;padding:8px 14px;border-radius:8px;border:1px solid #7b5a2b;background:none;color:#f1e8d6;text-decoration:none}#gdb .a a{background:#d9ad5c;border-color:#d9ad5c;color:#22150a;font-weight:700}" +
    "#gdb .v{right:48px!important;display:grid;place-items:center}#gdb .v svg{width:19px;height:19px;fill:none;stroke:currentColor;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}" +
    "#gdb .x,#gdb .v{position:absolute;z-index:1;top:4px;right:4px;width:40px;height:40px;padding:0;border:0;border-radius:50%;background:rgba(12,8,5,.55);color:#fff;font-size:20px;line-height:1}" +
    "@media(prefers-reduced-motion:no-preference){#gdb .dw{animation:gd1 .35s ease-out}#gdb.on .in{animation:gd2 .42s cubic-bezier(.2,.8,.3,1)}@keyframes gd1{from{opacity:0;translate:0 16px}}@keyframes gd2{from{clip-path:inset(100% 0 0 0);transform:translateY(50px)}to{clip-path:inset(0);transform:none}}}" +
    "@media(prefers-reduced-motion:reduce){#gdb .dw{transition:none}}@media(max-height:560px){#gdb .ph img{aspect-ratio:3/1;object-position:50% 45%}#gdb .ph video{object-position:50% 45%}}";
  b.id = "gdb"; b.setAttribute("aria-label", "網站更新");
  b.innerHTML = '<div class="in" id="gdi" hidden><div class="ph"><img src="' + (still ? "guide-end.webp" : "guide.webp") + '" width="640" height="480" alt="" loading="lazy"><span>AI 生成</span><button type="button" class="v"></button><button type="button" class="x" aria-label="關閉">×</button></div><div class="tx"><b></b><ul></ul><div class="a"><a href="changelog.html#log">看全部更新</a></div></div></div><button type="button" class="dw" aria-expanded="false" aria-controls="gdi"><span class="lb"></span><span class="rg"></span></button>';
  var box = b.querySelector(".in"), dw = b.querySelector(".dw"), T = D.it.slice(0, 3);
  b.querySelector(".lb").textContent = M + "/" + A + " 有更新";
  b.querySelector(".tx b").textContent = "銜金獸這次帶回來的";
  T.forEach(function (x) { var l = document.createElement("li"), e = document.createElement("em"), s = document.createElement("span"); e.textContent = x[0]; s.textContent = x[1]; l.append(e, s); b.querySelector("ul").append(l); });
  /* 叫聲（guide.mp3：嗅嗅＋啾）：點開抽屜才出聲、跟著影片開始，不會自己響；小喇叭可關，記在 gd-mute */
  var AC = window.AudioContext || window.webkitAudioContext, ac = null, buf = null, src = null, vb = b.querySelector(".v"), mute = false;
  try { mute = localStorage.getItem("gd-mute") === "1"; } catch (e) {}
  if (!AC) vb.hidden = true;
  function icon() {
    vb.setAttribute("aria-label", mute ? "開啟叫聲" : "關閉叫聲"); vb.setAttribute("aria-pressed", !mute);
    vb.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9.5v5h3.5L12 18.5v-13L7.500 9.5z"/>' + (mute ? '<path d="M16 9.500l5 5M21 9.500l-5 5"/>' : '<path d="M15.500 9a4.200 4.200 0 0 1 0 6M18 6.500a7.800 7.800 0 0 1 0 11"/>') + "</svg>";
  }
  function hush() { if (src) { try { src.stop(); } catch (e) {} src = null; } }
  function load() {
    if (!AC || mute) return Promise.resolve();
    if (!ac) ac = new AC(); if (ac.state !== "running") ac.resume();
    return buf ? Promise.resolve() : fetch("guide.mp3").then(function (x) { if (!x.ok) throw 0; return x.arrayBuffer(); }).then(function (a) { return new Promise(function (y, n) { ac.decodeAudioData(a, y, n); }); }).then(function (d) { buf = d; }).catch(function () {});
  }
  function cry() {
    hush(); if (mute || !buf || !b.classList.contains("on")) return;
    var g = ac.createGain(); g.gain.value = .55; src = ac.createBufferSource(); src.buffer = buf; src.connect(g); g.connect(ac.destination); src.start();
  }
  icon();
  vb.onclick = function () { mute = !mute; try { localStorage.setItem("gd-mute", mute ? "1" : "0"); } catch (e) {} icon(); if (mute) hush(); else load().then(cry); };
  addEventListener("pagehide", hush);
  function open() {
    b.classList.add("on"); box.hidden = false; dw.setAttribute("aria-expanded", "true"); b.querySelector(".lb").textContent = "關上抽屜";
    try { localStorage.setItem("cl-seen", v); } catch (e) {}
    var i = document.querySelector("#ftu em,#cgl i"); if (i) i.hidden = true; if (fu) fu.classList.remove("nw");
    var au = load();
    if (!b.querySelector("video")) film(au); else { var w = b.querySelector("video"); w.currentTime = 0; var p = w.play(); if (p) p.catch(function () {}); }
  }
  /* 動態：打開抽屜才下載，無聲播一次、停在最後一格；省流量、減少動態或播放失敗時改用最後一格的照片。
     先整支抓成 blob 再播，因為 sw.js 會拿掉 Range，iPhone 直接播 mp4 會失敗 */
  function film(au) {
    if (still) { au.then(cry); return; }
    function end() { b.querySelector(".ph img").src = "guide-end.webp"; au.then(cry); }
    fetch("guide.mp4").then(function (x) { if (!x.ok) throw 0; return x.blob(); }).then(function (f) { return Promise.race([au, new Promise(function (y) { setTimeout(y, 1200); })]).then(function () { return f; }); }).then(function (f) {
      if (!b.isConnected) return;
      var w = document.createElement("video"), u = URL.createObjectURL(f);
      w.muted = true; w.playsInline = true; w.setAttribute("muted", ""); w.setAttribute("playsinline", ""); w.setAttribute("aria-hidden", "true");
      w.addEventListener("playing", function () { w.className = "p"; cry(); });
      w.src = u; b.querySelector(".ph img").after(w);
      var p = w.play(); if (p) p.catch(function () { w.remove(); URL.revokeObjectURL(u); end(); });
    }).catch(end);
  }
  function close() { hush(); b.remove(); b.classList.remove("on"); mini(); if (fu && back) fu.focus({ preventScroll: true }); back = false; }
  /* 頁尾的小抽屜：看過之後才出現，點了直接拉開 */
  function mini() {
    var f = document.getElementById("cgl"); if (fu || !f || document.getElementById("gdm")) return;
    var m = document.createElement("button"); m.type = "button"; m.id = "gdm";
    m.innerHTML = "<i></i>銜金獸的抽屜"; m.onclick = function () { show(); open(); };
    f.appendChild(m);
  }
  function show() { if (!st.isConnected) document.head.appendChild(st); document.body.appendChild(b); }
  dw.onclick = function () { b.classList.contains("on") ? close() : open(); };
  b.querySelector(".x").onclick = close;
  addEventListener("keydown", function (e) { if (e.key === "Escape" && b.classList.contains("on")) close(); });
  addEventListener("pageshow", function (e) { if (e.persisted && !pre && seen() && !b.classList.contains("on")) { b.remove(); mini(); } });
  /* 頁尾的更新按鈕：點了拉開同一個抽屜。捲到看得見按鈕時，右下角那格先讓開，不重複、也不擋字 */
  if (fu) {
    fu.hidden = false;
    fu.onclick = function () { back = true; show(); if (!b.classList.contains("on")) open(); };
    if (window.IntersectionObserver) new IntersectionObserver(function (e) { b.classList.toggle("aw", e[e.length - 1].isIntersecting); }).observe(fu);
  }
  document.head.appendChild(st);
  if (!pre && seen()) mini(); else setTimeout(show, 700);
})();
