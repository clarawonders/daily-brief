/* 歷次重挫（crash.html）：長期走勢圖＋事件脈絡。
   資料：crash-data.js（歷史收盤、脈絡）＋ market-chips.js 的 MC.idx（最近兩年收盤，每天自動更新）＋ margin-data.js（最近的融資）。
   門檻：收盤自高點跌 15% 以上算一段；自低點漲回 15% 或創新高才結束。新的重挫會自動出現，脈絡要補在 data/crash-notes.json。
   其他頁（個股圖）要用事件時，載入 crash-data.js 和本檔後呼叫 CRASH.list()。 */
window.CRASH=(function(){
const TH=.15,C=window.CRD;if(!C)return null;
const S=(()=>{const m={};let t=Date.parse(C.d0+'T00:00:00Z');C.c.forEach((v,i)=>{if(i)t+=parseInt(C.g[i-1],36)*864e5;m[new Date(t).toISOString().slice(0,10)]=v});
 const x=(window.MC||{}).idx||{};for(const d in x)if(x[d])m[d]=x[d];const d=Object.keys(m).sort();return{d,c:d.map(k=>m[k])}})();
/* 和 scripts/build_crash_data.py 的 waves() 相同，改一邊要一起改 */
function waves(c){const o=[];let hi=0,lo=0,dn=false;c.forEach((v,i)=>{if(!dn){if(v>=c[hi])hi=i;else if(v<=c[hi]*(1-TH)){dn=true;lo=i}}
 else if(v<c[lo])lo=i;else if(v>=c[lo]*(1+TH)||v>=c[hi]){o.push([hi,lo]);let k=lo;for(let j=lo;j<=i;j++)if(c[j]>=c[k])k=j;hi=k;dn=false}});if(dn)o.push([hi,lo]);return o}
let L=null;
function list(){if(L)return L;const c=S.c,d=S.d,n=c.length,ln={};((window.MG||{}).days||[]).forEach(x=>{if(x.loan)ln[x.d]=x.loan});
 L=waves(c).map(([h,l],k)=>{const nt=C.notes[d[h]]||{},e={no:k+1,h,l,hd:d[h],ld:d[l],hv:c[h],lv:c[l],dr:(c[l]/c[h]-1)*100,days:l-h,note:nt};
  let w=h+1;for(let i=h+1;i<=l;i++)if(c[i]/c[i-1]<c[w]/c[w-1])w=i;e.wd=d[w];e.wr=(c[w]/c[w-1]-1)*100;
  for(let i=l+1,s=0;i<n;i++){if(i<59)continue;s=0;for(let j=i-59;j<=i;j++)s+=c[j];if(c[i]>=s/60){e.q=i-l;break}}
  for(let i=l+1;i<n;i++)if(c[i]>=c[h]){e.b=i-l;e.bi=i;break}
  e.live=e.b==null;const m=C.mg[e.hd];if(ln[e.hd]&&ln[e.ld])e.mg=(ln[e.ld]/ln[e.hd]-1)*100;else if(m&&m[0]===e.ld)e.mg=m[1];
  const f=nt.fund;if(f){let i=d.findIndex(x=>x>=f[0]);if(i>0){e.fi=i;e.fx=i<=l?(c[l]/c[i-1]-1)*100:null}}return e});return L}
return{S,waves,list,TH}})();
(function(){
const box=document.getElementById('cr');if(!box||!window.CRASH)return;
const {S,list}=CRASH,E=list(),NS='http://www.w3.org/2000/svg',$=q=>box.querySelector(q),N=S.c.length;
const f0=v=>Math.round(v).toLocaleString('en-US'),p1=v=>(v>0?'+':v<0?'−':'')+Math.abs(v).toFixed(1)+'%',ym=d=>d.slice(0,7).replace('-','/'),dd=d=>d.replace(/-/g,'/');
const esc=s=>String(s).replace(/[&<>"]/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[m]));
const mk=(t,a,x)=>{const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);if(x!=null)e.textContent=x;return e};
const nm=e=>e.note.n||'脈絡待補';
const css=document.createElement('style');css.textContent=`
main{max-width:1240px!important}
#cr .g2{display:grid;grid-template-columns:minmax(0,1fr) 452px;gap:0 26px;align-items:start}
#cr .lf{position:sticky;top:0;background:var(--pn);z-index:4;padding:8px 0 10px;min-width:0}
#cr .bx{margin-top:6px}#cr .bx.off{visibility:hidden}#cr .bx svg{display:block;width:100%;height:40px;touch-action:none;cursor:ew-resize;user-select:none;-webkit-user-select:none}#cr .bl{color:var(--mu);font-size:12.5px;text-align:center;margin-top:2px;min-height:21px}
#cr li .k{width:20px;height:20px;border-radius:50%;display:inline-grid;place-items:center;color:var(--pn);background:var(--mu);font-size:11px;font-weight:700;margin-right:6px}
#cr li.a .k{background:var(--dn)}#cr li.p .k{background:var(--ac)}#cr li.s .k{background:var(--up)}
#cr li.hl{background:var(--alt);box-shadow:0 0 0 6px var(--alt);border-radius:4px}#cr li{cursor:pointer}
#cr .xm{cursor:pointer}

#cr .crs{color:var(--mu);font-size:12.5px;line-height:1.6;margin:2px 0 10px}
#cr .ch svg{user-select:none;-webkit-user-select:none}#cr .mk{cursor:pointer}
#cr .crl{min-width:0}#cr .ev{scroll-margin-top:12px}
#cr .ev{border-bottom:1px solid var(--ln)}
#cr .eh{display:grid;grid-template-columns:24px minmax(0,1fr) 62px 12px;gap:2px 9px;align-items:center;width:100%;padding:10px 4px;border:0;background:none;color:var(--tx);font:inherit;text-align:left;cursor:pointer}
#cr .eh:hover{background:var(--alt)}#cr .eh:focus-visible{outline:2px solid var(--ac);outline-offset:-2px}
#cr .no{width:24px;height:24px;border-radius:50%;background:var(--dn);color:var(--pn);font-size:12px;font-weight:700;display:grid;place-items:center}
#cr .ev.lv .no{background:var(--or)}
#cr .en b{font-size:14.5px;font-weight:700}#cr .en small{display:block;color:var(--mu);font-size:12.5px}
#cr .dr{font-weight:800;font-size:16px;color:var(--dn);text-align:right}#cr .rc{font-size:12.5px;color:var(--mu);grid-column:2/4;grid-row:2;text-align:left}#cr .eh .ar{grid-column:4;grid-row:1}
#cr .ar{text-align:center;color:var(--mu);transition:transform .2s}#cr .ev.op .ar{transform:rotate(180deg)}
#cr .bd{padding:2px 4px 16px}#cr .bd[hidden]{display:none}
#cr .st{display:grid;grid-template-columns:repeat(auto-fit,minmax(132px,1fr));gap:10px 18px;margin:0 0 12px}
#cr .st small{display:block;color:var(--mu);font-size:12px}#cr .st b{font-size:15px}#cr .st i{display:block;font-style:normal;color:var(--mu);font-size:12px}
#cr .nd{background:var(--alt);border-radius:10px;padding:9px 13px;font-size:14px;line-height:1.75;margin:0 0 10px}#cr .nd b{margin-right:6px}
#cr ol{list-style:none;margin:0;padding:0}#cr li{display:grid;grid-template-columns:auto minmax(0,1fr);gap:2px 8px;padding:8px 0;border-top:1px solid var(--ln);font-size:14px;line-height:1.7}
#cr li:first-child{border-top:0}#cr li time{color:var(--mu);font-size:13px}
#cr .ph{font-size:12.5px;font-weight:700;color:var(--mu)}#cr .ph.a{color:var(--dn)}#cr .ph.p{color:var(--ac)}#cr .ph.s{color:var(--up)}
#cr li a{color:var(--mu);font-size:12.5px;margin-left:6px;white-space:nowrap}
#cr .qq{color:var(--mu);font-size:13px;margin:8px 0 0}
#cr .cmp{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 0}#cr .cmp[hidden]{display:none}
#cr .cmp button{border:1px solid var(--ln);background:var(--pn);color:var(--mu);border-radius:999px;padding:3px 11px;font:inherit;font-size:12.5px;cursor:pointer}#cr .cmp button.on{border-color:var(--ac);color:var(--ac);font-weight:700}
#cr .ev:first-child{border-top:1px solid var(--ln)}@media(min-width:1001px){#cr .crl{margin-top:8px}}@media(max-width:1000px){#cr .g2{grid-template-columns:minmax(0,1fr)}#cr .lf{margin:0 -16px;padding:6px 16px 6px;box-shadow:0 8px 12px -10px rgba(20,26,46,.35)}#cr .ev{scroll-margin-top:var(--lh,300px)}}@media(max-width:640px){#cr .ty{display:none}#cr .crs{margin-top:8px}}
#cr li p{margin:0;grid-column:1/3}@media(prefers-reduced-motion:reduce){#cr .ar{transition:none}}`;document.head.appendChild(css);
box.innerHTML='<div class="brh"><b>加權指數</b><span class="sp"></span><div class="seg" id="crv"><button type="button" data-v="0" class="on">走勢</button><button type="button" data-v="1">起跌日對齊</button></div><div class="seg" id="crr"><button type="button" data-n="0" class="on">2011 年起</button><button type="button" data-n="1250">5 年</button><button type="button" data-n="500">2 年</button></div></div><p class="crs"></p><div class="g2"><div class="lf"><div class="ch"><svg role="img"></svg><div class="tip" hidden></div></div><div class="bx"><svg role="img" aria-label="時間軸，拖動選取範圍"></svg><div class="bl"></div></div><div class="cmp" hidden></div></div><div class="crl"></div></div><p class="brf">跌幅、天數都用加權指數收盤價計算，天數是交易日。融資是上市融資餘額從起跌日到最低點的增減。脈絡為 AI 整理新聞，附來源；「止跌」只寫低點前後發生的事，不代表就是原因。非投資建議。</p>';
box.hidden=false;const svg=$('svg'),tp=$('.tip');let V=0,sel=-1,cmp=E.length-1,hl=-1,vw=[0,N-1];const bs=$('.bx svg');
function tip(h,ev){tp.hidden=false;tp.innerHTML=h;const p=tp.offsetParent.getBoundingClientRect(),w=tp.offsetWidth;let x=ev.clientX-p.left+14;if(x+w>p.width)x=ev.clientX-p.left-w-14;tp.style.left=Math.max(0,x)+'px';tp.style.top=Math.max(0,ev.clientY-p.top-tp.offsetHeight-14)+'px'}
const size=()=>{const W=Math.max(320,Math.round(svg.parentNode.clientWidth)),H=W<560?Math.max(170,Math.min(230,Math.round(innerHeight*.27))):Math.max(260,Math.min(400,innerHeight-190));svg.setAttribute('viewBox','0 0 '+W+' '+H);svg.innerHTML='';return{W,H}};
function hov(x0,x1,y0,y1,fn){const v=mk('line',{y1:y0,y2:y1,stroke:'var(--mu)','stroke-dasharray':'3 3',visibility:'hidden'}),o=mk('rect',{x:x0,y:y0,width:x1-x0,height:y1-y0,fill:'transparent'});svg.append(v,o);
 const m=ev=>{const b=svg.getBoundingClientRect(),r=fn((ev.clientX-b.left)/b.width*svg.viewBox.baseVal.width);if(!r)return;v.setAttribute('x1',r[0]);v.setAttribute('x2',r[0]);v.setAttribute('visibility','visible');tip(r[1],ev)};
 o.addEventListener('pointermove',m);o.addEventListener('pointerdown',m);o.addEventListener('pointerleave',()=>{v.setAttribute('visibility','hidden');tp.hidden=true})}
const di=k=>{let i=S.d.findIndex(x=>x>=k);return i<0?N-1:i};
function trend(){const{W,H}=size(),l=8,r=52,t=14,b=24,[s,z]=vw,c=S.c.slice(s,z+1),d=S.d.slice(s,z+1),n=c.length,cur=sel>0?E[sel-1]:null,top=cur?34:8,bot=36,lo=Math.log(Math.min(...c)),hi=Math.log(Math.max(...c)),B=H-b;
 const X=i=>l+(i-s)/(n-1)*(W-l-r),Y=v=>t+top+(hi-Math.log(v))/(hi-lo||1)*(B-t-top-bot),iv=y=>Math.exp(hi-(y-t-top)/(B-t-top-bot)*(hi-lo)),vis=E.filter(e=>e.l>=s&&e.h<=z);
 vis.forEach(e=>{const x=X(Math.max(e.h,s));svg.append(mk('rect',{x,y:t,width:Math.max(2,X(Math.min(e.l,z))-x),height:B-t,fill:e.live?'var(--or)':'var(--dn)',opacity:sel===e.no?.22:.13}))});
 const v0=iv(B),v1=iv(t);let ks=[4e3,5e3,7e3,1e4,15e3,2e4,3e4,4e4,5e4,7e4,1e5].filter(v=>v>v0&&v<v1);if(v1/v0<2.6){const st=[100,200,500,1e3,2e3,2500,5e3,1e4,2e4].find(q=>(v1-v0)/q<=(H<240?4:6))||2e4;ks=[];for(let v=Math.ceil(v0/st)*st;v<v1;v+=st)ks.push(v)}
 let ky=1e9;ks.forEach(v=>{const y=Y(v);svg.append(mk('line',{x1:l,x2:W-r,y1:y,y2:y,stroke:'var(--ln)'}));if(ky-y>15){svg.append(mk('text',{x:W-r+6,y:y+4,fill:'var(--mu)','font-size':12},v.toLocaleString('en-US')));ky=y}});
 let ly='',lx=-99;d.forEach((k,i)=>{const yr=n>600,q=yr?k.slice(0,4):n>230?k.slice(0,4)+Math.floor((+k.slice(5,7)-1)/3):k.slice(0,7);if(q!==ly){if(ly&&X(s+i)-lx>(yr?44:62)&&X(s+i)>30&&X(s+i)<W-r-16){svg.append(mk('text',{x:X(s+i),y:H-6,'text-anchor':'middle',fill:'var(--mu)','font-size':12},yr?q:k.slice(0,7).replace('-','/')));lx=X(s+i)}ly=q}});
 svg.append(mk('path',{d:c.map((v,i)=>(i?'L':'M')+X(s+i).toFixed(1)+' '+Y(v).toFixed(1)).join(''),fill:'none',stroke:'var(--tx)','stroke-width':n>1500?1.3:1.7,'stroke-linejoin':'round'}));
 for(let i=Math.max(1,s);i<=z;i++)if(S.c[i]/S.c[i-1]<=.95)svg.append(mk('circle',{cx:X(i),cy:Y(S.c[i]),r:3,fill:'var(--or)',stroke:'var(--pn)'}));
 hov(l,W-r,t,B,x=>{const i=Math.max(s,Math.min(z,Math.round((x-l)/(W-l-r)*(n-1))+s)),g=i?(S.c[i]/S.c[i-1]-1)*100:0,e=E.find(q=>i>=q.h&&i<=q.l);return[X(i),'<b>'+dd(S.d[i])+'</b><br>加權 '+f0(S.c[i])+'（<span class="'+(g>=0?'u':'d')+'">'+p1(g)+'</span>）'+(e?'<br>'+e.no+'・'+esc(nm(e))+'，離高點 '+p1((S.c[i]/e.hv-1)*100):'')]});
 let px=-99,py=0;vis.filter(e=>e.l<=z&&e!==cur).forEach(e=>{let x=Math.min(X(e.l),W-r-11),y=Math.min(Y(e.lv)+19,B-12);if(x-px<23&&Math.abs(y-py)<23){if(py+24<=B-12)y=py+24;else{x=px+23;y=py}}px=x;py=y;const g=mk('g',{class:'mk',tabindex:0,role:'button','aria-label':'第 '+e.no+' 段 '+nm(e)});g.append(mk('circle',{cx:x,cy:y,r:16,fill:'transparent'}),mk('circle',{cx:x,cy:y,r:10.5,fill:e.live?'var(--or)':'var(--dn)',stroke:'var(--pn)','stroke-width':1.5}),mk('text',{x,y:y+4.2,'text-anchor':'middle',fill:'var(--pn)','font-size':12,'font-weight':700},e.no));g.onclick=()=>open(e.no,true);g.onkeydown=k=>{if(k.key==='Enter'||k.key===' '){k.preventDefault();open(e.no,true)}};svg.append(g)});
 /* 選到的那一段：把脈絡每一條標在走勢上，編號和右邊（手機是下面）的清單相同 */
 if(cur){const T=(cur.note.it||[]).map((q,j)=>({j,i:di(q[1]),c:PC[PH[q[0]]]||'var(--mu)'})).filter(q=>q.i>=s&&q.i<=z).sort((p,q)=>p.i-q.i),pl=[];
  T.forEach(q=>{const x=Math.max(l+9,Math.min(W-r-9,X(q.i)));let up=Y(S.c[q.i])>t+32,y0=Y(S.c[q.i]),y=y0-20,k=0;while(pl.some(o=>Math.abs(o[0]-x)<18&&Math.abs(o[1]-y)<18)&&k++<30){y-=6;if(y<t+9){y=y0+20+k*2;while(pl.some(o=>Math.abs(o[0]-x)<18&&Math.abs(o[1]-y)<18)&&y<B-10)y+=6;break}}y=Math.max(t+9,Math.min(B-9,y));pl.push([x,y]);q.x=x;q.y=y;q.y0=y0});
  T.sort((p,q)=>(p.j===hl)-(q.j===hl)).forEach(q=>{const on=q.j===hl,g=mk('g',{class:'xm','data-j':q.j});if(on)g.append(mk('line',{x1:X(q.i),x2:X(q.i),y1:t,y2:B,stroke:q.c,'stroke-width':1.5}));g.append(mk('line',{x1:X(q.i),x2:q.x,y1:q.y0,y2:q.y,stroke:q.c,opacity:.6}),mk('circle',{cx:X(q.i),cy:q.y0,r:on?4:2.5,fill:q.c}),mk('circle',{cx:q.x,cy:q.y,r:on?11:8.5,fill:q.c,stroke:'var(--pn)','stroke-width':1.5}),mk('text',{x:q.x,y:q.y+3.8,'text-anchor':'middle',fill:'var(--pn)','font-size':on?12.5:11,'font-weight':700},q.j+1));g.onclick=()=>mark(q.j,true);svg.append(g)})}
 $('.crs').innerHTML='收盤從高點跌 '+CRASH.TH*100+'% 以上算一段，共 '+E.length+' 段。色塊是下跌期間，點編號看脈絡；<span style="color:var(--or)">●</span> 是單日跌 5% 以上。縱軸是對數刻度，同樣的跌幅看起來一樣高。'}
const PC={a:'var(--dn)',p:'var(--ac)',s:'var(--up)'};
function mark(j,jump){hl=j;const v=box.querySelector('.ev.op');if(v)v.querySelectorAll('li').forEach((q,i)=>q.classList.toggle('hl',i===j));if(!V)trend();if(jump&&v){const q=v.querySelectorAll('li')[j],T=innerWidth>1000?12:$('.lf').offsetHeight+8,y=q.getBoundingClientRect();if(y.top<T||y.bottom>innerHeight-10)scrollBy({top:y.top-T-(innerWidth>1000?120:20),behavior:mo()})}}
const mo=()=>matchMedia('(prefers-reduced-motion:reduce)').matches?'auto':'smooth';
/* 時間卷軸：和大盤籌碼、頭部警報同一種操作 */
function brush(){const W=bs.clientWidth||600,H=40,P=9,q=S.c.map(Math.log),mx=Math.max(...q),mn=Math.min(...q),X=i=>P+i*(W-2*P)/(N-1),Y=v=>4+(mx-v)/(mx-mn)*(H-8);bs.setAttribute('viewBox','0 0 '+W+' '+H);bs.innerHTML='';
 bs.append(mk('rect',{x:P,y:1,width:W-2*P,height:H-2,rx:6,fill:'var(--alt)',stroke:'var(--ln)'}));E.forEach(e=>bs.append(mk('rect',{x:X(e.h),y:2,width:Math.max(1.5,X(e.l)-X(e.h)),height:H-4,fill:e.live?'var(--or)':'var(--dn)',opacity:sel===e.no?.45:.18})));
 let p='';for(let i=0;i<N;i+=5)p+=(p?'L':'M')+X(i).toFixed(1)+' '+Y(q[i]).toFixed(1);bs.append(mk('path',{d:p,fill:'none',stroke:'var(--mu)','stroke-width':1.2}));
 const a=X(vw[0]),b=X(vw[1]);bs.append(mk('rect',{x:a,y:1,width:Math.max(2,b-a),height:H-2,fill:'var(--ac)',opacity:.16}));[a,b].forEach(x=>bs.append(mk('rect',{x:x-4,y:8,width:8,height:H-16,rx:3,fill:'var(--ac)'})));
 $('.bl').textContent=ym(S.d[vw[0]])+' – '+ym(S.d[vw[1]])+'　拖曳兩端或中間'}
function range(a,b){vw=[Math.max(0,a),Math.min(N-1,b)];$('#crr').querySelectorAll('button').forEach(x=>{const n=+x.dataset.n;x.classList.toggle('on',vw[1]===N-1&&vw[0]===(n?Math.max(0,N-n):0))});tp.hidden=true;trend();brush()}
{let g=null;const at=ev=>{const b=bs.getBoundingClientRect();return Math.max(0,Math.min(N-1,Math.round((ev.clientX-b.left-9)/(b.width-18)*(N-1))))};
 bs.onpointerdown=ev=>{const i=at(ev),px=(bs.clientWidth-18)/(N-1),da=Math.abs(i-vw[0])*px,db=Math.abs(i-vw[1])*px,h=ev.pointerType==='touch'?16:9,w=vw[1]-vw[0],wide=w*px>h*3;
  g=wide&&Math.min(da,db)<=h?(da<db?{m:'a'}:{m:'b'}):{m:'p',o:i>=vw[0]&&i<=vw[1]?i-vw[0]:Math.round(w/2)};try{bs.setPointerCapture(ev.pointerId)}catch(e){}bs.onpointermove(ev)};
 bs.onpointermove=ev=>{if(!g)return;const i=at(ev),w=vw[1]-vw[0];if(g.m==='a')range(Math.min(i,vw[1]-40),vw[1]);else if(g.m==='b')range(vw[0],Math.max(i,vw[0]+40));else{const a=Math.max(0,Math.min(N-1-w,i-g.o));range(a,a+w)}};
 bs.onpointerup=bs.onpointercancel=()=>g=null}
/* 點開一段時，圖放大到這一段：含脈絡最早、最晚的日期，再多留一點前後 */
function zoom(e){const T=(e.note.it||[]).map(q=>di(q[1])),a=Math.min(e.h,...T),b=Math.max(e.l,...T),p=Math.max(15,Math.round((b-a)*.12));range(a-p,b+p)}
function align(){const{W,H}=size(),l=8,r=52,t=12,b=26,M=250,X=i=>l+i/M*(W-l-r),lo=-36,hi=12,Y=v=>t+(hi-v)/(hi-lo)*(H-t-b);
 [10,0,-10,-20,-30].forEach(v=>svg.append(mk('line',{x1:l,x2:W-r,y1:Y(v),y2:Y(v),stroke:v?'var(--ln)':'var(--mu)','stroke-width':v?1:.8}),mk('text',{x:W-r+6,y:Y(v)+4,fill:'var(--mu)','font-size':12},v+'%')));
 (W<560?[0,50,100,150,250]:[0,50,100,150,200,250]).forEach(v=>svg.append(mk('text',{x:X(v),y:H-6,'text-anchor':v?v===M?'end':'middle':'start',fill:'var(--mu)','font-size':12},v?v+(v===M?' 天':''):'起跌日')));
 const last=E[E.length-1],ord=E.filter(e=>e!==last&&e!==E[cmp]).concat(E[cmp]!==last?[E[cmp]]:[],[last]),cl=mk('clipPath',{id:'crc'});cl.append(mk('rect',{x:l,y:t,width:W-l-r,height:H-t-b}));svg.append(cl);
 const val=(e,i)=>e.h+i<N?(S.c[e.h+i]/e.hv-1)*100:null;
 ord.forEach(e=>{let p='';for(let i=0;i<=M;i++){const v=val(e,i);if(v==null)break;p+=(i?'L':'M')+X(i).toFixed(1)+' '+Y(v).toFixed(1)}const z=e===last?2:e===E[cmp]?1:0;svg.append(mk('path',{d:p,fill:'none',stroke:['var(--mu)','var(--ac)','var(--or)'][z],'stroke-width':[1,2,2.6][z],opacity:z?1:.32,'stroke-linejoin':'round','clip-path':'url(#crc)'}))});
 {const i=Math.min(M,N-1-last.h);svg.append(mk('circle',{cx:X(i),cy:Y(val(last,i)),r:4,fill:'var(--or)'}))}
 hov(l,W-r,t,H-b,x=>{const i=Math.max(0,Math.min(M,Math.round((x-l)/(W-l-r)*M))),a=[last].concat(E[cmp]!==last?[E[cmp]]:[]).map(e=>{const v=val(e,i);return v==null?'':'<br>'+e.no+'・'+esc(nm(e))+' '+p1(v)}).join('');return[X(i),'<b>起跌後第 '+i+' 個交易日</b>'+a]});
 $('.crs').innerHTML='每一段都從起跌日算起，看跌了多深、花多久。<span style="color:var(--or)">━</span> 最近一段（第 '+last.no+' 段，走了 '+(N-1-last.h)+' 天，現在離高點 '+p1((S.c[N-1]/last.hv-1)*100)+'）'+(E[cmp]!==last?'　<span style="color:var(--ac)">━</span> 第 '+E[cmp].no+' 段':'，點下面選一段來比');
 $('.cmp').innerHTML=E.slice(0,-1).map((e,i)=>'<button type="button" data-i="'+i+'" class="'+(i===cmp?'on':'')+'">'+e.no+' '+esc(nm(e))+'</button>').join('')}
function draw(){tp.hidden=true;$('.bx').classList.toggle('off',!!V);$('#crr').hidden=!!V;$('#crr').style.display=V?'none':'';$('.cmp').hidden=!V;V?align():trend();brush();box.style.setProperty('--lh',$('.lf').offsetHeight+8+'px')}
const PH={'導火線':'a','擴大':'a','政策':'p','止跌':'s'};
function body(e){const t=e.note,g=[],a=(k,v,x)=>g.push('<div><small>'+k+'</small><b>'+v+'</b>'+(x?' <i>'+x+'</i>':'')+'</div>');
 a('高點',f0(e.hv),dd(e.hd));a(e.b==null?'最低（到目前）':'最低',f0(e.lv),dd(e.ld));a('跌了多久',e.days+' 天');a('單日最大跌幅',p1(e.wr),dd(e.wd));
 a('站回季線',e.q!=null?'低點後 '+e.q+' 天':'還沒');a('回到前高',e.b!=null?'低點後 '+e.b+' 天':'還沒',e.b!=null?dd(S.d[e.bi]):'');if(e.mg!=null)a('融資餘額',p1(e.mg));
 a('國安基金',t.fund?dd(t.fund[0])+' 進場':t.n?'沒有進場':'待補',t.fund?(e.fx==null?'低點已過':'之後又跌 '+Math.abs(e.fx).toFixed(1)+'%'):'');
 return'<div class="st">'+g.join('')+'</div>'+(t.end?'<p class="nd"><b>'+(e.b==null?'目前':'怎麼化解')+'</b>'+esc(t.end)+'</p>':'<p class="nd">這一段是系統依收盤價自動抓到的，事件脈絡還沒整理。</p>')
 +'<ol>'+(t.it||[]).map((i,j)=>'<li class="'+(PH[i[0]]||'')+'" data-j="'+j+'"><span class="ph '+(PH[i[0]]||'')+'"><span class="k">'+(j+1)+'</span>'+esc(i[0])+'</span><time>'+dd(i[1])+'</time><p>'+esc(i[2])+(/^https?:/.test(i[4])?'<a href="'+esc(i[4])+'" target="_blank" rel="noopener noreferrer">'+esc(i[3])+' ↗</a>':'')+'</p></li>').join('')+'</ol>'
 +((t.q||[]).length?'<p class="qq">待查：'+t.q.map(esc).join('；')+'</p>':'')}
$('.crl').innerHTML=E.slice().reverse().map(e=>'<div class="ev'+(e.live?' lv':'')+'" data-n="'+e.no+'"><button type="button" class="eh" aria-expanded="false"><span class="no">'+e.no+'</span><span class="en"><b>'+esc(nm(e))+'</b><small>'+ym(e.hd)+' → '+ym(e.ld)+(e.note.t?'<span class="ty">　'+e.note.t.map(esc).join('・')+'</span>':'')+'</small></span><span class="dr">'+p1(e.dr)+'</span><span class="rc">'+(e.b!=null?'低點後 '+e.b+' 天回前高':'還沒回到前高')+'</span><span class="ar">▾</span></button><div class="bd" hidden></div></div>').join('');
function open(no,jump){const hd=box.querySelector('.ev[data-n="'+no+'"]'),y0=hd.getBoundingClientRect().top;sel=sel===no&&!jump?-1:no;hl=-1;box.querySelectorAll('.ev').forEach(v=>{const on=+v.dataset.n===sel,b=v.querySelector('.bd');v.classList.toggle('op',on);v.querySelector('.eh').setAttribute('aria-expanded',on);b.hidden=!on;if(on&&!b.innerHTML)b.innerHTML=body(E[no-1]);v.querySelectorAll('li.hl').forEach(q=>q.classList.remove('hl'))});
 if(V&&sel>0){V=0;$('#crv').querySelectorAll('button').forEach(x=>x.classList.toggle('on',x.dataset.v==='0'));draw()}
 if(sel>0)zoom(E[no-1]);else range(0,N-1);
 /* 上面那段收起來時，點的這一列留在原位 */
 if(!jump)scrollBy(0,hd.getBoundingClientRect().top-y0);
 else{const T=innerWidth>1000?12:$('.lf').offsetHeight+8;scrollBy({top:hd.getBoundingClientRect().top-T,behavior:mo()})}}
$('.crl').onclick=ev=>{const h=ev.target.closest('.eh');if(h)return open(+h.parentNode.dataset.n);if(ev.target.closest('a'))return;const q=ev.target.closest('li');if(q){const j=+q.dataset.j;mark(j);{const i=di(E[sel-1].note.it[j][1]);if(i<vw[0]||i>vw[1])zoom(E[sel-1])}}};
$('.crl').addEventListener('pointerover',ev=>{if(ev.pointerType!=='mouse')return;const q=ev.target.closest('li');if(q&&+q.dataset.j!==hl)mark(+q.dataset.j)});
$('#crv').onclick=ev=>{const b=ev.target.closest('button');if(!b)return;V=+b.dataset.v;$('#crv').querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b));draw()};
$('#crr').onclick=ev=>{const b=ev.target.closest('button');if(!b)return;const n=+b.dataset.n;range(n?N-n:0,N-1)};
$('.cmp').onclick=ev=>{const b=ev.target.closest('button');if(!b)return;const i=+b.dataset.i;cmp=cmp===i?E.length-1:i;draw()};
draw();range(0,N-1);{const n=+location.hash.slice(1);if(n>=1&&n<=E.length)setTimeout(()=>open(n,true),300)}let w=innerWidth;addEventListener('resize',()=>{if(innerWidth!==w){w=innerWidth;draw()}});
})();
