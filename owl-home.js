/* 藏金閣首頁：守夜鴞報信。讀 top-signal-new.js（頭部警報每天自動產生的檔），只照算好的狀態顯示，不另外判斷、不透露規則、不寫看法。
   平常（不在高檔、平靜、注意、警戒）首頁什麼都不顯示，py 指定的；要看狀態進頭部警報頁。
   真警報、轉弱確認中：同一波第一次打開首頁時守夜鴞飛進來報信（只飛一次，記在 owl-seen），飛走後標題下留紅框一條，警報結束就消失。
   資料超過 3 個工作天沒更新：一行提醒，免得「沒顯示」被當成沒事。
   試看：index.html?owl=4（真警報）、c（轉弱確認），畫面會寫「試看」。
   owl-fly.mp4 上半是顏色（已乘透明度）、下半是透明度，用 WebGL 合成，iPhone 和 Android 都能去背播放。 */
/* 首頁盤後整理的「反彈判斷」一行在 rebound.js，從這裡順便載入，不用改 index.html */
(function () { var s = document.createElement("script"); s.src = "rebound.js"; document.body.appendChild(s) })();
(function () {
  var N = window.TSN, p = document.getElementById("t2"), G = window.OWL_DEMO || (/[?&]owl=([4c])/.exec(location.search) || [])[1] || "";
  if (!N || !N.d || !N.d.length || !p) return;
  var i = N.d.length - 1, d = N.d[i], l = N.lv[i], b = N.bd[i], x = N.x[i], na = N.nar[i], NM = ["不在高檔", "平靜", "注意", "警戒", "真警報", "最強警報"];
  if (l) l = x >= 25 && na >= 2 ? 4 : x >= 30 ? 3 : x >= 25 || na >= 2 ? 2 : 1;      /* 2026/12/25 起不看追熱門股、沒有最強警報，和 top-signal.html 同一套算法 */
  if (G) { l = G === "c" ? 0 : +G; b = G === "c" ? 0 : -1 }
  var md = function (s) { return +s.slice(5, 7) + "/" + +s.slice(8) }, n = new Date(Date.now() + 288e5), q = new Date(d + "T00:00:00Z"), z = 0;
  while (q.setUTCDate(q.getUTCDate() + 1) <= n) if (q.getUTCDay() % 6) z++;
  var old = z > 3, red = l > 3 || b >= 0, t = l > 3 ? NM[l] + (b >= 0 ? "，轉弱確認中" : "") : b >= 0 ? "轉弱確認中" : "";
  if (!t && !old) return;
  var w = (G ? "試看，不是真的警報" : md(d) + " 收盤") + (old && !G ? "，之後還沒更新" : "");
  var st = document.createElement("style"), a = document.createElement("a");
  st.textContent =
    "#hw{display:flex;align-items:center;gap:12px;margin:-8px 0 20px;padding:9px 14px;background:var(--pn);border:1px solid #d9a441;border-radius:14px;color:var(--tx);text-decoration:none;font-size:14px}#hw.on{border-color:#dc2626;box-shadow:0 0 0 1px #dc2626}#hw img{flex:none;width:44px;height:auto;margin:-13px 0 -4px}#hw .x{flex:1;min-width:0;line-height:1.45}#hw b{display:block;font-size:15.5px;font-weight:800}#hw small{color:var(--mu);font-size:12.5px}#hw em{font-style:normal;color:var(--mu)}#hw:focus-visible,#of button:focus-visible,#of a:focus-visible{outline:2px solid #e0ad55;outline-offset:2px}" +
    "#of{position:fixed;inset:0;z-index:100000;background:rgba(4,5,11,.94);opacity:0;transition:opacity .7s;overflow:hidden;touch-action:none}#of.i{opacity:1}#of.o{opacity:0;transition:opacity .9s .35s}#of canvas{position:absolute;pointer-events:none;will-change:transform}" +
    "#of .c{position:absolute;left:50%;top:54%;width:min(330px,88%);transform:translate(-50%,14px) scaleX(.5);opacity:0;transition:transform .45s cubic-bezier(.2,.9,.3,1),opacity .3s;background:#10131f;border:1px solid #dc2626;border-radius:14px;color:#f3efe6;padding:22px 18px 16px;text-align:center;box-shadow:0 0 44px rgba(220,38,38,.35);box-sizing:border-box}#of .c.s{transform:translate(-50%,0);opacity:1}#of.o .c{opacity:0}" +
    "#of h2{margin:0;font-size:14px;font-weight:600;color:#c9a662;letter-spacing:.12em}#of .m{font-size:27px;font-weight:800;margin:4px 0 2px;color:#ff6b61;line-height:1.3}#of .d{font-size:13.5px;color:#aab0c4}#of .r{display:flex;gap:10px;margin-top:15px}#of .r>*{flex:1;font:inherit;font-size:15px;font-weight:700;padding:11px 0;border-radius:10px;border:1px solid #3a4058;background:none;color:#e8e6df;text-decoration:none;cursor:pointer}#of .r a{background:#b91c1c;border-color:#b91c1c;color:#fff}";
  document.head.appendChild(st);
  a.id = "hw"; a.href = "top-signal.html"; if (red) a.className = "on";
  a.innerHTML = (t ? '<img src="' + (window.OWL_IMG || "owl-stand.webp") + '" alt="">' : "") + '<span class="x"><b></b><small></small></span><em aria-hidden="true">→</em>';
  a.querySelector("b").textContent = t ? "頭部警報：" + t : "頭部警報還沒更新"; a.querySelector("small").textContent = t ? w : "資料停在 " + md(d) + "，先不要當成沒有警報"; p.after(a);
  if (!red || (old && !G)) return;

  /* 同一波只飛一次：最強警報看過，同一波的真警報就不再飛 */
  var W = function (x) { return x && x.length ? x[x.length - 1][0] : d }, key = l > 3 ? l + "|" + W(l > 4 ? N.w5 : N.w4) : "c|" + b, seen = [];
  try { seen = JSON.parse(localStorage.getItem("owl-seen") || "[]") } catch (e) { }
  if (!G && seen.indexOf(key) >= 0) return;
  function mark() { if (G) return; seen.push(key); if (l > 4) seen.push("4|" + W(N.w4)); try { localStorage.setItem("owl-seen", JSON.stringify(seen.slice(-12))) } catch (e) { } }
  if (matchMedia("(prefers-reduced-motion:reduce)").matches) return;
  a.style.display = "none";                       /* 先不破梗：牠飛走後紅框才出現；飛不成就直接顯示 */
  function show() { a.style.display = "" }
  function go() {
    fetch(window.OWL_SRC || "owl-fly.mp4").then(function (r) { if (!r.ok) throw 0; return r.blob() }).then(function (B) {
      var v = document.createElement("video"); v.muted = true; v.playsInline = true; v.setAttribute("playsinline", ""); v.preload = "auto";
      v.onerror = show; v.addEventListener("loadeddata", function () { fly(v) }, { once: true }); v.src = URL.createObjectURL(new Blob([B], { type: "video/mp4" })); v.load();
    }).catch(show);
  }
  function fly(v) {
    var c = document.createElement("canvas"), g = c.getContext("webgl", { premultipliedAlpha: true, alpha: true }); if (!g) return show();
    c.width = 640; c.height = 480; g.viewport(0, 0, 640, 480);
    var S = function (y, s) { var o = g.createShader(y); g.shaderSource(o, s); g.compileShader(o); g.attachShader(P, o) }, P = g.createProgram();
    S(g.VERTEX_SHADER, "attribute vec2 a;varying vec2 u;void main(){u=vec2(a.x*.5+.5,.5-a.y*.5);gl_Position=vec4(a,0.,1.);}");
    /* K：身體看得見多少（0＝只剩眼睛）；E：眼睛亮不亮；R：眼睛偏紅 */
    S(g.FRAGMENT_SHADER, "precision mediump float;varying vec2 u;uniform sampler2D T;uniform float K,E,R;void main(){vec3 c=texture2D(T,vec2(u.x,u.y*.5)).rgb;float al=smoothstep(.03,.97,texture2D(T,vec2(u.x,u.y*.5+.5)).r);float e=smoothstep(.42,.62,c.r)*smoothstep(.02,.14,c.r-c.b)*step(abs(u.x-.5),.13)*step(.22,u.y)*step(u.y,.62);vec3 y=mix(c,vec3(c.r*1.05,c.g*.38,c.b*.22),R);vec3 o=mix(c*K,y*E,e);gl_FragColor=vec4(o,max(al*K,e*E));}");
    g.linkProgram(P); g.useProgram(P); g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), g.STATIC_DRAW);
    var at = g.getAttribLocation(P, "a"); g.enableVertexAttribArray(at); g.vertexAttribPointer(at, 2, g.FLOAT, false, 0, 0);
    g.bindTexture(g.TEXTURE_2D, g.createTexture());[[g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE], [g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE], [g.TEXTURE_MIN_FILTER, g.LINEAR], [g.TEXTURE_MAG_FILTER, g.LINEAR]].forEach(function (x) { g.texParameteri(g.TEXTURE_2D, x[0], x[1]) });
    var U = function (n, x) { g.uniform1f(g.getUniformLocation(P, n), x) };
    var o = document.createElement("div"), h = document.documentElement, f0 = document.activeElement, C, mode = "eyes", T0 = 0, L0 = 0, ended = false;
    o.id = "of"; o.setAttribute("role", "dialog"); o.setAttribute("aria-modal", "true"); o.setAttribute("aria-label", "頭部警報：" + t);
    o.innerHTML = '<div class="c"><h2>守夜鴞來報</h2><div class="m"></div><div class="d"></div><div class="r"><button type="button">知道了</button><a href="top-signal.html">看頭部警報</a></div></div>';
    o.querySelector(".m").textContent = t; o.querySelector(".d").textContent = "頭部警報・" + w; o.appendChild(c); C = o.querySelector(".c"); document.body.appendChild(o);
    var ov = h.style.overflow; h.style.overflow = "hidden"; void o.offsetWidth; o.classList.add("i");
    function land() { if (mode === "land" || mode === "out") return; mode = "land"; C.classList.add("s"); mark(); try { o.querySelector("button").focus({ preventScroll: true }) } catch (e) { } }
    function out() { if (mode === "out") return; mark(); mode = "out"; ended = false; o.classList.add("o"); L0 = 0; show(); v.currentTime = .45; v.playbackRate = 1.7; v.play().catch(function () { }); setTimeout(function () { mode = "end"; h.style.overflow = ov; o.remove(); URL.revokeObjectURL(v.src); try { f0 && f0.focus && f0.focus({ preventScroll: true }) } catch (e) { } if (window.OWL_END) window.OWL_END() }, 1300) }
    o.addEventListener("click", function (e) { if (e.target.closest("a")) return mark(); if (e.target.closest("button")) return out(); if (e.target.closest(".c")) return; if (mode === "land") out(); else { mode = "fly"; v.currentTime = 4.7; v.play().catch(function () { }); land() } });
    o.addEventListener("keydown", function (e) { if (e.key === "Escape") out(); if (e.key === "Tab" && mode === "land") { var x = o.querySelectorAll("button,a"), y = document.activeElement === x[0] ? x[1] : x[0]; e.preventDefault(); y.focus() } });
    var es = function (x) { x = Math.max(0, Math.min(1, x)); return x * x * (3 - 2 * x) };
    /* 頁面萬一比螢幕寬，照「看得到的範圍」置中 */
    function fit() { var V = window.visualViewport; if (!V) return; o.style.cssText = "left:" + V.offsetLeft + "px;top:" + V.offsetTop + "px;width:" + V.width + "px;height:" + V.height + "px;right:auto;bottom:auto" }
    fit();
    (function fr(ts) {
      if (mode === "end") return; requestAnimationFrame(fr); if (!ts) return; T0 = T0 || ts; fit();
      var e = (ts - T0) / 1000, vw = o.clientWidth, vh = o.clientHeight, w0 = Math.min(vw * 1.02, 470), h0 = w0 * .75, X = vw / 2, top = C.offsetTop - h0 * .826, Y = top + h0 / 2, K = 1, E = 1, s = 1, x = 0, y = 0, r = 0, vt = v.currentTime;
      if (mode === "eyes") {                      /* 黑暗中先亮一雙眼睛，熄掉，再近一點亮起 */
        K = 0; E = e < .75 ? 0 : e < 1.0 ? es((e - .75) / .25) : e < 1.65 ? 1 : e < 1.75 ? 0 : e < 2.35 ? 1 : 0;
        var nr = e >= 1.7; s = nr ? .62 : .3; x = nr ? -vw * .16 : vw * .24; y = nr ? -vh * .1 : -vh * .2;
        if (e > 2.5) { mode = "fly"; v.playbackRate = 1.3; v.play().catch(land) }
      }
      if (mode === "fly") {                       /* 從右上撲近，衝過頭一點再收回來落下 */
        var u = es(vt / 2.9), bk = Math.sin(Math.min(1, vt / 3.4) * Math.PI); s = .22 + .78 * u + .3 * Math.pow(bk, 3); x = vw * .42 * (1 - u) - vw * .1 * bk * u; y = -vh * .34 * (1 - u) + vh * .04 * bk; r = 13 * (1 - u) - 5 * bk * u; K = es(vt / .9);
        if (vt > 4.05) land();
      }
      if (mode === "out") { L0 = L0 || ts; var j = es((ts - L0) / 1150); s = 1 - .7 * j; x = -vw * .62 * j; y = -vh * .5 * j; r = -14 * j }
      c.style.width = w0 + "px"; c.style.height = h0 + "px"; c.style.left = X - w0 / 2 + "px"; c.style.top = Y - h0 / 2 + "px"; c.style.transform = "translate(" + x.toFixed(1) + "px," + y.toFixed(1) + "px) rotate(" + r.toFixed(2) + "deg) scale(" + s.toFixed(4) + ")";
      if (v.readyState > 1) { g.texImage2D(g.TEXTURE_2D, 0, g.RGB, g.RGB, g.UNSIGNED_BYTE, v); U("K", K); U("E", E); U("R", l > 4 ? .85 : .45); g.drawArrays(g.TRIANGLE_STRIP, 0, 4) }
    })();
  }
  window.OWL_GO = go; if (document.readyState === "complete") setTimeout(go, 500); else addEventListener("load", function () { setTimeout(go, 500) });
})();
