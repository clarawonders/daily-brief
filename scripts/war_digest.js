#!/usr/bin/env node
/* 盤後整理用的「戰情室收盤結果」→ data/intraday/war/YYYY-MM-DD.json，由 digest.py 自動執行並併進首頁。
   判斷規則直接取自 live.html（PTH 今天盤勢、FLIP 轉向警報、STKT 個股大轉折、vfrac 均價加權），兩邊永遠一致。
   另外把每天的盤中原始紀錄（每 5 分鐘、全市場價格）壓縮存成 data/intraday/raw/YYYY-MM-DD.json.gz；Cloudflare 那邊只留 30 天。
   以及 data/intraday/day/YYYY-MM-DD.json.gz：那天收盤報價＋當時的判斷基準，給戰情室「切換日期」用（清單在 data/intraday/index.json）。
   資料：twse-snap Worker 的 /snap（收盤報價）與 /day（盤中每 5 分鐘一份）。過去幾天沒做的會自動補。 */
const fs = require('fs'), zlib = require('zlib'), path = require('path'), R = path.dirname(__dirname);
const SNAP = (process.env.SNAP_URL || 'https://twse-snap.rainwords29.workers.dev').replace(/\/$/, '');
const LIVE = (process.env.LIVE_URL || 'https://twse-live.rainwords29.workers.dev').replace(/\/$/, '');
const FIRST = '2026-12-15', OUT = path.join(R, 'data', 'intraday', 'war'), RAW = path.join(R, 'data', 'intraday', 'raw'), DAYD = path.join(R, 'data', 'intraday', 'day');
const rd = p => fs.readFileSync(path.join(R, p), 'utf8');
const obj = p => { const t = rd(p), i = t.indexOf('{'); return JSON.parse(t.slice(i, t.lastIndexOf('}') + 1)) };
const r1 = v => v == null ? null : Math.round(v * 10) / 10, r2 = v => v == null ? null : Math.round(v * 100) / 100;
async function get(u) {
  for (let k = 1; k <= 3; k++) {
    try {
      const r = await fetch(u, { headers: { 'User-Agent': 'Mozilla/5.0 (daily-brief)', ...((process.env.WAR_PASS || '').trim() ? { 'x-key': process.env.WAR_PASS.trim() } : {}) }, signal: AbortSignal.timeout(30000) });
      if (!r.ok) throw new Error('HTTP ' + r.status); return await r.json();
    } catch (e) { console.log(`  第 ${k} 次讀取失敗 ${u.slice(0, 70)}：${e.message}`); await new Promise(s => setTimeout(s, 3000)) }
  }
  return null;
}
/* 從 live.html 取出函式（括號配對），不另外複製一份 */
function pick(src, name) {
  const i = src.indexOf('function ' + name + '('); if (i < 0) throw new Error('live.html 找不到 ' + name);
  let d = 0, k = src.indexOf('{', src.indexOf(')', i)); do { if (src[k] === '{') d++; else if (src[k] === '}') d--; k++ } while (d); return src.slice(i, k);
}
const LM = obj('live-meta.js'), src = rd('live.html');
const LC = LM.c.split(','), XO = new Set(LM.x || []);
const VC = (src.match(/const VC=(\[\[.*?\]\]);/) || [])[1]; if (!VC) throw new Error('live.html 找不到 VC');
const W = new Function('LC', 'XO', 'const mi5=t=>(+t.slice(0,2))*60+(+t.slice(3,5)),f=(v,d=1)=>(v>0?"+":"")+v.toFixed(d),VC=' + VC + ';' + ['vfrac', 'PTH', 'FLIP', 'STKT'].map(n => pick(src, n)).join('\n') + ';return{PTH,FLIP,STKT,mi5}')(LC, XO);
let NM = {}; try { const S = obj('chips-data.js').S; for (const c in S) NM[c] = S[c][0] } catch (e) { }
let TVH = {}; try { TVH = JSON.parse(rd('data/tv-history.json')) } catch (e) { }
let T100 = null; try { T100 = obj('top100-data.js') } catch (e) { }

