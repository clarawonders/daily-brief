/* 大客戶、持股連動最近一個交易日的漲跌，標在個股旁邊；再固定留一格給國際同業的指標股（股價關聯度最高的一家）：核心策略、我的自選、個股總覽共用。
   讀 data/relations.json（誰是誰的客戶）和 data/rel-px.json（scripts/rel_px.py，早上和盤後各更新一次）。
   rel-px.json 的 r＝關聯度達標的；同業沒達標不列，持股連動候選（relations.json 的 x）達標才併進 e。
   CPX.fix(relations) 給自己讀 relations.json 的頁面用，回傳併好的。
   用法：CPX.load(重畫函式)；CPX.line(代號) 回傳一行 HTML，沒有就是空字串；CPX.px(對方名稱) 回傳「+1.2%（12/24）」。只列漲跌，不代表台股會跟。 */
window.CPX=(()=>{let P=null,R=null,X={},T={},K=null;
const mg=r=>{if(!r||!r.x||!K)return r;const e={...r.e};for(const c in r.x){const a=r.x[c].filter(q=>(K[c]||{})[q[0]]);if(a.length)e[c]=(e[c]||[]).concat(a)}return{...r,e,x:null}};
const get=u=>fetch(u,{cache:'no-cache'}).then(r=>r.ok?r.json():null).catch(()=>null);
const load=cb=>(P=P||Promise.all([get('data/relations.json'),get('data/rel-px.json'),get('groups.json')]).then(([a,b,g])=>{K=(b||{}).r||null;R=mg(a);T={};for(const k in (g||{}).themes||{})for(const c of g.themes[k])(T[c]=T[c]||[]).push(k);const lo=new Date(Date.now()-7*864e5).toISOString().slice(0,10);X={};for(const k in (b||{}).p||{})if(b.p[k][1]>=lo)X[k]=b.p[k]})).then(()=>cb&&cb());
const md=d=>+d.slice(5,7)+'/'+ +d.slice(8),sg=v=>'<span style="color:var('+(v>0?'--up':v<0?'--dn':'--mu')+')">'+(v>0?'+':v<0?'−':'')+Math.abs(v).toFixed(1)+'%</span>',es=s=>String(s).replace(/[&<>"]/g,c=>'&#'+c.charCodeAt()+';');
const px=n=>X[n]?sg(X[n][0])+'<span style="color:var(--mu)">（'+md(X[n][1])+'）</span>':'';
const al=k=>({"Amazon LEO":"AWS","Tesla 機器人":"Tesla"})[k]||k;
const peer=c=>[...new Set((T[c]||[]).flatMap(k=>(R.g||{})[k]||[]))].filter(k=>X[k]&&(!K||(K[c]||{})[k])).sort((a,b)=>K?K[c][b][1]-K[c][a][1]:0);
const line=(c,n=3)=>{if(!R)return'';const o=[],S=new Set(),A=[];for(const[g,h]of[['s','客戶'],['e','連動']])for(const q of(R[g]||{})[c]||[])if(X[q[0]]&&!S.has(al(q[0]))){S.add(al(q[0]));A.push([h,q[0]])}
const pe=peer(c).filter(k=>!S.has(al(k))).slice(0,K?1:A.length?0:2),m=n-(K?pe.length:0),B=A.slice(0,m),e=A.find(x=>x[0]==='連動');if(m>1&&e&&!B.includes(e))B[m-1]=e;
let ph='';for(const[h,k]of B.concat(pe.map(k=>['同業',k]))){o.push([h===ph?'':h,k]);ph=h}
if(!o.length)return'';const ds=new Set(o.map(x=>X[x[1]][1])),one=ds.size===1;return o.map(([h,k])=>(h?'<span style="color:var(--mu)">'+h+'</span> ':'')+es(k)+' '+(one?sg(X[k][0]):px(k))).join('　')+(one?'<span style="color:var(--mu)">　'+md([...ds][0])+'</span>':'')};
return{load,line,px,fix:r=>load().then(()=>mg(r))}})();
