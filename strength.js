/* 藏金閣：飆股強度趨勢圖（py 2027-01-01）。動能溫度計（heat.html）和盤後整理（close.html）共用；週末整理的一行文字在 brief2.html 的 wkst()，算法相同，要一起改。
   資料 data/strength.json：theme_high.py 每天更新。走到同一個交易日數，跟上個月、前 12 個月比；滿 5 天才比。重點是和上個月的差距在拉開還是縮小（py）。
   回測 2018 年起、第 8 天以後，創高股之後 20 天：領先拉開 +2.6%（勝率 48%）、領先縮小 −0.4%（40%）、落後拉開 +2.2%、落後縮小 +3.1%
   STG.load()；STG.idx(M, '2026-12')；STG.draw(容器, M, 第幾筆, 只看到第幾天)，最後一項不填＝全部 */
(function(){
var st=document.createElement('style');st.textContent=':root{--s1:#2f55e8;--s2:#b85500}:root[data-t=dark],:root[data-theme=dark]{--s1:#8597ff;--s2:#ffa24d}.stg h3{margin:0!important;font-size:17px!important;font-weight:800;color:var(--tx)!important}.stg h3 span{margin:0!important;padding:0!important;font-size:inherit!important}.stg .su{color:var(--up)}.stg .sd{color:var(--dn)}.stg .fu{fill:var(--up);opacity:.13}.stg .fd{fill:var(--dn);opacity:.14}.stg p{margin:4px 0 0;font-size:15px;line-height:1.6;color:var(--tx)}.stg .lz{display:flex;flex-wrap:wrap;gap:2px 14px;margin:6px 0 0;font-size:13px;color:var(--tx)}.stg .lz span{white-space:nowrap}.stg .lz .q{color:var(--mu)}.stg .lz i{display:inline-block;width:15px;margin-right:5px;vertical-align:middle;border-top:3px solid var(--s1)}.stg .lz i.b{border-top:2px dashed var(--s2)}.stg .lz i.c{border-top:2px dotted var(--mu)}.stg svg{display:block;width:100%;touch-action:pan-y;margin-top:4px}.stg svg text{font-size:12px;fill:var(--mu)}.stg .g{stroke:var(--ln);stroke-width:1}.stg path{fill:none;stroke-linejoin:round}.stg .m1{stroke:var(--s1);stroke-width:3}.stg .m2{stroke:var(--s2);stroke-width:2;stroke-dasharray:6 4}.stg .m3{stroke:var(--mu);stroke-width:1.6;stroke-dasharray:2 4}.stg .b1{fill:var(--s1);opacity:.6}.stg .b1.on{opacity:1}.stg .b2{fill:var(--s2);opacity:.45}.stg .cu{stroke:var(--mu);stroke-width:1}.stg circle{fill:var(--s1)}';document.head.appendChild(st);
var at=(x,k)=>x.v[Math.min(k,x.v.length)-1],mn=x=>+x.m.slice(5),pc=v=>(v=Math.round(v),(v>0?'+':v<0?'−':'')+Math.abs(v)+'%'),pr=null;
function paint(el){var o=el._s;if(!o)return;var M=o.M,i=o.i,c=M[i],p=M[i-1],Y=M.slice(i-12,i),cv=c.v.slice(0,o.n),n=cv.length,k=Math.min(o.k||n,n),a=cv[k-1],b=at(p,k),w=Y.filter(x=>at(x,k)<a).length,N=Math.max(n,p.v.length,20),af=Array.from({length:N},(_,j)=>Y.reduce((q,x)=>q+at(x,j+1),0)/12),d=a-b,dd=Math.abs(Math.round(a)-Math.round(b)),m=mn(c),q=mn(p),E=el.children,v=E[3];
 /* 差距＝這個月減上個月同一天。g5：和 5 天前的差距比，變大＝拉開、變小＝縮小；連幾天：同一個狀態往回數 */
 var G=cv.map((z,j)=>z-at(p,j+1)),sg=G[k-1]>0,lead=1,g5=j=>j>5?Math.abs(G[j-1])-Math.abs(G[j-6])*(G[j-1]>0===G[j-6]>0?1:-1):null,wd=g5(k),wn=1;while(lead<k&&G[k-1-lead]>0===sg)lead++;if(wd!=null)while(k-wn>5&&g5(k-wn)>0===wd>0&&G[k-1-wn]>0===sg)wn++;
 var flat=Math.abs(d)<2,tt=flat?'和 '+q+' 月同期差不多':'<span class="'+(sg?'su':'sd')+'">'+(sg?'領先':'落後')+' '+q+' 月 '+dd+' 點</span>';
 var GN=c.g&&p.g?c.g[k-1]:null,GP=GN==null?null:p.g[Math.min(k,p.g.length)-1];
 E[0].innerHTML=k<5?'才第 '+k+' 天，滿 5 天再比':tt+(wd==null||flat?'':'，差距'+(wd>0?'拉開':'縮小')+'第 '+wn+' 天');
 E[1].innerHTML='第 '+k+' 個交易日：'+m+' 月 <b>'+pc(a)+'</b>，'+q+' 月 <b>'+pc(b)+'</b>'+(k<5?'':'。'+(flat?'':'已連 <b>'+lead+'</b> 天'+(sg?'領先':'落後')+'，')+'近 13 個月排第 <b>'+(13-w)+'</b>')+(GN==null?'':'。主流族群 <b>'+GN+'</b> 個，'+q+' 月同期 <b>'+GP+'</b> 個')+(k>5&&!flat&&sg&&wd<=0?'。領先卻在縮小，過去這時候創高股比較難做':'');
 E[2].innerHTML='<span><i></i>'+m+' 月</span><span><i class="b"></i>'+q+' 月</span><span><i class="c"></i>前 12 個月平均</span><span class="q">漲最多 30 檔，從月初漲多少（%）'+(c.g&&p.g?'；柱子是主流族群個數':'')+'</span>';
 var W=v.clientWidth||340,bn=c.g&&p.g,BH=bn?58:0,H=(W<560?170:200)+BH,L=34,R=bn?12:8,T=8,B=20+BH,al=cv.concat(p.v,af),hi=Math.max(...al)*1.06,lo=Math.min(0,...al),s=[5,10,20,25,50,100,200].find(z=>(hi-lo)/z<=4)||500,px=j=>L+j/(N-1)*(W-L-R),py=z=>T+(hi-z)/(hi-lo)*(H-T-B),pl=S=>S.map((z,j)=>(j?'L':'M')+px(j).toFixed(1)+','+py(z).toFixed(1)).join(''),h='';
 for(var z=Math.ceil(lo/s)*s;z<=hi;z+=s)h+='<line class="g" x1="'+L+'" x2="'+(W-R)+'" y1="'+py(z).toFixed(1)+'" y2="'+py(z).toFixed(1)+'"/><text x="'+(L-6)+'" y="'+(py(z)+4).toFixed(1)+'" text-anchor="end">'+z+'</text>';
 [1,5,10,15,20].forEach(j=>h+='<text x="'+px(j-1).toFixed(1)+'" y="'+(H-BH-4)+'" text-anchor="middle">'+(j==1?'第 1 天':j)+'</text>');
 var X=px(k-1).toFixed(1);o.g=[L,R,N,W,n];v.setAttribute('viewBox','0 0 '+W+' '+H);v.style.height=H+'px';
 /* 兩條線中間上色：領先紅、落後綠；交叉的地方切開 */
 var fl='';for(var j=0;j<n-1;j++){var a0=cv[j],a1=cv[j+1],b0=at(p,j+1),b1=at(p,j+2),d0=a0-b0,d1=a1-b1,x0=px(j),x1=px(j+1),po=A=>A.map(z=>z[0].toFixed(1)+','+py(z[1]).toFixed(1)).join(' '),pg=(A,u)=>'<polygon class="'+(u?'fu':'fd')+'" points="'+po(A)+'"/>';
  if(d0*d1<0){var r=d0/(d0-d1),c0=[x0+(x1-x0)*r,a0+(a1-a0)*r];fl+=pg([[x0,a0],c0,[x0,b0]],d0>0)+pg([c0,[x1,a1],[x1,b1]],d1>0)}else fl+=pg([[x0,a0],[x1,a1],[x1,b1],[x0,b0]],d0+d1>0)}
 /* 主流族群個數：左藍＝這個月、右橘＝上個月，同一天並排 */
 var bh='';if(bn){var cg=c.g.slice(0,n),mg=Math.max(4,...cg,...p.g),bw=Math.max(3,Math.min(11,(W-L-R)/(N-1)*.34)),by=H-4,hh=z=>z/mg*(BH-18);bh='<line class="g" x1="'+(L-bw).toFixed(1)+'" x2="'+(W-R+bw).toFixed(1)+'" y1="'+by+'" y2="'+by+'"/>';
  for(var j=0;j<N;j++){var X0=px(j),z0=cg[j],z1=p.g[j];if(z1)bh+='<rect class="b2" x="'+X0.toFixed(1)+'" y="'+(by-hh(z1)).toFixed(1)+'" width="'+bw.toFixed(1)+'" height="'+hh(z1).toFixed(1)+'" rx="1.5"/>';if(z0)bh+='<rect class="b1'+(j==k-1?' on':'')+'" x="'+(X0-bw).toFixed(1)+'" y="'+(by-hh(z0)).toFixed(1)+'" width="'+bw.toFixed(1)+'" height="'+hh(z0).toFixed(1)+'" rx="1.5"/>'}
  bh+='<text x="'+(L-bw-4).toFixed(1)+'" y="'+(by-hh(mg)+9).toFixed(1)+'" text-anchor="end">'+mg+'</text>'}
 v.innerHTML=h+bh+fl+'<path class="m3" d="'+pl(af)+'"/><path class="m2" d="'+pl(p.v)+'"/><path class="m1" d="'+pl(cv)+'"/><line class="cu" x1="'+X+'" x2="'+X+'" y1="'+T+'" y2="'+(H-B)+'"/><circle cx="'+X+'" cy="'+py(a).toFixed(1)+'" r="4.5"/>'}
window.STG={
 /* 溫度＝同一天數在前 12 個月裡贏過幾個月，換成 0～100 度；25 以下偏冷、75 以上偏熱。這個月還沒滿 5 天就看上個月整月；j 不填＝最新月份。回 {i 第幾筆,k 第幾天,t 溫度,n 說法} */
 temp(M,j){var i=j==null?M.length-1:j;if(M[i].v.length<5)i--;var k=M[i].v.length,w=M.slice(i-12,i).filter(y=>at(y,k)<M[i].v[k-1]).length,t=Math.round(w/12*100);return{i,k,w,t,n:t>=75?'偏熱':t<=25?'偏冷':'普通'}},
 load:()=>pr||(pr=fetch('data/strength.json',{cache:'no-cache'}).then(r=>r.ok?r.json():null).then(j=>j&&j.m).catch(()=>null)),
 idx:(M,m)=>M?M.findIndex((x,i)=>i>=12&&x.m===m):-1,
 draw(el,M,i,n){el.classList.add('stg');el.innerHTML='<h3></h3><p></p><div class="lz"></div><svg role="img" aria-label="這個月和上個月同一天數的飆股強度"></svg>';el._s={M,i,n:n||M[i].v.length,k:0};var v=el.children[3];
  v.onpointermove=v.onpointerdown=e=>{var r=v.getBoundingClientRect(),g=el._s.g,k=Math.max(1,Math.min(g[4],1+Math.round((e.clientX-r.left-g[0])/(g[3]-g[0]-g[1])*(g[2]-1))));if(k!==el._s.k){el._s.k=k;paint(el)}};
  v.onpointerleave=e=>{if(e.pointerType==='mouse'){el._s.k=0;paint(el)}};paint(el)}};
var rz;addEventListener('resize',()=>{clearTimeout(rz);rz=setTimeout(()=>document.querySelectorAll('.stg').forEach(paint),150)})
})();
