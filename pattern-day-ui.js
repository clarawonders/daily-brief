/* 型態篩選頁的主畫面：合併名單（每檔只出現一次，符合的型態用標籤）、追蹤、題材雷達。畫在 shadow DOM 裡，樣式不會和 pattern.html 互相影響。
   核心策略、慣性改變的資料：pattern-day.js（scripts/pattern_day.py 每天產生，加密，用解鎖後存的 pat-pw 解開）。
   週線大底、均線糾結、低基期由 pattern.html 的 PAT 提供；它們的篩選列、說明和點開後的內容放在 <slot>，留在外層頁面。
   PDUI(容器, PAT, 換頁時的回呼) 回傳 {go 換頁, re 重畫, to 打開並捲到某一檔}。 */
window.PDUI=(host,PAT,nav)=>{
const root=host.attachShadow({mode:'open'}),RT=document.documentElement,dk=()=>host.toggleAttribute('dk',RT.dataset.t==='dark');dk();const mo=new MutationObserver(dk);mo.observe(RT,{attributes:true,attributeFilter:['data-t']});
root.innerHTML=`<style>
:host{display:block;--ink:var(--tx);--ma:light-dark(#c07a00,#f0b440);--yr:light-dark(#a13fb0,#e58af2);--hf:light-dark(#0b8f9e,#4fd3df);color:var(--ink);font:16px/1.6 "Noto Sans TC","PingFang TC","Microsoft JhengHei",system-ui,sans-serif;font-variant-numeric:tabular-nums;color-scheme:light}
:host([dk]){color-scheme:dark}
*{box-sizing:border-box;min-width:0}[hidden]{display:none!important}
button,input{font:inherit;color:inherit}button{cursor:pointer;background:none;border:0 solid;min-height:44px;padding:0}
:focus-visible{outline:2px solid var(--ac);outline-offset:2px}
.u{color:var(--up)}.d{color:var(--dn)}.mu{color:var(--mu)}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}

#mix{margin-top:10px}#mk{font-size:15px;margin:0 0 10px}#mk b{font-size:19px}
.ty{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 12px}.ty button{border:1px solid var(--ln);border-radius:999px;padding:0 15px;min-height:40px;font-size:15px;font-weight:700;color:var(--mu);white-space:nowrap}.ty button[aria-pressed=true]{background:var(--hv);border-color:var(--hv);color:var(--pn)}.ty em{font-style:normal;font-weight:500;margin-left:5px}
.tgs{margin-top:3px}.tgs u{text-decoration:none;display:inline-block;font-size:12.5px;font-weight:700;line-height:1.6;color:var(--ac);background:color-mix(in srgb,var(--ac) 11%,transparent);border-radius:6px;padding:0 7px;margin:0 5px 2px 0;white-space:nowrap}


.bar{display:flex;flex-wrap:wrap;gap:0 20px;align-items:center}
.days{display:flex}.days button{padding:0 11px;color:var(--mu)}.days button[aria-pressed=true]{color:var(--ink);font-weight:800;box-shadow:inset 0 -3px var(--ac)}
.fl{display:flex;flex-wrap:wrap}.fl label{display:inline-flex;align-items:center;gap:7px;min-height:44px;margin-right:16px;cursor:pointer}
input[type=checkbox]{appearance:none;width:22px;height:22px;margin:0;border:2px solid light-dark(#aab3cb,#55628a);border-radius:6px;background:var(--pn);display:inline-grid;place-content:center;cursor:pointer;flex:none}
input[type=checkbox]:checked{background:var(--ac);border-color:var(--ac)}input[type=checkbox]:checked::after{content:"";width:6px;height:11px;border:solid light-dark(#fff,#080c17);border-width:0 2.5px 2.5px 0;transform:translateY(-1px) rotate(42deg)}
#grp{margin:4px 0 14px;font-size:15px;line-height:1.5}#grp button{padding:0 10px 0 0;min-height:36px;color:var(--ac)}#grp button[aria-pressed=true]{font-weight:800;text-decoration:underline;text-underline-offset:5px}
.two{display:grid;gap:18px}@media(min-width:960px){.two{grid-template-columns:1fr 1fr;align-items:start}}
section.z{background:var(--pn);border:1px solid var(--ln);border-radius:12px;padding:14px 16px 6px}
h2{font-size:20px;margin:0;line-height:1.3}h2 small{font-weight:400;font-size:15px;color:var(--mu);margin-left:6px}.why{margin:2px 0 8px;font-size:14px;color:var(--mu)}
.r{border-top:1px solid var(--ln)}
.h{display:grid;grid-template-columns:34px minmax(0,1fr) 96px 78px;gap:0 10px;align-items:center;padding:9px 0}
.ck{display:grid;place-items:center start;min-height:44px;cursor:pointer}
.nm{display:block;width:100%;text-align:left;padding:0;line-height:1.35}.nm b{font-size:17px}.nm i{font-style:normal;color:var(--mu);font-size:14px;margin-left:6px}.nm span{display:block;font-size:14px;color:var(--mu)}
.nm span span.u{color:var(--up)}.nm span span.d{color:var(--dn)}.nm em{font-style:normal;color:var(--up);font-weight:700}
.h svg{width:96px;height:40px;display:block}
.sl{text-align:right;line-height:1.25;font-size:13px;color:var(--mu)}.sl b{display:block;font-size:18px;color:var(--ink)}.sl b.far{color:var(--mu);font-weight:400}
.hl{grid-column:2/-1;margin:2px 0 0;font-size:14px;color:var(--mu);line-height:1.45;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}.hl b{color:var(--ac);font-weight:700}.nw{margin:0 0 14px;font-size:15px}.nw h4{margin:0 0 4px;font-size:15px}.nw ul{margin:0 0 10px;padding:0;list-style:none}.nw li{padding:4px 0;line-height:1.5}.nw a{color:inherit}.nw small{color:var(--mu);font-size:13px}.nw p{margin:0 0 10px;color:var(--mu)}.x{padding:0 0 14px}.x svg{width:100%;height:270px;display:block;touch-action:pan-y}
.x dl{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px 16px;margin:10px 0;font-size:14px}.x dt{color:var(--mu)}.x dd{margin:0;font-size:16px;font-weight:700}
.x .tg>span:first-child{white-space:nowrap;flex:none}.x dl .wd{grid-column:1/-1}.x h5{margin:12px 0 0;font-size:14px;color:var(--mu);font-weight:700}.x .also{margin:8px 0 0;font-size:14px;color:var(--mu)}.x .also .tgs{display:inline}.x .tg{display:flex;align-items:center;gap:4px;justify-content:space-between}.x .tg button{padding:0 12px;color:var(--mu)}.x .tg button[aria-pressed=true]{color:var(--ac);font-weight:800}
.ro{font-size:13px;color:var(--mu);text-align:right}
.tx{width:100%;min-height:44px;border:1px solid var(--ln);border-radius:8px;background:var(--bg);padding:8px 12px;font-size:16px}
.more{width:100%;color:var(--ac);border-top:1px solid var(--ln)}
.none{padding:14px 0;color:var(--mu);border-top:1px solid var(--ln)}
@media(max-width:480px){#grp{display:flex;overflow-x:auto;white-space:nowrap;align-items:center}#grp>*{flex:none}.fl label{margin-right:12px;gap:6px;font-size:15px}.h{grid-template-columns:28px minmax(0,1fr) 44px 64px;gap:0 6px}.h svg{width:44px}.sl b{font-size:16px;letter-spacing:-.3px}.x svg{height:240px}}


.sum{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:4px 0 18px}.sum div{font-size:14px;color:var(--mu)}.sum b{display:block;font-size:30px;line-height:1.2;color:var(--ink)}
.add{display:flex;gap:10px;margin:0 0 18px;flex-wrap:wrap}.add input{flex:1 1 220px;width:auto;background:var(--pn)}.add button,#lf button{background:var(--ac);color:light-dark(#fff,#080c17);border-radius:8px;padding:0 20px;font-weight:700}
.pk{display:grid;grid-template-columns:minmax(0,1fr) auto 44px;gap:2px 14px;align-items:center;padding:10px 0;border-top:1px solid var(--ln)}.pk b{font-size:17px}.pk .n{font-size:14px;color:var(--mu)}.pk .pc{font-size:19px;font-weight:700;text-align:right}.pk .pc small{display:block;font-size:13px;font-weight:400;color:var(--mu)}.pk .rm{color:var(--mu);font-size:14px}
.wf{flex-wrap:wrap}.wf #wc{width:84px;flex:none}.wf #wd{width:150px;flex:none}.wf #wn{flex:1 1 240px}.wt{padding:12px 0;border-top:1px solid var(--ln)}.wt .a{display:flex;justify-content:space-between;gap:12px;align-items:baseline}.wt b{font-size:17px}.wt .s{font-weight:700;font-size:15px;white-space:nowrap}.wt .s.g{color:var(--ac)}.wt p{margin:3px 0;font-size:15px;line-height:1.5}.wt .m{font-size:14px;color:var(--mu)}.wt i{font-style:normal;font-size:13px;color:var(--ac);background:color-mix(in srgb,var(--ac) 12%,transparent);border-radius:6px;padding:1px 7px;margin-right:5px;white-space:nowrap}.wt button{white-space:nowrap;flex:none;color:var(--mu);font-size:14px;min-height:32px}.wt button.k{color:var(--ac);font-weight:700}
.hb{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 14px;padding:10px 0;border-top:1px solid var(--ln);width:100%;text-align:left}.hb b{font-size:17px}.hb span{font-size:14px;color:var(--mu)}.hb .pc{font-size:18px;text-align:right}
#ftg{display:none}@media(max-width:760px){#ftg{display:block;width:100%;text-align:left;color:var(--ac);font-weight:700;font-size:15px}#ftg[aria-expanded=false]+.fl{display:none}.ty{gap:6px}.ty button{padding:0 11px;min-height:38px;font-size:14px}}
.rd{padding:12px 0;border-top:1px solid var(--ln)}.rd .a{display:flex;justify-content:space-between;gap:0 12px;align-items:center;flex-wrap:wrap}.rd b{font-size:17px}.rd .nw1{color:var(--up);font-weight:700;font-size:14px;margin-left:8px}.rd p{margin:3px 0;font-size:15px;line-height:1.55}.rd p a{color:inherit;text-decoration:none}.rd p a:hover{text-decoration:underline}.rd p small{color:var(--mu);font-size:13px}.rd .g{display:flex;gap:14px;font-size:14px;color:var(--mu);align-items:center}.rd .g a{color:var(--ac);font-weight:700;text-decoration:none;min-height:44px;display:inline-flex;align-items:center}
</style><p id="no" class="mu">讀取名單…</p><div id="app" hidden>
<div class="ty" id="ty"></div>
<p id="er" class="mu" role="status" hidden></p>
<div id="v-list"><div id="v-core">
<p class="why">低點墊高、拉回變淺、比七成股票強，離年線不遠</p>
<div class="bar"><div class="days" id="days"></div><button id="ftg" aria-expanded="false" aria-controls="flt"></button><div class="fl" id="flt"><label><input type="checkbox" id="f-near" checked>離季線 10% 內</label><label><input type="checkbox" id="f-wq" checked>週線漂亮</label><label><input type="checkbox" id="f-y3" checked>720 日線上</label><label><input type="checkbox" id="f-rv">營收沒衰退</label><label><input type="checkbox" id="f-hi">★ 營收創 13 個月新高</label><label><input type="checkbox" id="f-base">打底 40 週以上</label><label><input type="checkbox" id="f-stop">停損 5% 內</label></div></div>
<p id="mk"></p><div id="grp"></div>
<div class="two"><section class="z"><h2>放量轉強<small id="n-h"></small></h2><p class="why">近 5 日有放量長紅</p><div id="z-h"></div></section>
<section class="z"><h2>量縮等待<small id="n-q"></small></h2><p class="why">近 3 日均量低於 50 日均量</p><div id="z-q"></div></section></div>
<p class="mu" id="oth" style="font-size:14px"></p>
</div>
<div id="v-mix" hidden><slot id="s-top"></slot><div id="mix"></div><slot id="s-bot"></slot></div></div>
<div id="v-log" hidden><slot name="log"></slot></div>

<div id="v-mine" hidden>
<div class="sum" id="sum"></div>
<form class="add" id="addf"><input class="tx" id="addc" inputmode="numeric" maxlength="4" placeholder="程式沒列、但我看上的：輸入代號" aria-label="股票代號"><button>加入</button></form>
<p id="syn" class="mu" style="font-size:14px;margin:0 0 4px"></p><p id="msg" class="mu" role="status" style="font-size:14px"></p>
<section class="z"><div id="mine"></div></section></div>

<div id="v-wat" hidden>
<form class="add wf" id="wf"><input class="tx" id="wc" inputmode="numeric" maxlength="4" placeholder="代號" aria-label="股票代號"><input class="tx" id="wd" type="date" aria-label="法說或消息日期"><input class="tx" id="wn" maxlength="80" placeholder="一句話利多，貼新聞標題就好" aria-label="利多"><button>加入觀察</button></form>
<p id="wm" class="mu" role="status" style="font-size:14px;margin:0 0 6px">利多出來先不追：等量縮、守住起漲價，再轉強才看買點。</p>
<section class="z"><h2>我的觀察<small id="n-wat"></small></h2><div id="wat"></div></section>
<section class="z"><h2>一看就懂的利多<small id="n-str"></small></h2><p class="why">近 14 天的新聞和公告裡，標題有翻倍、訂單滿、大幅成長這類字眼的。只看字面，真假和漲多了沒要自己判斷</p><div id="str"></div></section></div>

<div id="v-rad" hidden><section class="z" style="margin-bottom:18px"><h2>新名詞<small id="n-nw"></small></h2><p class="why">近 10 天第一次出現在新聞、文字雲的技術或材料名詞，當天就列，開盤前更新。沒驗證過會不會漲，先看懂是什麼、哪些台股有關</p><div id="nww"></div></section><div class="days" id="rdays" style="margin-bottom:10px"></div><section class="z"><h2>放量長紅的題材<small id="n-rad"></small></h2><p class="why">題材裡有股票漲 7% 以上、量兩倍的長紅。點「一年」看搜尋熱度有沒有明顯高過平常，有才值得研究。標「季線下」的很少走遠，★＝近 3 個月營收創過 13 個月新高，過去這種長紅後續較好。這不是買點，買點還是看型態</p><div id="rad"></div></section><section class="z" id="cluz" style="margin-top:18px" hidden><h2>名單外，一起漲的股票<small id="n-clu"></small></h2><p class="why">近一個月走勢同步、最近一起大漲，但網站題材名單沒收錄。也可能只是巧合，確認是同一個題材就告訴 Claude 加進名單</p><div id="clu"></div></section></div>
</div>`;
const $=i=>root.getElementById(i),E=s=>String(s??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt()+';'),sg=(v,n=1)=>(v>0?'+':'')+v.toFixed(n)+'%',cl=v=>v>0?'u':v<0?'d':'';
let L,K=null,PX=null,PXT='',day,grp='',open={},mode={},all={},cur='list',key='ma',mre=false;
const nm=c=>L.nm[c]?.[0]||PAT.name(c)||PX?.n[c]?.[4]||c,ind=c=>L.nm[c]?.[1]||'',md=d=>+d.slice(5,7)+'/'+ +d.slice(8);
const id=(d,c)=>d+'_'+c,last=c=>{const a=PX?.c[c];return a?a[PX.dates.length-1]||null:null},at=(c,d)=>PX?.c[c]?.[PX.dates.indexOf(d)]||null;
const D=()=>L.days.find(x=>x.d===day);
const CD=()=>L.days.at(-1),coreM=()=>new Map(CD().l.filter(x=>x.z!=='o'&&pass(x)).map(x=>[x.c,x]));
const near=x=>!$('f-near').checked||x.di<=10;
const rvb=c=>L.rv?.[c]&&L.rv[c][0]<0,rvt=c=>{const r=L.rv?.[c];if(!r)return'';const v=r[0];return v<0?`<span class="d" style="display:inline">營收衰退 ${Math.round(-v)}%</span>${r[4]>=0?`，但<b style="font-size:inherit;color:var(--up)">★ ${r[4]?'近 3 個月':'最新月'}創${r[3]>1?'兩年':' 13 個月'}新高</b>`:''}`:`<span${v>=15?' class="u"':''} style="display:inline">營收 +${v>=1000?'999':Math.round(v)}%</span>${r[2]>=3?`，連 ${r[2]} 月成長`:''}${r[1]>=5&&v>=15?'、加速':''}${r[4]>=0?`、<b style="font-size:inherit;color:var(--up)">★ ${r[4]?'近 3 個月':''}創${r[3]>1?'兩年':' 13 個月'}新高</b>`:''}`},rhi=c=>L.rv?.[c]?.[4]>=0;
const pass=x=>(!$('f-rv').checked||!rvb(x.c))&&(!$('f-hi').checked||rhi(x.c))&&pas0(x);
const pas0=x=>near(x)&&(!$('f-wq').checked||!x.wq||x.wq.length<3||x.wq[2]<=40&&!(x.wq[0]<-18&&x.wq[1]<-1))&&(!$('f-y3').checked||x.d3==null||x.d3>0)&&(!$('f-base').checked||x.wb>=40)&&(!$('f-stop').checked||x.st[2]>=-5);
const FU={r:'籌資公告中',y:'籌資留意',w:'財務資料不足'};
const fu=c=>{const f=L.fu[c];if(!f)return null;return f[0]==='r'?FU.r:f[0]==='w'?FU.w:f[1].length>=5?'籌資風險高':FU.y};

function spark(c){const k=K?.[c];if(!k||!k.d.some(Boolean))return'';const a=k.d.slice(-60),v=a.flatMap(x=>x?[x[3],x[6]].filter(y=>y!=null):[]);if(!v.length)return'';const lo=Math.min(...v),hi=Math.max(...v),X=i=>(i/59*94+1).toFixed(1),Y=p=>(38-(p-lo)/(hi-lo||1)*36).toFixed(1);
const ln=(j)=>a.map((x,i)=>x&&x[j]!=null?X(i)+','+Y(x[j]):'').filter(Boolean).join(' ');
return`<polyline points="${ln(6)}" fill="none" stroke="var(--ma)" stroke-width="1.3"/><polyline points="${ln(3)}" fill="none" stroke="var(--ac)" stroke-width="1.8"/>`}

function chart(el,c,st){const k=K?.[c],wk=mode[c]==='w';if(!k){el.innerHTML='';return}
const W=el.clientWidth||320,H=el.clientHeight||270,a=wk?k.w:k.d,n=a.length,pr=46,ch=wk?H-20:H-72,v=[];a.forEach(x=>{if(x)v.push(x[1],x[2]);if(x&&!wk){if(x[6]!=null)v.push(x[6]);if(x[7]!=null)v.push(x[7]);if(x[8]!=null)v.push(x[8])}});if(st)v.push(st);
const lo=Math.min(...v),hi=Math.max(...v),pad=(hi-lo)*.05||1,Y=p=>6+(hi+pad-p)/(hi-lo+2*pad)*(ch-6),s=(W-pr)/n,X=i=>s*(i+.5),bw=Math.max(1.4,s*.62),mv=wk?1:Math.max(1,...a.map(x=>x?x[4]:0));
let g='';for(let i=1;i<4;i++){const p=lo+(hi-lo)*i/4;g+=`<line x1="0" x2="${W-pr}" y1="${Y(p)}" y2="${Y(p)}" stroke="var(--ln)"/><text x="${W-pr+6}" y="${Y(p)+4}" font-size="12" fill="var(--mu)">${p>=100?Math.round(p):p.toFixed(1)}</text>`}
const ds=wk?L.wd:L.kd;let pm='';ds.forEach((d,i)=>{const m=wk?d.slice(0,4)+(+d.slice(5,7)>6?'b':'a'):d.slice(0,7);if(m!==pm){if(pm&&X(i)<W-pr-26)g+=`<text x="${X(i)}" y="${H-4}" font-size="12" fill="var(--mu)">${wk?d.slice(2,4)+'/'+ +d.slice(5,7):+d.slice(5,7)+'月'}</text>`;pm=m}});
a.forEach((x,i)=>{if(!x)return;const pc=a[i-1]?.[3],o=x[0],up=o!=null?x[3]>=o:(pc==null||x[3]>=pc),col=up?'var(--up)':'var(--dn)';g+=`<line x1="${X(i)}" x2="${X(i)}" y1="${Y(x[1])}" y2="${Y(x[2])}" stroke="${col}"/>`;
if(o!=null)g+=`<rect x="${X(i)-bw/2}" y="${Y(Math.max(o,x[3]))}" width="${bw}" height="${Math.max(1,Math.abs(Y(o)-Y(x[3])))}" fill="${col}"/>`;else g+=`<line x1="${X(i)-bw/2}" x2="${X(i)+bw/2}" y1="${Y(x[3])}" y2="${Y(x[3])}" stroke="${col}" stroke-width="2"/>`;
if(!wk)g+=`<rect x="${X(i)-bw/2}" y="${H-20-x[4]/mv*42}" width="${bw}" height="${x[4]/mv*42}" fill="${col}" opacity=".45"/>`});
const ln=(j,col)=>`<polyline points="${a.map((x,i)=>x&&x[j]!=null?X(i).toFixed(1)+','+Y(x[j]).toFixed(1):'').filter(Boolean).join(' ')}" fill="none" stroke="${col}" stroke-width="1.6"/>`;
if(!wk)g+=ln(7,'var(--yr)')+ln(8,'var(--hf)')+ln(5,'var(--ac)')+ln(6,'var(--ma)');else for(const[w,col]of[[60,'var(--yr)'],[20,'var(--hf)'],[13,'var(--ma)']]){const p=[];a.forEach((_,i)=>{const q=a.slice(Math.max(0,i-w+1),i+1).filter(Boolean);if(i>=w-1&&q.length)p.push(X(i).toFixed(1)+','+Y(q.reduce((t,x)=>t+x[3],0)/q.length).toFixed(1))});g+=`<polyline points="${p.join(' ')}" fill="none" stroke="${col}" stroke-width="1.6"/>`}
if(st)g+=`<line x1="0" x2="${W-pr}" y1="${Y(st)}" y2="${Y(st)}" stroke="var(--ink)" stroke-dasharray="5 4"/><text x="4" y="${Y(st)-5}" font-size="12" fill="var(--ink)">停損 ${st}</text>`;
el.setAttribute('viewBox',`0 0 ${W} ${H}`);el.innerHTML=g;
const ro=el.parentNode.querySelector('.ro'),base=wk?'橘 季線　青 20 週　紫 60 週':'藍 20 日　橘 季線　青 半年線　紫 年線';ro.textContent=base;
el.onpointermove=e=>{const b=el.getBoundingClientRect(),i=Math.min(n-1,Math.max(0,Math.floor((e.clientX-b.left)/s))),x=a[i];if(x)ro.textContent=`${ds[i].slice(5).replace('-','/')}　高 ${x[1]}　低 ${x[2]}　收 ${x[3]}`};el.onpointerleave=()=>ro.textContent=base}

const cp=(c,n)=>typeof CPX!=='undefined'?CPX.line(c,n):'',cpx=n=>typeof CPX!=='undefined'?CPX.px(n):'';
function row(x){const k=id(day,x.c),op=open[x.c],f=fu(x.c),s=x.st[2],w=x.a===0?'今天放量':x.a?`${x.a} 天前放量`:`量剩 ${x.v}%`;
return`<div class="r" data-c="${x.c}"><div class="h"><label class="ck"><input type="checkbox" id="k-${x.c}" data-k="${x.c}" data-d="${day}" ${on(k)?'checked':''} aria-label="勾選 ${E(nm(x.c))}"></label><button class="nm" data-o="${x.c}" aria-expanded="${!!op}"><b>${E(nm(x.c))}</b><i>${x.c}</i><span>${E(ind(x.c)||'未分類')}・${w}${f?`・<em>${f}</em>`:''}${x.wq?.[3]>16?'・波動偏高':''}</span>${rvt(x.c)?`<span>${rvt(x.c)}</span>`:''}${day===CD().d?tags(x.c,'day'):''}</button><svg viewBox="0 0 96 40" aria-hidden="true" data-s="${x.c}">${spark(x.c)}</svg><div class="sl"><b class="${s<-5?'far':''}">${s.toFixed(1)}%</b>停損</div>${cp(x.c)?`<div class="hl">${cp(x.c)}</div>`:''}<div class="hl" data-hl="${x.c}" hidden></div></div>${op?uni(x.c,'day',{d:day}):''}</div>`}
/* 點開一檔：每檔、每份名單都用同一個版面（py 2026-12-31）。一張圖 → 價位 → 基本面 → 也符合哪些名單 → 新聞（外層頁面的 slot）。沒有的寫「—」 */
function uni(c,k,z){const kk=K[c],I=PAT.num(c),newest=day===CD().d,b=kk?.d.at(-1),x=D()?.l.find(y=>y.c===c),p=(newest?I.z:0)||x?.p||b?.[3]||last(c),f=L.fu[c],r=L.rv?.[c],v=(t,a,s)=>`<div${t==='籌資'?' class="wd"':''}><dt>${t}</dt><dd>${a==null||a===''?'—':a}${s?`　<span class="mu" style="font-weight:400;font-size:14px">${s}</span>`:''}</dd></div>`,
q=(newest?I.q:null)??x?.di??(b?.[6]?(b[3]/b[6]-1)*100:null),st=p?p*.95:null,pr=a=>a==null?null:a>=1000?Math.round(a).toLocaleString():a>=100?a.toFixed(1):a.toFixed(2),lv=a=>[pr(a?.[1]),a&&p?sg((a[1]/p-1)*100):''],s=lv(newest?I.sup:null),h=lv(newest?I.res:null),n=on(id(z.d,c))&&P[id(z.d,c)].n||'';
return`<div class="x">${kk?`<div class="tg"><span><button data-m="d" aria-pressed="${mode[c]!=='w'}">日線</button><button data-m="w" aria-pressed="${mode[c]==='w'}">週線</button></span><span class="ro"></span></div><svg data-g="${c}" data-st="${st?st.toFixed(2):''}" role="img" aria-label="${E(nm(c))} K 線圖"></svg>`:I.sp?`<div class="tg"><span class="mu" style="font-size:14px">近一年收盤（這檔沒有 K 線資料）</span></div><svg viewBox="0 0 96 40" preserveAspectRatio="none" role="img" aria-label="${E(nm(c))} 收盤走勢"><g style="vector-effect:non-scaling-stroke">${sp2(I.sp).replace('/>',' vector-effect="non-scaling-stroke"/>')}</g></svg>`:'<p class="mu" style="margin:4px 0 8px;font-size:14px">K 線只附最新一天的名單</p>'}
<h5>價位</h5><dl>${v('收盤',pr(p))}${v('離季線',q==null?null:`<span class="${q>10?'u':''}">${sg(q)}</span>`,q>10?'已拉開':'')}${v('停損 5%',pr(st))}${v('支撐',...s)}${v('壓力',...h)}${v('離一年高',I.dd==null?null:sg(I.dd,0))}</dl>
<h5>基本面</h5><dl>${v('近 3 個月營收',r?`<span class="${cl(r[0])}">${sg(r[0],0)}</span>`:null,r&&r[2]>=2?`連 ${r[2]} 月成長`:'')}${v('營收創 13 個月新高',r&&r[4]>=0?`<span class="u">★ ${r[4]?'近 3 個月':'最新月'}</span>`:r?'沒有':null)}${v('籌資',f&&fu(c)?`<span class="u">${fu(c)}</span>`:'沒有警示',f&&f[1].length?f[1].map(E).join('、'):'')}</dl>
${newest&&tags(c,k)?`<p class="also">也符合　${tags(c,k)}</p>`:''}<input class="tx" style="margin-top:10px" id="n-${c}" data-n="${c}" data-d="${z.d}" data-z="${z.z||''}" value="${E(n)}" placeholder="看上它的理由（打字就會一起勾選）" aria-label="理由">
${newest?`<slot name="x-${c}"></slot>`:`<div class="nw" data-nw="${c}"></div>`}</div>`}
const share=g=>{const m=L.mem[g]||99;return cnt[g]/m};let cnt={};
const ftg=()=>{const n=root.querySelectorAll('#flt input:checked').length,o=$('ftg').getAttribute('aria-expanded')==='true';$('ftg').textContent=`篩選條件（已勾 ${n} 項）${o?'▴':'▾'}`};$('ftg').onclick=e=>{e.stopPropagation();$('ftg').setAttribute('aria-expanded',$('ftg').getAttribute('aria-expanded')!=='true');ftg()};
/* 核心策略的排序：同產業成群、營收創高、打底久、停損近、比較強 */
function ord(a){cnt={};a.forEach(x=>{const g=ind(x.c);if(g)cnt[g]=(cnt[g]||0)+1});
const gs=Object.keys(cnt).filter(g=>cnt[g]>=3&&L.mem[g]).sort((x,y)=>share(y)-share(x));
const rank=x=>{const g=ind(x.c),i=gs.slice(0,6).indexOf(g);return[i<0?9:i,rhi(x.c)?0:1,x.wb>=40?0:1,x.st[2]>=-5?0:1,-x.rs]};
const so=(x,y)=>{const p=rank(x),q=rank(y);for(let i=0;i<5;i++)if(p[i]!==q[i])return p[i]-q[i];return 0};return{gs,so}}
function list(){ftg();ty();const d=D(),a=d.l.filter(pass),{gs,so}=ord(a);if(grp&&!cnt[grp])grp='';
$('grp').innerHTML=gs.length?'<span class="mu">同產業成群　</span>'+gs.slice(0,6).map(g=>`<button data-gr="${E(g)}" aria-pressed="${grp===g}">${E(g)} ${cnt[g]} 檔（${Math.round(share(g)*100)}%）</button>`).join(''):'';
for(const z of['h','q']){const r=a.filter(x=>x.z===z&&(!grp||ind(x.c)===grp)).sort(so),n=all[z]?r.length:8;$('n-'+z).textContent=r.length+' 檔';$('z-'+z).innerHTML=(r.slice(0,n).map(row).join('')||'<div class="none">這天沒有符合的股票</div>')+(r.length>n?`<button class="more" data-all="${z}">再看 ${r.length-n} 檔</button>`:'')}
const hid=$('f-rv').checked?d.l.filter(x=>rvb(x.c)&&pas0(x)):[],o=a.filter(x=>x.z==='o');$('oth').textContent=o.length?`另有 ${o.length} 檔型態符合，但量沒有放大也沒有縮：${o.map(x=>nm(x.c)+(x.wq?.[3]>16?'（波動偏高）':'')).join('、')}`:'';if(hid.length)$('oth').textContent+=`${o.length?'。':''}營收衰退、先不列的 ${hid.length} 檔：${hid.map(x=>nm(x.c)).join('、')}`;
$('days').innerHTML=L.dates.map(x=>`<button data-d="${x}" aria-pressed="${x===day}">${md(x)}</button>`).join('');
const b=d.tw>=d.q;$('mk').hidden=!d.tw||typeof T100!=='undefined'&&d.d===T100.d&&!!T100.wb?.mk;/* 最新一天的大盤已寫在頁首；切到前幾天才顯示那天的 */if(d.tw)$('mk').innerHTML=`${md(d.d)} 加權 <b>${Math.round(d.tw).toLocaleString()}</b> <span class="${cl(d.chg)}">${sg(d.chg,2)}</span>　<b class="${b?'u':'d'}" style="font-size:16px">季線${b?'上':'下'}</b>　離 60 日高 ${d.hi}%`;
draw()}

/* ---- 合併名單 ---- */
/* 慣性改變：12/28 py 說篩選標準還差很多，先不顯示（資料照算）。調好後 HAB 改 true，pattern.html 的 TB 也把 'hab' 加回去 */
const HAB=false;
const GR={list:['ma','all','day','wb','pos'].concat(HAB?['hab']:[]),track:['mine','wat','log'],rad:['rad']},KN={all:'全部',day:'核心策略',wb:'週線大底',ma:'均線糾結',pos:'低基期',hab:'慣性改變',mine:'我勾的',wat:'法說觀察',log:'篩選紀錄'},ZC={w:'週線大底',m:'均線糾結',l:'低基期',b:'慣性改變',h:'放量轉強',q:'量縮等待'},KZ={wb:'w',ma:'m',pos:'l',hab:'b'};
const habM=()=>new Map(L.hab.filter(x=>x.on).map(x=>[x.c,x])),habT=x=>`${md(x.d)} 站上${x.ln}，之前被擋 ${x.n} 次・強過 ${x.rs??'—'}% 股票${x.tv<.5?'・成交很少':''}`;
function tags(c,skip){const x=coreM().get(c),h=habM().get(c),a=[];if(x)a.push(['day','核心・'+(x.z==='h'?'放量':'量縮')]);for(const k of['wb','ma','pos'])if(PAT.has[k].has(c))a.push([k,KN[k]]);if(h)a.push(['hab','站上'+h.ln]);const b=a.filter(t=>t[0]!==skip);return b.length?`<span class="tgs">${b.map(t=>`<u>${t[1]}</u>`).join('')}</span>`:''}
/* 全部：依核心、週線大底、均線、低基期、慣性改變的順序，每檔只放在第一個符合的那組 */
function allSec(){const seen=new Set(),tk=a=>a.filter(c=>!seen.has(c)&&seen.add(c)),a=[...coreM().values()],{so}=ord(a),o=[];
o.push({k:'day',t:'核心策略',w:'放量轉強排前面，接著是量縮等待',c:tk(['h','q'].flatMap(z=>a.filter(x=>x.z===z).sort(so)).map(x=>x.c))});
for(const[k,w]of[['wb','離季線 −2%～+4%，打底半年以上'],['ma','均線靠在一起，剛站上'],['pos','一年漲得少，最近轉強']])o.push({k,t:KN[k],w,c:tk(PAT.base(k))});
o.push({k:'hab',t:KN.hab,w:'近 5 日站上過去一年擋過它至少兩次的長均線',c:tk([...habM().keys()])});return o.filter(g=>g.c.length).map(g=>{const d=nOf(g.k)-g.c.length;return d?{...g,w:g.w+`。另有 ${d} 檔已列在前面`}:g})}
const nOf=k=>k==='all'?new Set([...coreM().keys(),...PAT.has.wb,...PAT.has.ma,...PAT.has.pos,...habM().keys()]).size:k==='day'?coreM().size:k==='hab'?habM().size:PAT.has[k]?.size;
const gOf=k=>Object.keys(GR).find(g=>GR[g].includes(k));
/* 名單預設只看均線糾結（py 2026-12-31：之前的就夠用），其他名單收在「更多名單」；正在看其他名單時自動展開 */
function ty(){const g0=GR[gOf(key)],L1=cur==='list'&&g0.includes('ma'),op=mre||key!=='ma',g=L1&&!op?['ma']:g0;$('ty').hidden=g0.length<2;$('ty').innerHTML=g.map(k=>{const n=cur==='list'?nOf(k):null;return`<button data-ky="${k}" aria-pressed="${k===key}">${KN[k]}${n==null?'':`<em>${n}</em>`}</button>`}).join('')+(L1&&key==='ma'?`<button data-mo="1" aria-expanded="${op}">${op?'收起':'更多名單'}</button>`:'')}
const sp2=a=>{const v=(a||[]).filter(x=>x!=null);if(v.length<2)return'';const lo=Math.min(...v),hi=Math.max(...v);return`<polyline points="${a.map((x,i)=>x==null?'':(i/(a.length-1)*94+1).toFixed(1)+','+(38-(x-lo)/(hi-lo||1)*36).toFixed(1)).filter(Boolean).join(' ')}" fill="none" stroke="var(--ac)" stroke-width="1.8"/>`};
function row2(c,k){const x=coreM().get(c),h=L.hab.find(y=>y.c===c),i=PAT.info(c,k),d=x?CD().d:PAT.d,op=open[c],n=E(nm(c)),f=L.fu[c]?fu(c):i?.fz,rv=x||L.rv?.[c]?rvt(c):i?.rv||'';
const s=k==='day'&&x?(x.a===0?'今天放量':x.a?`${x.a} 天前放量`:`量剩 ${x.v}%`):k==='hab'&&h?habT(h):i?.s||'',v=k==='hab'&&h?(h.p/h.p0-1)*100:null,q=x&&k==='day'?x.st[2]:v??i?.q,lb=x&&k==='day'?'停損':v!=null?'站上後':'離季線';
return`<div class="r" data-c="${c}"><div class="h"><label class="ck"><input type="checkbox" id="k-${c}" data-k="${c}" data-d="${d}" data-z="${KZ[k]||''}" ${on(id(d,c))?'checked':''} aria-label="勾選 ${n}"></label><button class="nm" data-o="${c}" aria-expanded="${!!op}"><b>${n}</b><i>${c}</i><span>${E(i?.g||ind(c)||'未分類')}${s?'・'+s:''}${f?`・<em>${f}</em>`:''}</span>${rv?`<span>${rv}</span>`:''}${k==='ma'?(i?.tm?`<span class="tgs"><u>${E(i.tm)}</u></span>`:''):tags(c,k)}</button><svg viewBox="0 0 96 40" aria-hidden="true">${spark(c)||sp2(i?.sp)}</svg><div class="sl"><b>${q==null?'—':sg(q)}</b>${lb}</div>${cp(c)?`<div class="hl">${cp(c)}</div>`:''}<div class="hl" data-hl="${c}" hidden></div></div>${op?uni(c,k,{d,z:KZ[k]}):''}</div>`}
function mix(){ty();const S=key==='all'?allSec():key==='hab'?[{t:'近 5 日站上長均線',w:'過去一年擋過它至少兩次的那條線。兩年線、RS 過半的排前面',c:[...habM().keys()]}]:PAT.view(key),out=key==='hab'?L.hab.filter(x=>!x.on):[];
$('mix').innerHTML=`<div class="${S.length>1?'two':''}">${S.map((g,j)=>{const a=key+j,r=all[a]||key==='ma'?g.c:g.c.slice(0,8);return`<section class="z"><h2>${E(g.t)}<small>${g.c.length} 檔</small></h2><p class="why">${g.w}</p>${r.map(c=>row2(c,g.k||key)).join('')||'<div class="none">沒有符合的股票</div>'}${g.c.length>r.length?`<button class="more" data-all="${a}">再看 ${g.c.length-r.length} 檔</button>`:''}</section>`}).join('')}</div>${out.length?`<p class="mu" style="font-size:14px">站上後又跌回線下的 ${out.length} 檔：${out.map(x=>E(nm(x.c))).join('、')}</p>`:''}`;draw()}
const re=()=>{if(!L||cur!=='list')return;if(key==='day')list();else mix()};
/* 利多線索：stock-feed.js（近 14 天新聞、公告、速覽、風向雲）＋ groups.json 的概念股＋ data/relations.json 的大客戶和持股連動。只列消息，好壞由人判斷；偏多／偏空是來源自己標的 */
let GP=null,CU={c:{},s:{}};const cs=(c,g='s')=>(CU[g]||{})[c]||[],pe=c=>[...new Set((GP?.[c]||[]).flatMap(g=>(CU.g||{})[g]||[]))].filter(n=>CU.c[n]),pn=(c,n)=>{const a=pe(c);return a.length?SF.find(a.map(x=>'(?:'+CU.c[x]+')').join('|'),n).map(z=>({...z,w:'同業 '+(a.find(x=>new RegExp(CU.c[x],'i').test(z.x))||'')})):[]};const fd=c=>GP&&SF.theme(c,nm(c),GP[c]||[]),sx=z=>`${md(z.d)}　${z.u?`<a href="${E(z.u)}"${/^http/.test(z.u)?' target="_blank" rel="noopener noreferrer"':''}>${E(z.x)}</a>`:E(z.x)} <small>${E(z.src)}${z.s?`・<span class="${z.s>0?'u':'d'}">${z.s>0?'偏多':'偏空'}</span>`:''}</small>`;
function feed(){if(typeof SF==='undefined')return;
root.querySelectorAll('[data-hl]').forEach(e=>{const T=fd(e.dataset.hl);if(!T)return;const D=T.D.find(z=>z.src!=='公司公告')||T.D[0],C=[['s','客戶 '],['e','持股連動 ']].flatMap(([g,h])=>cs(e.dataset.hl,g).flatMap(q=>SF.find(CU.c[q[0]],1).map(z=>({...z,w:h+q[0]})))).sort((p,q)=>p.d<q.d?1:-1)[0],z=D||C||pn(e.dataset.hl,1)[0]||T.K[0]||T.G[0];e.hidden=!z;if(z)e.innerHTML=`<b>${D?'公司':E(z.w)}</b>　${md(z.d)} ${E(z.x)}`});
root.querySelectorAll('[data-nw]').forEach(e=>{const T=fd(e.dataset.nw);if(!T){e.innerHTML='<p>對照新聞中…</p>';return}const u=(h,a,w)=>a.length?`<h4>${h}</h4><ul>${a.map(z=>`<li>${w?`<b>${E(z.w)}</b>　`:''}${sx(z)}</li>`).join('')}</ul>`:'';
const rl=(h,q)=>q.length?`<h4>${h}</h4><ul>${q.map(a=>`<li><b>${E(a[0])}</b> ${cpx(a[0])}　${E(a[1])}，${E(a[2])} <small><a href="${E(a[3])}" target="_blank" rel="noopener noreferrer">來源 ${E(a[4])}</a></small>${SF.find(CU.c[a[0]],2).map(z=>`<br>${sx(z)}`).join('')}</li>`).join('')}</ul>`:'';e.innerHTML=u('公司消息',T.D.slice(0,4))+rl('大客戶',cs(e.dataset.nw))+rl('持股連動',cs(e.dataset.nw,'e'))+(pe(e.dataset.nw).length?`<h4>國際同業</h4><p style="margin:0 0 4px">${pe(e.dataset.nw).map(n=>E(n)+' '+cpx(n)).join('、')}</p><ul>${pn(e.dataset.nw,3).map(z=>`<li>${sx(z)}</li>`).join('')}</ul>`:'')+u('概念股、題材詞的消息',[...T.K.slice(0,3),...T.G.slice(0,2)],1)||'<p>近 14 天沒有找到公司或題材消息</p>'})}
if(typeof SF!=='undefined')Promise.all([fetch('groups.json').then(r=>r.json()).catch(()=>({})),SF.load(),fetch('data/relations.json').then(r=>r.json()).then(k=>typeof CPX!=='undefined'&&CPX.fix?CPX.fix(k):k).catch(()=>null)]).then(([g,,k])=>{if(k)CU=k;GP={};for(const k in g.themes||{})for(const c of g.themes[k])(GP[c]=GP[c]||[]).push(k);feed()});
function draw(){feed();PAT.mount([...root.querySelectorAll('slot[name^="x-"]')].map(e=>[e.name.slice(2),nm(e.name.slice(2)),e.dataset.x]));root.querySelectorAll('[data-g]').forEach(e=>{chart(e,e.dataset.g,mode[e.dataset.g]==='w'?0:+e.dataset.st||0)})}

function mine(){const a=Object.entries(P).filter(([,x])=>!x.del&&!x.w).map(([k,x])=>x).sort((x,y)=>y.d.localeCompare(x.d)||x.c.localeCompare(y.c)),ld=PX?.dates.at(-1)||'',old=a.filter(x=>x.d<ld&&last(x.c)),rt=x=>(last(x.c)/x.p-1)*100,av=v=>v.length?v.reduce((s,y)=>s+y,0)/v.length:null;
const ok=old.filter(x=>L.hist[x.d]&&PX.t[x.d]),la=av(ok.map(x=>av(L.hist[x.d].split(' ').filter(c=>at(c,x.d)&&last(c)).map(c=>(last(c)/at(c,x.d)-1)*100)))),tw=av(ok.map(x=>(PX.t[ld]/PX.t[x.d]-1)*100));
const f=v=>v==null?'—':`<span class="${cl(v)}">${sg(v)}</span>`;
$('sum').innerHTML=`<div><b>${f(av(old.map(rt)))}</b>我勾的平均</div><div><b>${f(la)}</b>同一天核心名單</div><div><b>${f(tw)}</b>同期加權</div>`;
$('mine').innerHTML=a.length?a.map(x=>`<div class="pk"><div><b>${E(nm(x.c))}</b>${nm(x.c)===x.c?'':` <span class="mu">${E(x.c)}</span>`}<div class="n">${md(x.d)} 勾，${x.p} 元・${ZC[x.z]||'程式沒列'}${x.n?'・'+E(x.n):''}</div></div><div class="pc">${x.d<ld&&last(x.c)?f(rt(x)):'—'}<small>${last(x.c)??''}</small></div><button class="rm" data-rm="${E(id(x.d,x.c))}" aria-label="移除 ${E(nm(x.c))}">移除</button></div>`).join(''):`<div class="none" style="border:0">還沒有勾選。到「名單」把看上的打勾，隔天起這裡會開始算漲跌。</div>`}
/* 題材雷達：資料在 pattern_day.py 算好；「符合核心策略」用名單分頁現在勾的條件。Google 熱度由人點開看，網站不抓 */
let NWD=null,nwm=0;const rg=x=>x.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
function nww(){const e=$('nww');if(!NWD){e.innerHTML='<div class="none">讀取中…</div>';return}const a=NWD.w||[];$('n-nw').textContent=a.length?a.length+' 個':'';
e.innerHTML=a.slice(0,nwm?99:4).map(x=>{const s=typeof SF!=='undefined'&&SF.find([x.w,...x.a].map(rg).join('|'),1)||[];return`<div class="rd"><div class="a"><span><b>${E(x.w)}</b>${x.d===NWD.d?`<span class="nw1">${md(x.d)} 新出現</span>`:`<span class="mu" style="font-size:14px;margin-left:8px">${md(x.d)} 出現${x.n>1?`，上榜 ${x.n} 天`:''}</span>`}</span><span class="g">查熱度<a href="${gt(x.w,'now 7-d')}" target="_blank" rel="noopener noreferrer">7 天</a><a href="${gt(x.w,'today 12-m')}" target="_blank" rel="noopener noreferrer">一年</a></span></div>${s.length?s.map(z=>`<p>${sx(z)}</p>`).join(''):`<p>${E(x.x)}</p>`}</div>`}).join('')+(a.length>4&&!nwm?`<button class="more" data-nwm="1">再看 ${a.length-4} 個</button>`:'')||'<div class="none">近 10 天沒有</div>'}
const nwl=()=>{nww();if(!NWD)fetch('news/new-words.json',{cache:'no-cache'}).then(r=>r.ok?r.json():Promise.reject()).catch(()=>({w:[]})).then(j=>{NWD=j;nww()});if(typeof SF!=='undefined'&&!SF.ready())SF.load().then(nww)};
let rday='';const gt=(q,d)=>'https://trends.google.com/trends/explore?date='+encodeURIComponent(d)+'&geo=TW&q='+encodeURIComponent(q);
function rad(){const R=L.rad||[];rday=rday||L.dates.at(-1);$('rdays').innerHTML=L.dates.map(x=>`<button data-rd="${x}" aria-pressed="${x===rday}">${md(x)}</button>`).join('');
const a=R.filter(x=>x.d===rday),ok=new Set((L.days.find(x=>x.d===rday)?.l||[]).filter(pass).map(x=>x.c));$('n-rad').textContent=a.length?a.length+' 個題材':'';
$('rad').innerHTML=a.map(x=>{const c=x.a.filter(y=>ok.has(y));x.m.sort((p,q)=>rhi(q[0])-rhi(p[0])||q[1]-p[1]);return`<div class="rd"><div class="a"><span><b>${E(x.k)}</b>${x.new?'<span class="nw1">新出現</span>':''}</span><span class="g">查「${E(x.q)}」<a href="${gt(x.q,'now 7-d')}" target="_blank" rel="noopener noreferrer">7 天</a><a href="${gt(x.q,'today 12-m')}" target="_blank" rel="noopener noreferrer">一年</a></span></div>
<p>${x.m.map(m=>`${rhi(m[0])?'<b class="u" title="近 3 個月營收創 13 個月新高">★</b>':''}${E(nm(m[0]))} <span class="u">${sg(m[1])}</span><span class="mu"> 量 ${m[2]} 倍${m[3]?'・<span class="d">季線下</span>':''}</span>`).join('、')}</p>${(L=>{const o=L.filter(z=>z[1]&&!z[1].includes('>同業<')),s=L.find(z=>z[1].includes('>同業<'));return o.map(z=>`<p style="font-size:14px">${E(nm(z[0]))}　${z[1]}</p>`).join('')+(s?`<p style="font-size:14px">${s[1]}</p>`:'')})(x.m.map(m=>[m[0],cp(m[0],2)]))}${c.length?`<p><span class="mu">符合核心策略：</span>${c.map(y=>E(nm(y))).join('、')}</p>`:''}</div>`}).join('')||'<div class="none">這天沒有</div>'}
let cla=0;function clu(){const C=L.clu;if(!C||!(C.a.length+C.w.length))return;$('cluz').hidden=false;$('n-clu').textContent=md(C.d);const ms=a=>a.map(m=>`${E(m[1])} <span class="${cl(m[2])}">${sg(m[2],0)}</span>`).join('、'),it=(b,s,r)=>`<div class="rd"><div class="a"><span><b>${b}</b><span class="mu" style="font-size:14px;margin-left:8px">${s}</span></span></div><p>${r}</p></div>`,w=cla?C.w:C.w.slice(0,3);
$('clu').innerHTML=C.a.map(o=>it(E(o.k.split('（')[0]),`可能要補進名單・連 ${o.days} 天`,ms(o.m))).join('')+w.map(o=>it(E(o.m.slice(0,2).map(m=>m[1]).join('、'))+` 等 ${o.m.length} 檔`,`還沒有名字・連 ${o.days} 天`,ms(o.m)+`<br><span class="mu">${o.ind.map(E).join('・')}</span>`)).join('')+(C.w.length>w.length?`<button class="more" data-cla="1">再看 ${C.w.length-w.length} 組</button>`:'')}
function show(k){const v=GR.list.includes(k)?'list':k,mv=k!==key;key=k;cur=v;if(!L)return;for(const t of['list','mine','wat','log','rad'])$('v-'+t).hidden=t!==v;
if(v==='list'){const c=k==='day';if(mv)open={};$('v-core').hidden=!c;$('v-mix').hidden=c;$(c?'mix':'z-h').innerHTML='';if(!c){$('z-q').innerHTML='';day=CD().d;$('s-top').name='top-'+k;$('s-bot').name='bot-'+k}re()}else{ty();PAT.mount([])}
if(v==='mine'){mine();prices().then(mine)}if(v==='rad'){rad();nwl();clu()}if(v==='wat'){if(!$('wd').value)$('wd').value=L.dates.at(-1);wat();Promise.all([prices(),vols(),typeof SF!=='undefined'?SF.load():0]).then(wat)}nav(k)}

/* 法說觀察：利多出來先不追。起漲價＝事件前一天收盤；量縮＝近 3 日均量 ≤ 事件後三天最大量的 35%；轉強＝先量縮、今天漲 2% 以上。回測顯示光靠走勢沒有優勢，只當等買點的提醒 */
let VL=null;async function vols(){if(!VL)try{VL=await(await fetch('data/ohl/day/vol.json',{cache:'no-cache'})).json()}catch(e){}return VL}
function wst(c,d){const T=PX?.dates,A=PX?.c[c];if(!A)return null;const n=T.length-1,i=T.findIndex(x=>x>=d);if(i<0)return d<=new Date(Date.now()+288e5).toISOString().slice(0,10)?{t:'等開盤',m:'消息是假日或盤後出的，下個交易日收盤後開始算'}:{t:'等法說',m:'還沒到'};if(i<1)return{t:'太久以前',m:''};
const f=(j)=>{for(;j>=0;j--)if(A[j])return A[j];return null},pre=f(i-1),ev=f(i),z=f(n),y=f(n-1);let lo=Infinity,hi=0;for(let j=i;j<=n;j++)if(A[j]){lo=Math.min(lo,A[j]);if(j<=i+1)hi=Math.max(hi,A[j])}
const V=VL?.v[c],vi=k=>V&&VL.dates.indexOf(T[k])>=0?V[VL.dates.indexOf(T[k])]:null,av=k=>{const a=[k-2,k-1,k].map(vi);return a.every(x=>x!=null)?a.reduce((p,q)=>p+q,0)/3:null},pk=Math.max(0,...[i,i+1,i+2].filter(k=>k<=n).map(vi).filter(x=>x!=null)),has=vi(i)!=null&&pk>0,now=has&&n-i>=3?av(n)/pk:null,was=has&&n-i>=4?av(n-1)/pk:null,g=(z/y-1)*100;
const m=[`起漲價 ${pre}，${lo<pre*.98?'跌破過':'守住'}（最低收 ${lo}）`,`現價 ${z}（${sg(g)}）`,now!=null?`量剩最大量的 ${Math.round(now*100)}%`:has?'剛公布，還看不出量縮':'沒有當時的量',`第 ${n-i} 天`].join('・');
const t=lo<pre*.98?['跌破起漲價','d']:z>hi*1.08?['已經走遠',''] :was!=null&&was<=.35&&g>=2?['今天轉強','g']:now!=null&&now<=.35?['量縮守住，等轉強','g']:['還在洗盤',''];return{t:t[0],k:t[1],m}}
const tagw=t=>{const w=typeof SF!=='undefined'?SF.plain(t):[];return w.length?w.map(x=>`<i>${x}</i>`).join(''):''};
function wat(){const a=Object.entries(P).filter(([,x])=>x.w&&!x.del).map(([k,x])=>({k,x,s:wst(x.c,x.d)})),o=['今天轉強','量縮守住，等轉強','還在洗盤','等開盤','等法說','已經走遠','跌破起漲價'];a.sort((p,q)=>o.indexOf(p.s?.t)-o.indexOf(q.s?.t)||q.x.d.localeCompare(p.x.d));
$('n-wat').textContent=a.length?a.length+' 檔':'';$('wat').innerHTML=a.map(({k,x,s})=>`<div class="wt"><div class="a"><span><b>${E(nm(x.c))}</b> <span class="m">${E(x.c)}・${md(x.d)}</span></span><span class="s ${s?.k||''}">${s?s.t:'讀取中…'}</span></div>${x.n?`<p>${E(x.n)}</p><p>${tagw(x.n)||'<span class="m">標題看不出利多有多強</span>'}</p>`:''}<div class="a"><span class="m">${s?s.m:''}</span><button data-rm="${E(k)}">移除</button></div></div>`).join('')||'<div class="none">還沒有觀察的股票。上面輸入，或從下面的利多加入。</div>';
const r=typeof SF!=='undefined'?SF.strong():null,h=new Set(a.map(z=>z.x.c+z.x.n));ST=(r||[]).slice(0,30);$('n-str').textContent=r?ST.length+' 則':'';
$('str').innerHTML=r?ST.map((z,i)=>`<div class="wt"><div class="a"><span><b>${E(nm(z.c)===z.c?(CK.S[z.c]||[z.c])[0]:nm(z.c))}</b> <span class="m">${z.c}・${md(z.d)}</span></span>${h.has(z.c+z.x.slice(0,80))?'<span class="m">已加入</span>':`<button class="k" data-wa="${i}">加入觀察</button>`}</div><p>${z.u?`<a href="${E(z.u)}" style="color:inherit"${/^http/.test(z.u)?' target="_blank" rel="noopener noreferrer"':''}>${E(z.x)}</a>`:E(z.x)} <span class="m">${E(z.src)}</span></p><p>${z.w.map(x=>`<i>${x}</i>`).join('')}</p></div>`).join('')||'<div class="none">近 14 天沒有</div>':'<div class="none">對照新聞中…</div>'}
let ST=[];
async function wadd(c,d,n){await prices();const p=last(c);if(!p){$('wm').textContent='找不到這個代號。';return false}const k='w_'+d+'_'+c;if(on(k)){$('wm').textContent='這天已經加過了。';return false}if(!put(k,{d,c,p,w:1,z:'x',n:(n||'').slice(0,80)}))return false;$('wm').textContent='已加入 '+nm(c)+'。';wat();vols().then(wat);return true}
const say=t=>{$('msg').textContent=t};

/* 勾選：先存這台瀏覽器，再同步到交易日誌用的那個私人 repo（pattern-picks.json）。每筆以最後修改時間 u 為準，刪除留 del。權杖沿用 journal.html 的 tj-sync，這頁不另外設定 */
const PK='pd-picks',rd=k=>{try{return JSON.parse(localStorage.getItem(k))}catch(e){return null}},good=x=>x&&typeof x==='object'&&x.u>0&&typeof x.d==='string'&&/^\d{4}$/.test(x.c)&&(x.del||x.p>0);
const mg=(a,b)=>{const o={...a};for(const k in b||{})if(good(b[k])&&(!o[k]||b[k].u>o[k].u))o[k]=b[k];return o},str=m=>'{\n'+Object.keys(m).sort().map(k=>JSON.stringify(k)+':'+JSON.stringify(m[k])).join(',\n')+'\n}';
let P=mg({},rd(PK)),tm=0,busy=false,again=false;const on=k=>P[k]&&!P[k].del;
const keep=m=>{P=mg(mg({},rd(PK)),m);try{localStorage.setItem(PK,JSON.stringify(P));return true}catch(e){say('這台瀏覽器存不下，這次沒有存到。');return false}};
const put=(k,v)=>{const o=keep({...P,[k]:{...v,u:Math.max(Date.now(),(P[k]?.u||0)+1)}});clearTimeout(tm);tm=setTimeout(sync,1200);return o};
const del=k=>{const x=P[k];if(x)put(k,{d:x.d,c:x.c,del:1})};
const enc=x=>{let b='';for(const c of new TextEncoder().encode(x))b+=String.fromCharCode(c);return btoa(b)},d64=x=>new TextDecoder().decode(Uint8Array.from(atob(x.replace(/\s/g,'')),c=>c.charCodeAt()));
const api=async(c,p,o={})=>{const x=await fetch('https://api.github.com/repos/'+c.repo+p,{...o,cache:'no-store',signal:AbortSignal.timeout(30000),headers:{Authorization:'Bearer '+c.token,Accept:'application/vnd.github+json'}});return{s:x.status,j:await x.json().catch(()=>({}))}};
const F='/contents/pattern-picks.json';
async function once(c){const x=await api(c,'');if(x.s===401)throw'權杖無效或已過期，請到交易日誌重新設定';if(x.s!==200)throw'找不到私人 repo，請到交易日誌檢查同步設定';if(!x.j.private)throw'這個 repo 是公開的，為了保護紀錄，不會同步';
for(let i=0;i<4;i++){const g=await api(c,F);let R={};if(g.s===200){try{R=JSON.parse(d64(g.j.content))}catch(e){throw'雲端的勾選檔壞掉了，先不覆蓋它'}}else if(g.s!==404)throw'讀取失敗（'+g.s+'）';
if(str(mg(P,R))!==str(P)){keep(mg(P,R));redraw()}const now=str(P);if(now===str(R)||(g.s===404&&!Object.keys(P).length))return;
const w=await api(c,F,{method:'PUT',body:JSON.stringify({message:'更新型態勾選',content:enc(now),...(g.j.sha?{sha:g.j.sha}:{})})});if(w.s===200||w.s===201)return;if(w.s!==409&&w.s!==422)throw'寫入失敗（'+w.s+'）'}throw'另一台正在同步，請稍後再試'}
async function sync(){const c=rd('tj-sync'),s=$('syn');if(!c?.repo||!c?.token){s.innerHTML='勾選只存在這台。要跨裝置，先在這台的<a href="journal.html" style="color:var(--ac)">交易日誌</a>設定同步。';return}
if(busy){again=true;return}busy=true;s.textContent='同步中…';try{await once(c);s.textContent='勾選已同步到你的私人 repo'}catch(e){s.textContent='沒有同步成功，先存在這台：'+(typeof e==='string'?e:'連不上 GitHub')}busy=false;if(again){again=false;sync()}}
const redraw=()=>{root.querySelectorAll('[data-k]').forEach(b=>b.checked=!!on(id(b.dataset.d,b.dataset.k)));if(cur==='mine')mine()};
const mk=(c,d,z,n)=>{const x=L.days.find(y=>y.d===d)?.l.find(y=>y.c===c);return{d,c,p:x?x.p:PAT.info(c)?.z||L.hab.find(y=>y.c===c)?.p||last(c),z:z||(x?x.z:'x'),n:n||''}};
async function prices(){if(PX)return PX;try{const[a,b,n]=await Promise.all(['data/prices.json','data/index.json','revenue-trade.js'].map(u=>fetch(u).then(r=>r.ok?r.text():Promise.reject()).then(t=>JSON.parse(t.slice(t.indexOf('{'),t.lastIndexOf('}')+1)))));PX={dates:a.dates,c:a.c,t:b.t,n:n.v||{}}}catch(e){say('收盤價讀取失敗，暫時算不出漲跌。')}return PX}

root.addEventListener('click',e=>{const t=e.target.closest('button');if(!t||!L||t.getRootNode()!==root)return;const q=t.dataset;
if(q.mo){mre=!mre;ty()}else if(q.ky)show(q.ky);else if(q.cla){cla=1;clu()}else if(q.nwm){nwm=1;nww()}else if(q.rd){rday=q.rd;rad()}else if(q.d){day=q.d;all={};open={};list()}else if(q.gr){grp=grp===q.gr?'':q.gr;list()}else if(q.all){all[q.all]=1;re()}
else if(q.o){open[q.o]=!open[q.o];re();$('v-list').querySelector(`[data-o="${q.o}"]`)?.focus({preventScroll:true})}
else if(q.m){const c=t.closest('.r').dataset.c;mode[c]=q.m;t.closest('.tg').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b===t));draw()}
else if(q.rm){del(q.rm);cur==='wat'?wat():mine()}else if(q.wa){const z=ST[+q.wa];wadd(z.c,z.d,z.x)}});
root.addEventListener('change',e=>{const t=e.target,c=t.dataset.k||t.dataset.n;if(!L||t.getRootNode()!==root)return;if(t.id.startsWith('f-')){list();return}if(!c)return;const dd=t.dataset.d,z=t.dataset.z,k=id(dd,c);
if(t.dataset.k){if(!t.checked)del(k);else if(!put(k,mk(c,dd,z,$('n-'+c)?.value.trim())))t.checked=false}
else{const v=t.value.trim();if(!v&&!on(k))return;put(k,{...(on(k)?P[k]:mk(c,dd,z)),n:v});const b=$('k-'+c);if(b)b.checked=!!on(k)}});
$('wf').addEventListener('submit',async e=>{e.preventDefault();const c=$('wc').value.trim(),d=$('wd').value;if(!L||!/^\d{4}$/.test(c)||!d)return;if(await wadd(c,d,$('wn').value.trim())){$('wc').value='';$('wn').value=''}});
$('addf').addEventListener('submit',async e=>{e.preventDefault();const c=$('addc').value.trim();if(!L)return;await prices();const ld=L.dates.at(-1);if(!at(c,ld)){say('找不到這個代號，或 '+md(ld)+' 沒有收盤價。');return}const k=id(ld,c),x=L.days.at(-1).l.find(y=>y.c===c);if(on(k)){say(E(c)+' 這天已經勾過了。');return}
if(put(k,{d:ld,c,p:at(c,ld),z:x?x.z:'x',n:''})){$('addc').value='';say(`已加入 ${nm(c)}。${x?'它其實在名單裡。':''}`)}mine()});

