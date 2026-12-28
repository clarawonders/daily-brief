/* 觀訊閣・全站共用的頁面切換列（每日情報／看大盤／選股）。
   要增減頁面、改名稱、圖示、顏色，只改這個檔的 G。頁面放 <nav id="gn"></nav><script src="gnav.js"></script> 就會出現。 */
(function () {
  var I = {
    news: '<path d="M4 5h12v14H6a2 2 0 0 1-2-2z"/><path d="M16 9h4v8a2 2 0 0 1-2 2h-2"/><path d="M7 9h6M7 12.5h6M7 16h4"/>',
    cloud: '<path d="M7 18h10a4 4 0 0 0 .5-7.97A6 6 0 0 0 6 9.3 4.4 4.4 0 0 0 7 18z"/>',
    cal: '<rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
    globe: '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c3 2.6 3 14.4 0 17M12 3.5c-3 2.6-3 14.4 0 17"/>',
    live: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4.5"/><path d="M12 12l6.4-6.4"/>',
    bars: '<path d="M4 20h16"/><path d="M7 16v-4M11 16V8M15 16v-6M19 16V5"/>',
    bell: '<path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15z"/><path d="M10 20.5h4"/>',
    down: '<path d="M3 6l6 6 4-4 8 9"/><path d="M21 11v6h-6"/>',
    gem: '<path d="M7 4h10l4 5-9 11L3 9z"/><path d="M3 9h18M9 9l3 11 3-11"/>',
    layers: '<path d="M12 3l9 5-9 5-9-5z"/><path d="M3 12.5l9 5 9-5"/><path d="M3 16.5l9 5 9-5"/>',
    funnel: '<path d="M4 5h16l-6.2 7.4V19l-3.6 1.8v-8.4z"/>',
    up: '<path d="M3 17l6-6 4 4 8-9"/><path d="M15 6h6v6"/>',
    list: '<path d="M10 6h10M10 12h10M10 18h10"/><path d="M4 5l1.5-1v4M4 11h2.2L4 14h2.4M4 17h2.2l-1.2 1.4c1 0 1.4.4 1.4 1s-.6 1.1-1.4 1.1c-.6 0-1-.2-1.2-.6"/>',
    wave: '<path d="M3 15l4-6 4 4 4-7 6 8"/><path d="M3 20h18"/>',
    coin: '<ellipse cx="12" cy="6.5" rx="7.5" ry="3"/><path d="M4.5 6.5v5.5c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3V6.5"/><path d="M4.5 12v5.5c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3V12"/>',
    card: '<rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/><path d="M7 15l3-4 2.5 2.5L17 8.5"/>',
    star: '<path d="M12 3.8l2.5 5.2 5.7.8-4.1 4 1 5.7-5.1-2.7-5.1 2.7 1-5.7-4.1-4 5.7-.8z"/>',
    tri: '<path d="M12 3.5l9 16.5H3z"/><path d="M8.7 9.5h6.6M5.7 15h12.6"/>',
    podium: '<path d="M9 20V8h6v12M3 20v-7h6M15 20v-9h6v9M2.5 20h19"/>'
  };
  var G = [
    { t: "每日情報", p: [["news.html", "盤前新聞", "news", "#3b5bfd"], ["x-cloud.html", "X 風向雲", "cloud", "#0e9fc4"], ["calendar.html", "事件日曆", "cal", "#8b5cf6"], ["asia.html", "亞股盤後", "globe", "#d97706"]] },
    { t: "看大盤", p: [["live.html", "戰情室", "live", "#e8730c"], ["market.html", "大盤籌碼", "bars", "#0f8a7e"], ["top-signal.html", "頭部警報", "bell", "#d6336c"], ["crash.html", "歷次重挫", "down", "#0b7a55"], ["highprice.html", "高價股", "gem", "#7c5cff"], ["top100.html", "成交值100", "list", "#0e8fb0"], ["sector.html", "板塊熱點", "layers", "#b7821a"]] },
    { t: "選股", p: [["screen.html", "綜合選股", "funnel", "#d6246e"], ["my.html", "我的自選", "star", "#d97706"], ["chips.html", "個股總覽", "card", "#3b5bfd"], ["chiprank.html", "法人排行", "podium", "#0f8a7e"], ["holders.html", "大戶持股", "tri", "#3a66b0"], ["stock.html", "股價創高", "up", "#e8730c"], ["revenue.html", "營收財報", "coin", "#b7821a"], ["pattern.html", "型態篩選", "wave", "#7c5cff"]] }
  ];
  var cur = (location.pathname.split("/").pop() || "index.html").toLowerCase(), grp = null;
  G.forEach(function (g) { g.p.forEach(function (p) { if (p[0] === cur) grp = g; }); });
  /* 返回上一頁時回到原樣（瀏覽器沒留住整頁、得重新載入時才用到）：
     1. 捲動位置：全部有切換列的頁面共用；holders.html 自己記，不重複。
     2. 分頁、排序、條件：頁面在 script 最後呼叫 keepPage(取狀態, 放回狀態)。 */
  var old = null, get = null, moved = false;
  try { old = history.state && history.state.kp; } catch (e) {}
  window.keepPage = function (g, set) { get = g; if (old && old.s) try { set(old.s); } catch (e) {} };
  if (cur !== "holders.html") {
    addEventListener("pagehide", function () {
      try { history.replaceState(Object.assign({}, history.state, { kp: { y: scrollY, s: get ? get() : null } }), ""); } catch (e) {}
    });
    if (old && old.y > 0) {
      ["wheel", "touchstart", "keydown", "pointerdown"].forEach(function (t) { addEventListener(t, function () { moved = true; }, { once: true, passive: true }); });
      /* 名單是慢慢載進來的，高度夠了才捲得到；使用者一動就停 */
      var t0 = Date.now(), tm = setInterval(function () {
        if (moved || Date.now() - t0 > 3000) return clearInterval(tm);
        if (Math.abs(scrollY - old.y) > 2 && document.documentElement.scrollHeight - innerHeight >= old.y - 2) scrollTo({ top: old.y, behavior: "instant" });
      }, 100);
    }
  }
  /* 全站共用的頁首小按鈕（2026-12-28，照戰情室）：回首頁＝「首頁」膠囊，深淺色＝月亮／太陽。
     各頁自己的 lab() 還是會改按鈕文字，這裡只把字藏起來、換成圖示；大卡片圓角也統一在這裡。 */
  var th = document.getElementById("th"), hd = th && th.parentNode, hm = hd && hd.querySelector('a[href="./"],a[href="index.html"]'), up = hd && !hm && hd.querySelector('a[href="live.html"]');
  if (!document.getElementById("ui-css")) {
    var MK = function (p) { return "url(\"data:image/svg+xml," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#000" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' + p + "</svg>") + "\")"; };
    var us = document.createElement("style");
    us.id = "ui-css";
    us.textContent =
      ".ui-b{position:relative;flex:none!important;display:inline-grid!important;place-items:center;box-sizing:border-box;width:40px!important;height:40px!important;min-width:0!important;min-height:0!important;padding:0!important;border:1px solid var(--ln)!important;border-radius:13px!important;background:var(--pn)!important;box-shadow:0 8px 20px -14px rgba(38,51,107,.5);font-size:0!important;line-height:0!important;text-decoration:none!important;cursor:pointer}" +
      ".ui-b::before{content:'';position:absolute;inset:0;margin:auto;width:20px;height:20px;background:currentColor;-webkit-mask:var(--ic) center/contain no-repeat;mask:var(--ic) center/contain no-repeat}" +
      ".ui-b:hover{border-color:var(--ac)!important}" +
      "a.ui-hm{position:relative!important;order:-1!important;flex:none!important;display:inline-flex!important;align-items:center!important;gap:8px!important;box-sizing:border-box!important;height:40px!important;padding:0 15px 0 5px!important;border:1px solid var(--ln)!important;border-radius:999px!important;background:var(--pn)!important;color:var(--tx)!important;font-size:14.5px!important;font-weight:700!important;line-height:1!important;letter-spacing:.04em!important;white-space:nowrap!important;text-decoration:none!important;box-shadow:0 8px 20px -14px rgba(38,51,107,.5)!important;transition:border-color .15s,box-shadow .15s!important}" +
      "a.ui-hm i{flex:none!important;display:grid!important;place-items:center!important;width:30px!important;height:30px!important;border-radius:50%!important;color:#fff!important;background:linear-gradient(135deg,#4a5cf0,#0b8fb4)!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.28)!important}" +
      "a.ui-hm svg{width:17px!important;height:17px!important;fill:none!important;stroke:currentColor!important;stroke-width:2!important;stroke-linecap:round!important;stroke-linejoin:round!important}" +
      "a.ui-hm:hover{border-color:color-mix(in srgb,var(--ac) 55%,var(--ln))!important;box-shadow:0 10px 22px -12px color-mix(in srgb,var(--ac) 60%,transparent)!important}" +
      "a.ui-hm:focus-visible{outline:2px solid var(--ac)!important;outline-offset:2px!important}" +
      ".ui-th{color:var(--mu)!important;--ic:" + MK('<path d="M20 14.2A8.2 8.2 0 0 1 9.8 4a8.2 8.2 0 1 0 10.2 10.2z"/>') + "}" +
      ":root[data-t=dark] .ui-th,:root[data-theme=dark] .ui-th{--ic:" + MK('<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6L7 7M17 17l1.4 1.4M18.4 5.6L17 7M7 17l-1.4 1.4"/>') + "}" +
      "@media(max-width:700px){.ui-b{width:38px!important;height:38px!important}a.ui-hm{height:38px!important;padding:0 12px 0 4px!important;gap:6px!important;font-size:14px!important}a.ui-hm i{width:28px!important;height:28px!important}}@media(max-width:440px){.ab{gap:8px!important}.ab h1{font-size:20px!important}.ab select{min-width:0;max-width:112px;padding-left:9px!important;padding-right:2px!important;font-size:13px!important}}@media(max-width:380px){.ab select{max-width:100px!important;font-size:12px!important;padding-left:7px!important}a.ui-hm{padding-right:10px!important;gap:5px!important;font-size:13.5px!important}a.ui-hm i{width:26px!important;height:26px!important}}" +
      /* 大卡片圓角統一 20（和戰情室一樣）；卡片裡的小框、小按鈕不動。大戶持股、型態篩選是 py 選的硬朗風格，維持 14 */
      (/^(holders|pattern)\.html$/.test(cur) ? "" : ":is(section,div,details).card,:is(section,div,details).pn,:is(section,details).br,section.bx,section.cd,:is(section,div).hero,.say{border-radius:20px!important}.card .card{border-radius:14px!important}");
    document.head.appendChild(us);
  }
  if (th) { th.classList.add("ui-b", "ui-th"); th.setAttribute("aria-label", "切換深色／淺色"); th.title = "切換深色／淺色"; }
  /* 全站同一顆「首頁」膠囊（漸層圓徽＋小房子；py 12/28：要看得出是回首頁、要漂亮）；聽主流是從戰情室進去的，同款寫「戰情室」 */
  if (hm || up) { var ba = hm || up; ba.className = "ui-hm"; ba.innerHTML = '<i><svg viewBox="0 0 24 24" aria-hidden="true">' + (hm ? '<path d="M4 11.2L12 4.5l8 6.7"/><path d="M6.2 9.8V19h11.6V9.8"/><path d="M10 19v-5h4v5"/>' : I.live) + "</svg></i>" + (hm ? "首頁" : "戰情室"); ba.title = hm ? "回首頁" : "回戰情室"; }
  var host = document.getElementById("gn");
  if (!host || !grp) return;
  if (!document.getElementById("gn-css")) {
    var st = document.createElement("style");
    st.id = "gn-css";
    st.textContent =
      ".gv{margin:12px 0 18px;background:var(--pn);border:1px solid var(--ln);border-radius:18px;box-shadow:0 14px 34px -24px rgba(38,51,107,.45);overflow:hidden}" +
      ".gv-t{display:flex;gap:4px;padding:6px;overflow-x:auto;scrollbar-width:none}.gv-t::-webkit-scrollbar{display:none}" +
      ".gv-t a{--c:color-mix(in srgb,var(--k) 78%,var(--tx));position:relative;flex:1 0 auto;display:flex;align-items:center;justify-content:center;gap:9px;padding:7px 12px 9px;border-radius:13px;color:var(--tx);text-decoration:none;font-size:14.5px;font-weight:600;line-height:1.3;white-space:nowrap;transition:background .15s}" +
      ".gv-t i{flex:none;width:30px;height:30px;border-radius:9px;display:grid;place-items:center;color:var(--c);background:color-mix(in srgb,var(--k) 13%,transparent);transition:background .15s,color .15s}" +
      ".gv-t svg{width:18px!important;height:18px!important;display:block;margin:0;fill:none;stroke:currentColor;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}" +
      ".gv-t a:hover{background:color-mix(in srgb,var(--k) 8%,transparent)}" +
      ".gv-t a.on{color:var(--c);font-weight:800;background:color-mix(in srgb,var(--k) 12%,transparent)}" +
      ".gv-t a.on i{background:var(--k);color:#fff}" +
      ".gv-t a.on::after{content:'';position:absolute;left:22%;right:22%;bottom:2px;height:3px;border-radius:3px;background:var(--k)}" +
      ".gv-t a:focus-visible,.gv-g .gv-s:focus-visible{outline:2px solid var(--ac);outline-offset:-2px}" +
      ".gv-g{display:inline-flex;gap:2px;padding:3px;border-radius:12px;background:color-mix(in srgb,var(--mu) 13%,transparent)}" +
      ".gv-g .gv-s{border:0;background:none;box-shadow:none;font-family:inherit;cursor:pointer;padding:4px 15px;border-radius:9px;color:var(--mu);text-decoration:none;font-size:13.5px;font-weight:700;line-height:1.5;white-space:nowrap}" +
      ".gv-g .gv-s:hover{color:var(--tx)}.gv-g .gv-s.on{background:var(--pn);color:var(--tx);box-shadow:0 1px 4px rgba(20,26,46,.16)}" +
      ".gv>.gv-g{margin:8px 8px 0}" +
      "@media(min-width:1001px){.gv-t.m a{gap:6px;padding:7px 6px 9px;font-size:14px}.gv-t.m i{width:28px;height:28px}}" +
      "@media(max-width:1000px){.gv-t a{flex-direction:column;gap:4px;padding:7px 8px 10px;font-size:13px}}" +
      "@media(max-width:640px){.gv{margin:10px 0 14px;border-radius:15px}.gv-t{padding:5px;gap:2px}.gv-t a{flex:1 0 67px;padding:6px 3px 9px;font-size:12.5px}.gv-t.m a{flex-basis:78px}.gv-g .gv-s{padding:4px 10px;font-size:12.5px}}" +
      "@media(prefers-reduced-motion:reduce){.gv-t a,.gv-t i{transition:none}}";
    document.head.appendChild(st);
  }
  var sw = document.createElement("div");
  sw.className = "gv-g";
  sw.innerHTML = G.map(function (g) {
    return '<button type="button" class="gv-s">' + g.t + "</button>";
  }).join("");
  host.className = "gv";
  host.setAttribute("aria-label", "頁面切換");
  host.innerHTML = '<div class="gv-t"></div>';
  var bar = host.querySelector(".gv-t");
  /* 按分組只在原地換下面那排按鈕，不離開目前頁面；選了某一頁才會跳過去 */
  function draw(g) {
    bar.className = "gv-t" + (g.p.length > 5 ? " m" : "");
    bar.innerHTML = g.p.map(function (p) {
      return '<a href="' + p[0] + '" style="--k:' + p[3] + '"' + (p[0] === cur ? ' class="on" aria-current="page"' : "") + '><i><svg viewBox="0 0 24 24" aria-hidden="true">' + I[p[2]] + "</svg></i>" + p[1] + "</a>";
    }).join("");
    [].forEach.call(sw.children, function (b, i) { b.classList.toggle("on", G[i] === g); b.setAttribute("aria-pressed", G[i] === g); });
    var on = bar.querySelector(".on");
    bar.scrollLeft = on ? on.offsetLeft - (bar.clientWidth - on.offsetWidth) / 2 : 0;
  }
  [].forEach.call(sw.children, function (b, i) { b.onclick = function () { draw(G[i]); }; });
  /* 分組切換放進最上面那列（回首頁和深色中間），不多佔一行；那列有大標題的頁面就放在切換列裡 */
  var top = host.previousElementSibling;
  if (top && top.classList.contains("top") && !top.querySelector("h1")) top.insertBefore(sw, top.lastElementChild);
  else host.insertBefore(sw, host.firstChild);
  draw(grp);
  /* 個股總覽：從哪一頁點進來，就給一顆「← 回那一頁」，捲下去也看得到。從首頁或直接打開的不放 */
  if (cur === "chips.html") {
    var N = window.navigation, from = null, key = null, nm = function (u) { try { var x = new URL(u); return x.origin === location.origin ? x.pathname.split("/").pop().toLowerCase() : ""; } catch (e) { return ""; } };
    if (N && N.entries && N.currentEntry) {
      for (var L = N.entries(), i = N.currentEntry.index - 1; i >= 0; i--) if (nm(L[i].url) !== cur) { from = nm(L[i].url); key = L[i].key; break; }
    } else if (nm(document.referrer) !== cur) from = nm(document.referrer);
    var pg = null;
    G.forEach(function (g) { g.p.forEach(function (p) { if (p[0] === from) pg = p; }); });
    if (pg) {
      var bk = document.createElement("button");
      bk.type = "button"; bk.id = "gv-bk"; bk.textContent = "← 回" + pg[1];
      bk.style.cssText = "z-index:40;padding:7px 16px;border:1px solid var(--ln);border-radius:999px;background:var(--pn);color:var(--ac);font-family:inherit;font-size:14px;font-weight:700;line-height:1.4;box-shadow:0 4px 14px rgba(20,26,46,.14);cursor:pointer";
      bk.onclick = function () { if (key) N.traverseTo(key); else history.back(); };
      /* 捲下去後移到左下角（上方有固定的個股列，會蓋住） */
      var box = document.createElement("div"), fx = null, pos = function () {
        var f = box.getBoundingClientRect().bottom < 0;
        if (f === fx) return; fx = f;
        bk.style.position = f ? "fixed" : "static"; bk.style.left = "12px"; bk.style.bottom = "calc(16px + env(safe-area-inset-bottom))";
      };
      box.style.cssText = "height:36px;margin:0 0 12px"; box.appendChild(bk); host.after(box);
      addEventListener("scroll", pos, { passive: true }); pos();
    }
  }
})();