function parseDay(j) {
  if (!j || !j.b || !j.f || !j.f.length) return [];
  const [cs, ys] = j.b.split('|').map(z => z.split(','));
  return j.f.map(l => {
    const p = l.split('|'), ix = s => { const a = (s || '').split(',').map(Number); return a[0] > 0 && a[1] > 0 ? (a[0] / a[1] - 1) * 100 : null }, z = (p[3] || '').split(','), px = {}, chg = {};
    cs.forEach((x, i) => { const v = parseFloat(z[i]), y = parseFloat(ys[i]); if (v > 0) { px[x] = v; if (y > 0) chg[x] = (v / y - 1) * 100 } });
    return { t: p[0], px, chg, tw: ix(p[1]), ot: ix(p[2]) };
  }).filter(q => /^\d\d:\d\d$/.test(q.t) && Object.keys(q.px).length > LC.length * .5);
}
function closeOf(s) {            // 收盤快照 → 跟戰情室一樣的 D
  const D = { px: {}, chg: {}, val: {}, hi: {}, lo: {}, y: {}, qd: '', tm: '' };
  s.msgArray.forEach(m => {
    let v = [m.z, m.pz].map(parseFloat).find(x => x > 0); if (!v) v = [m.b, m.a].map(x => parseFloat(String(x || '').split('_')[0])).find(x => x > 0); if (!v) return;
    const y = parseFloat(m.y), q = parseFloat(m.v), h = parseFloat(m.h), l = parseFloat(m.l);
    D.px[m.c] = v; if (y > 0) D.chg[m.c] = (v / y - 1) * 100; if (q > 0) D.val[m.c] = q * v / 1e5; if (h > 0 && l > 0) { D.hi[m.c] = Math.max(h, v); D.lo[m.c] = Math.min(l, v) }
    if (y > 0) D.y[m.c] = y; if (m.n && !NM[m.c]) NM[m.c] = m.n; if (m.d && m.d > D.qd) D.qd = m.d; if (m.t && m.t > D.tm) D.tm = m.t;
  });
  (s.idx || []).forEach(m => { const z = parseFloat(m.z), y = parseFloat(m.y); if (z > 0 && y > 0) D[m.c === 't00' ? 'tw' : 'ot'] = (z / y - 1) * 100 });
  return D;
}
function build(day, F, D, ex) {
  const E = D || (F.length ? { px: F[F.length - 1].px, chg: F[F.length - 1].chg, val: TVH[day] || {}, tw: F[F.length - 1].tw, ot: F[F.length - 1].ot } : null);
  if (!E || E.tw == null) return null;
  const nm = x => (NM[x] || x).replace(/\*/g, ''), list = LC.filter(x => !XO.has(x) && E.chg[x] != null);
  const top = list.filter(x => E.val[x] > 0).sort((a, b) => E.val[b] - E.val[a]).slice(0, 100);
  const S = top.length === 100 ? top : (LM.tl && LM.tl[day]) || [];
  const I = F.filter(q => q.tw != null && W.mi5(q.t) >= 545);
  if (D && I.length) { const z = I[I.length - 1]; if (W.mi5(z.t) >= 805) I[I.length - 1] = { t: '13:30', px: D.px, chg: D.chg, tw: D.tw, ot: D.ot } }
  if (!I.length) I.push({ t: '13:30', px: E.px, chg: E.chg, tw: E.tw, ot: E.ot });
  const av = T100 && T100.d === day && T100.m ? T100.m.avup : null, cur = D ? { hi: D.hi, lo: D.lo, px: D.px, ih: ex && ex.h, il: ex && ex.l, av } : null;
  const A = W.FLIP(I, S, cur, 1), B = W.FLIP(I, S, cur, -1), P = I.length >= 3 || (ex && ex.h != null) ? W.PTH(I.map(q => ({ t: q.t, v: q.tw })), ex, A.length ? A.map(q => q.a3) : null) : null;
  const hold = Z => { for (let i = 3; i < Z.length; i++) if (Z[i].n >= 4 && Z[i - 1].n >= 4) return Z[i].t; return null }, za = A[A.length - 1], zb = B[B.length - 1];
  const beat = L => { let w = 0, n = 0; L.forEach(x => { if (E.chg[x] != null) { n++; if (E.chg[x] >= E.tw) w++ } }); return n ? [w, n] : null };
  /* 主流／重挫：同戰情室（贏加權 2 點、六成以上上漲、成交 20 億以上；平均跌 2% 以上、六成以上下跌） */
  const G = Object.entries(LM.g).map(([k, v]) => { const cs = v[1].map(i => LC[i]).filter(x => E.chg[x] != null); if (!cs.length) return null; const c = cs.map(x => Math.max(-11, Math.min(11, E.chg[x]))); return { k: k.split('（')[0], cs, r: c.reduce((a, b) => a + b, 0) / c.length, up: c.filter(x => x > 0).length / c.length, dn: c.filter(x => x < 0).length / c.length, v: cs.reduce((a, x) => a + (E.val[x] || 0), 0) } }).filter(Boolean);
  const row = (g, s) => ({ k: g.k, r: r1(g.r), lm: g.cs.filter(x => s * E.chg[x] >= 9.5).length, s: g.cs.filter(x => s * E.chg[x] > 0).sort((a, b) => (E.val[b] || 0) - (E.val[a] || 0)).slice(0, 3).map(x => [x, nm(x), r1(E.chg[x])]) });
  const main = G.filter(g => g.r - E.tw >= 2 && g.up >= .6 && g.v >= 20).sort((a, b) => b.r - a.r), bad = G.filter(g => g.r <= -2 && g.dn >= .6).sort((a, b) => a.r - b.r);
  const T = W.STKT(I, S, cur), tk = a => ({ n: a.length, s: a.slice(0, 6).map(q => [q.x, nm(q.x), r1(q.a), r1(q.v)]) });
  return {
    d: day, tw: r2(E.tw), ot: r2(E.ot), up: list.filter(x => E.chg[x] > 0).length, dn: list.filter(x => E.chg[x] < 0).length,
    pt: P && { nm: P.nm, c: P.c, lv: P.lv, h: r2(P.h), l: r2(P.l), v: r2(P.v), m: r2(P.m), x: P.X.map(q => [q.t, q.s]), c3: P.C.slice(-3).map(q => [q.t, q.nm.split('，')[0], q.c]) },
    ln: P && P.A.length >= 10 ? P.A.map(q => [q.t, r2(q.v), r2(q.m)]) : null,
    fl: za && zb ? { dn: za.n, dt: hold(A), up: zb.n, ut: hold(B) } : null,
    hp: LM.hp && LM.hp.c ? beat(LM.hp.c) : null, t1: beat(S),
    main: main.slice(0, 5).map(g => row(g, 1)), mn: main.length, bad: bad.slice(0, 5).map(g => row(g, -1)), bn: bad.length, sd: tk(T.dn), su: tk(T.up)
  };
}
/* 盤中原始紀錄：收完盤、份數夠完整才存，已有就不重寫 */
function saveRaw(d, j) {
  const p = path.join(RAW, d + '.json.gz'); if (!j || !j.b || !j.f || j.f.length < 10 || fs.existsSync(p)) return;
  if (!j.f.some(l => l.startsWith('13:30'))) { console.log(`  ${d} 還沒收到收盤那一份，原始紀錄先不存`); return }
  const z = zlib.gzipSync(JSON.stringify({ d, b: j.b, f: j.f }), { level: 9 }); fs.writeFileSync(p, z); console.log(`  ${d} 原始紀錄已存（${j.f.length} 份，${Math.round(z.length / 1024)} KB）`);
}
/* 切換日期用：只放「那天以前」的基準，重現當天的判斷 */
let IDX = {}; try { IDX = JSON.parse(rd('data/index.json')).t } catch (e) { }
let TH = []; try { TH = JSON.parse(rd('data/top100-history.json')).days } catch (e) { }
function saveDay(d, D, ex) {
  const p = path.join(DAYD, d + '.json.gz'); if (fs.existsSync(p) && !D) return;
  const bf = Object.keys(TVH).filter(x => x < d).sort(), l5 = bf.slice(-5), val = D ? D.val : TVH[d]; if (!val || Object.keys(val).length < LC.length * .5) return;
  const pv = TH.filter(x => x.d < d), tc = {}; pv.slice(-20).forEach(x => x.top.forEach(c => { tc[c] = (tc[c] || 0) + 1 }));
  const sum = x => LC.reduce((a, c) => a + (TVH[x][c] || 0), 0), tot = l5.map(sum), b = {};
  if (l5.length) for (const k in LM.g) b[k] = r2(l5.reduce((a, x, i) => a + LM.g[k][1].reduce((q, j) => q + (TVH[x][LC[j]] || 0), 0) / tot[i] * 100, 0) / l5.length);
  const hs = { 20: (LM.nhw || {})['20'] || [], 60: (LM.nhw || {})['60'] || [], 250: LM.nh || [] }, nhw = {}, nc = {};
  for (const w in hs) { nhw[w] = hs[w].filter(z => z[0] < d); const z = hs[w].find(z => z[0] === d); if (z) nc[w] = [z[1], z[2]] }
  let mg = null; try { mg = JSON.parse(rd('digest/' + d + '.json')).mkt.mg || null } catch (e) { }
  const o = { d, pd: pv.length ? pv[pv.length - 1].d : '', c: LC.join(','), v: LC.map(c => r2(val[c]) || 0), v5: LC.map(c => l5.length ? r2(l5.reduce((a, x) => a + (TVH[x][c] || 0), 0) / l5.length) : 0), n5: l5.length,
    tw: Object.keys(IDX).filter(x => x < d).sort().slice(-250).map(x => IDX[x]), nhw, nc, tc, pt: pv.length ? pv[pv.length - 1].top : [], t1: (LM.t1 || []).filter(z => z[0] < d), tv: l5.map((x, i) => [x, r1(tot[i])]), b, hp: (LM.hp && LM.hp.c) || [], mg };
  if (D) { o.cl = { z: LC.map(c => D.px[c] || 0), y: LC.map(c => D.y[c] || 0), h: LC.map(c => D.hi[c] || 0), l: LC.map(c => D.lo[c] || 0) }; o.ix = { tw: r2(D.tw), ot: r2(D.ot), h: ex && r2(ex.h), l: ex && r2(ex.l), o: ex && r2(ex.o) } }
  fs.writeFileSync(p, zlib.gzipSync(JSON.stringify(o), { level: 9 })); console.log(`  ${d} 切換日期用的資料已存（${Math.round(fs.statSync(p).size / 1024)} KB）`);
}
(async () => {
  fs.mkdirSync(OUT, { recursive: true }); fs.mkdirSync(RAW, { recursive: true }); fs.mkdirSync(DAYD, { recursive: true });
  const s = await get(SNAP + '/snap'); let D = null, day = null;
  if (s && s.msgArray && s.msgArray.length > LC.length * .5) { D = closeOf(s); day = D.qd && D.qd.length === 8 ? D.qd.slice(0, 4) + '-' + D.qd.slice(4, 6) + '-' + D.qd.slice(6) : null }
  if (D && D.tm && D.tm < '13:24:00') { console.log('還沒收盤（報價時間 ' + D.tm + '），今天先不存'); D = null; day = null }
  let dg = []; try { dg = JSON.parse(rd('digest/index.json')) } catch (e) { }
  const miss = dg.filter(d => d >= FIRST && d !== day && !fs.existsSync(path.join(OUT, d + '.json'))), days = [...miss, ...(day ? [day] : [])];
  console.log('要做的日期：' + (days.join('、') || '沒有'));
  const lim = new Date(Date.now() - 29 * 864e5).toISOString().slice(0, 10), rest = dg.filter(d => d >= FIRST && d >= lim && d !== '2026-12-18' && !days.includes(d) && !fs.existsSync(path.join(RAW, d + '.json.gz')));
  for (const d of rest) saveRaw(d, await get(SNAP + '/day?d=' + d));      // 收盤結果做過、但原始紀錄還沒存的
  for (let i = 0; i < days.length; i++) {
    const d = days[i], J = await get(SNAP + '/day?d=' + d), F = parseDay(J); saveRaw(d, J); let ex = null;
    if (d === day) { const q = await get(LIVE + '/?ex_ch=tse_t00.tw'), m = q && (q.msgArray || [])[0], y = m && parseFloat(m.y), p = v => { const x = parseFloat(v); return x > 0 && y > 0 ? (x / y - 1) * 100 : null }; if (m && m.d === day.replace(/-/g, '')) ex = { h: p(m.h), l: p(m.l), o: p(m.o) } }
    if (d === day) try { saveDay(d, D, ex) } catch (e) { console.log('  切換日期資料失敗：' + e.message) }
    let o = null; try { o = build(d, F, d === day ? D : null, ex) } catch (e) { console.log('  計算失敗：' + e.message) }
    if (!o) { console.log(`[${i + 1}/${days.length}] ${d} 資料不足，跳過`); continue }
    fs.writeFileSync(path.join(OUT, d + '.json'), JSON.stringify(o));
    const p = path.join(R, 'digest', d + '.json'); if (fs.existsSync(p)) { const h = JSON.parse(fs.readFileSync(p, 'utf8')); h.war = o; fs.writeFileSync(p, JSON.stringify(h)) }
    console.log(`[${i + 1}/${days.length}] ${d} 完成：${o.pt ? o.pt.nm : '—'}，盤中 ${F.length} 份，主流 ${o.mn}、重挫 ${o.bn}`);
  }
  for (const d of dg.filter(x => x >= FIRST && x !== day)) try { saveDay(d, null, null) } catch (e) { console.log(`  ${d} 切換日期資料失敗：${e.message}`) }
  const has = (a, d) => fs.existsSync(path.join(a, d + '.json.gz')), one = d => !!JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(DAYD, d + '.json.gz')))).cl;
  const L = fs.readdirSync(DAYD).filter(f => /^\d{4}-\d\d-\d\d\.json\.gz$/.test(f)).map(f => f.slice(0, 10)).filter(d => has(RAW, d) || one(d)).sort().reverse().map(d => [d, has(RAW, d) ? 1 : 0]);
  fs.writeFileSync(path.join(R, 'data', 'intraday', 'index.json'), JSON.stringify(L)); console.log('戰情室可切換的日期：' + L.map(z => z[0] + (z[1] ? '' : '（只有收盤）')).join('、'));
})().catch(e => { console.error(e); process.exit(1) });