const ro=new ResizeObserver(()=>{if(L&&cur==='list')draw()});ro.observe(host);
/* 解密：同 pattern.html（PBKDF2＋AES-GCM＋gzip），密碼記在 pat-pw */
const b2=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
async function dec(pw,X){const km=await crypto.subtle.importKey('raw',new TextEncoder().encode(pw),'PBKDF2',false,['deriveKey']),key=await crypto.subtle.deriveKey({name:'PBKDF2',salt:b2(X.s),iterations:X.n,hash:'SHA-256'},km,{name:'AES-GCM',length:256},false,['decrypt']),x=await crypto.subtle.decrypt({name:'AES-GCM',iv:b2(X.i)},key,b2(X.c));return new Response(new Blob([x]).stream().pipeThrough(new DecompressionStream('gzip'))).json()}
/* K 線是整數差值（格式見 scripts/pattern_day.py），還原成 [開,高,低,收,量,20日線,季線,年線,半年線] */
function unk(x){const u=x.u,r=v=>Math.round(v*100)/100/u;let a=0;const c=x.c.map(v=>a+=v),n=x.k.length,o=c.length-n,ma=(i,w)=>{const s=c.slice(i-w+1,i+1).filter(v=>v>0);return s.length?s.reduce((p,q)=>p+q,0)/s.length/u:null};
let ya=0;const y=(x.y||[]).slice(1).map(v=>(ya+=v)/u),y0=x.y?x.y[0]:0;
const d=x.k.map((k,i)=>{if(!k)return null;const z=c[o+i],q=k[0]==null?z:z+k[0];return[k[0]==null?null:r(q),r(Math.max(q,z)+k[1]),r(Math.min(q,z)-k[2]),r(z),k[3],ma(o+i,20),ma(o+i,60),y[i-y0]??null,o+i>=119?ma(o+i,120):null]});let p=0;
const w=x.w.map(k=>{if(!k)return null;p+=k[0];const q=p+k[1];return[r(q),r(Math.max(p,q)+k[2]),r(Math.min(p,q)-k[3]),r(p)]});return{d,w}}
/* 核心策略讀不到時，其他型態照常顯示 */
const no=t=>{L={mem:{},dates:[PAT.d],days:[{d:PAT.d,l:[]}],hab:[],rad:[],nm:{},rv:{},fu:{},K:{},hist:{}};$('er').textContent=t;$('er').hidden=false;up()};
const up=()=>{if(!HAB)L.hab=[];K={};for(const c in L.K)K[c]=unk(L.K[c]);day=L.dates.at(-1);if(L.h13)PAT.hi(new Set(L.h13));if(day!==PAT.d&&$('er').hidden){$('er').hidden=false;$('er').textContent=`核心策略是 ${md(day)} 的名單，其他型態是 ${md(PAT.d)}`}$('no').hidden=true;$('app').hidden=false;show(key);sync();if(typeof CPX!=='undefined')CPX.load(()=>{re();if(cur==='rad')rad()})};
(async()=>{await null;if(typeof PDAY==='undefined')return no('名單還沒有產生，等下一次盤後更新。');let s=null;try{s=localStorage.getItem('pat-pw')}catch(e){}
try{L=await dec(s||'',PDAY)}catch(e){return no('名單讀取失敗，請重新整理後再輸入一次密碼。')}
up()})();
return{go:show,re,to(c){for(let j=0;j<3;j++)all[key+j]=1;open[c]=true;re();const e=root.querySelector(`.r[data-c="${c}"]`);if(e){e.scrollIntoView({block:'center',behavior:'smooth'});root.querySelector(`[data-o="${c}"]`).focus({preventScroll:true})}}}
};
