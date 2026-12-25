/* 個股總覽 chips.html：走勢圖上的大盤重挫、公司事件、2011 年起長期走勢，以及「大跌時的表現」表。
   事件定義只有一份：crash-data.js＋crash.js（CRASH.list()）。個股長期週線與歷次表現：crash/（scripts/build_crash_stocks.py 產生，不必每天跑）。
   最近一年內的大跌，直接用頁面上的每日收盤算，所以進行中的那一段每天會自己更新。
   對外：CS.load(代號, 重畫) → CS.marks(...)、CS.long(...)、CS.table(...) */
window.CS=(()=>{
const JMP=.105,A=[...Array(92)].map((_,i)=>String.fromCharCode(35+i)).filter(c=>c!=='\\').join(''),K=A.length;
let meta=null,boot=null;const SH={};
const js=u=>new Promise((ok,no)=>{const s=document.createElement('script');s.src=u;s.onload=ok;s.onerror=no;document.head.appendChild(s)}),get=u=>fetch(u).then(r=>{if(!r.ok)throw 0;return r.json()});
const ready=()=>boot||(boot=Promise.all([js('crash-data.js'),window.MC?0:js('market-chips.js'),get('crash/meta.json').then(m=>meta=m)]).then(()=>js('crash.js')).catch(e=>{boot=null;throw e}));
const D={};
async function load(c){await ready();const k=c.slice(0,2);await(SH[k]||(SH[k]=get('crash/'+k+'.json').catch(()=>({}))));const v=(await SH[k])[c];D[c]=v||null}
/* 日報酬連乘，單日超過 10.5% 視為除權／減資，不計（和 build_crash_stocks.py 相同） */
function chain(F,a,b){let i=F.d.indexOf(a),j=F.d.indexOf(b);if(i<0||j<0)return null;while(i>0&&F.c[i]==null)i--;let r=1,p=F.c[i];if(p==null)return null;for(let k=i+1;k<=j;k++){const v=F.c[k];if(v==null)continue;const g=v/p;if(Math.abs(g-1)<=JMP)r*=g;p=v}return(r-1)*100}
/* 每段：r 個股報酬、pc 贏過幾 % 的股票、now 起跌到現在 */
function rows(c,F){if(!window.CRASH||!meta)return null;const v=D[c],S=CRASH.S,L=F.d[F.d.length-1];return CRASH.list().map(e=>{const k=meta.ev.findIndex(x=>x[0]===e.hd&&x[1]===e.ld),q=v&&k>=0?v[0][k]:null;let r=q?q[0]:null,pc=q?q[1]:null;if(r==null)r=chain(F,e.hd,e.ld);
 const o={e,r,pc,df:r==null?null:r-e.dr};if(e.b==null){const i=S.d.indexOf(L);const n=chain(F,e.hd,L);if(i>0&&n!=null)o.now=[n,(S.c[i]/e.hv-1)*100]}return o})}
/* 長期週線，接上每日收盤 */
function long(c,F){const v=D[c];if(!v||!meta)return null;const[,k0,m,st,w]=v,d=[],p=[];for(let i=0;i<w.length/2;i++){d.push(meta.d[k0+i]);p.push(m*Math.exp((A.indexOf(w[2*i])*K+A.indexOf(w[2*i+1]))*st))}
 let last=d[d.length-1],pv=null,f=1;const j=F.d.indexOf(last);if(j>=0)pv=F.c[j];const n=p.length;F.d.forEach((x,i)=>{const z=F.c[i];if(x<=last||z==null)return;if(pv&&Math.abs(z/pv-1)>JMP)f*=z/pv;pv=z;d.push(x);p.push(z/f)});if(f!==1)for(let i=0;i<p.length;i++)p[i]*=f;return{d,p}}
/* 公司事件：財報用法定期限、月營收用每月 10 日（實際公布多半更早）；法說會、公告用事件日曆與近 14 天公告 */
function firm(c,F,fin,feed){const o=[],a=F.d[0],b=F.d[F.d.length-1],put=(d,k,t)=>{if(d<a||d>b)return;let i=F.d.findIndex(x=>x>=d);if(i>=0)o.push({i,k,t})};
 if(fin&&fin.v)fin.q.forEach((q,i)=>{if(fin.v.e[i]==null)return;const y=2000+ +q.slice(0,2),n=+q[3],p=i>=4?fin.v.e[i-4]:null;put([y+'-05-15',y+'-08-14',y+'-11-14',(y+1)+'-03-31'][n-1],'財',q+' 財報：EPS '+fin.v.e[i].toFixed(2)+' 元'+(p!=null?'，去年同季 '+p.toFixed(2)+' 元':'')+'（法定期限）')});
 (F.y||[]).forEach((v,i)=>{const m=(F.rm||[])[i];if(v==null||!m)return;let[y,n]=m.split('/').map(Number);y+=1911;if(++n>12){n=1;y++}put(y+'-'+String(n).padStart(2,'0')+'-10','營',m+' 營收年增 '+(v>0?'+':'')+v.toFixed(1)+'%（10 日前公布）')});
 ((window.CAL||{}).e||[]).forEach(e=>{if(e.c0===c&&e.k==='法說會'&&e.d.length===10)put(e.d,'法',e.t)});
 (feed||[]).forEach(x=>{if(x.c===c&&!/法說會|法人說明會/.test(x.t))put(x.d,'告',x.t.slice(0,46))});return o}
const OPT=()=>{try{return{m:1,f:1,r:0,...JSON.parse(localStorage.getItem('cs-opt')||'{}')}}catch(e){return{m:1,f:1,r:0}}};
return{load,rows,long,firm,OPT,set(k,v){const o=OPT();o[k]=v;try{localStorage.setItem('cs-opt',JSON.stringify(o))}catch(e){}}}})();
