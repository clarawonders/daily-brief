/* 藏金閣：頭部警報頁的「動能溫度」（py 2027-01-01，觀察中）：第七顆按鈕 t、走勢圖 #pt、細節 #xt。不影響警報等級和亮燈數，也不要加進去。
   溫度和動能溫度計 heat.html 同一個算法（strength.js 的 STG.temp()）：同一個交易日數在前 12 個月裡贏過幾個月，換成 0～100 度；每月前 4 天不算。資料 data/strength.json。
   標出來的是「指數在高檔（離半年高點 3% 以內）、溫度 25° 以下」。回測之後 60 個交易日跌過一成：2018 年起 51%（同樣在高檔的日子平均 17%），但一段一段看是 13 段裡 5 段；2017 年以前 15 段裡 3 段，和平常差不多。
   2010 年起 10 次高點跌一成以上，事前 30 天內出現過的 5 次。會誤報也會漏，只當觀察 */
(function(){var $=function(i){return document.getElementById(i)},B=$('ht'),dt=$('dt'),IG=$('ig'),CH=$('pt'),RG=$('rgx'),MA=$('a'),T=window.TS;if(!B||!dt||!IG||!CH||!T)return;var BT=IG.querySelector('[data-p=t]'),Q={},K={},LT={},S=null,ok=false;
var iso=function(x){return x.trim().replace(/\//g,'-')},md=function(d){return +d.slice(5,7)+'/'+ +d.slice(8)},nm=function(t){return t>=75?'偏熱':t<=25?'偏冷':'普通'},hot=function(i){return Q[T.d[i]]!=null&&Q[T.d[i]]<=25&&T.dd[i]>=-3};
/* 雙重確認（py 2027-01-01）：指數在高檔，10 個交易日內「高檔又偏冷」和「波段跑不遠」（top-swing.json 的 lit）都出現過。兩個看的是同一件事，溫度早、跑不遠嚴，所以溫度不另外算燈。
   用這頁資料算，2018 年起 7 段：2018/7、2018/9、2020/1、2025/1、2026/9 之後跌過一成，2021/2、2022/1 沒有；符合的日子 72%，只有溫度偏冷的 28% */
var near=function(i,f){for(var j=Math.max(0,i-9);j<=i;j++)if(f(j))return true;return false},lit=function(i){return LT[T.d[i]]&&T.dd[i]>=-3},both=function(i){return T.dd[i]>=-3&&near(i,hot)&&near(i,lit)};
var st=document.createElement('style');st.textContent='#ht .g{margin-top:0}#ht .k b{font-size:20px}#ht .k small{font-size:12.5px;line-height:1.5}#ht .hd{margin-bottom:8px}#ht .why{white-space:normal}#ht a{color:var(--ac)}#ht .cap{display:block}#pt .m1{display:none}#ht .bo{margin:0 0 8px;padding:10px 12px;border-radius:10px;font-size:15px;line-height:1.6;background:color-mix(in srgb,var(--am) 16%,var(--pn))}#ig{grid-template-columns:repeat(7,minmax(0,1fr))!important}@media(max-width:700px){#pt>.cap{display:none!important}#pt .m1{display:flex;margin-top:2px}#ch>#ig{grid-template-columns:repeat(7,minmax(0,1fr))!important}#ig button{min-width:0}#ht .g{grid-template-columns:minmax(0,1fr)}}@media(max-width:380px){#ig button b,#ig button b.na{font-size:12px!important;letter-spacing:-.6px!important}}';document.head.appendChild(st);
function btn(t,c){var h='<span class="ln">動能溫度</span><span class="sn">溫度</span><b class="'+c+'">'+t+'</b>';if(BT.innerHTML!==h)BT.innerHTML=h}
function draw(){if(!ok)return;var d=iso(dt.textContent),i=T.d.indexOf(d),t=Q[d],h;if(i<0)return;
 if(t==null){var k=K[d];btn('—','na');B.innerHTML='<p class="cap">'+(k?'這個月才第 '+k+' 個交易日，滿 5 天再算。':'這天沒有資料。')+'</p>';return}
 var on=hot(i),hi=T.dd[i]>=-3,j=i,c=1;while(j>0&&hot(j-1)){j--;c++}
 btn(t+'°',on?'am':'');h='<div class="hd"><span class="big '+(on?'l2':'')+'">'+t+'° '+nm(t)+'</span><span class="why">'+(on?'指數在高檔，飆股卻很弱'+(c>1?'，連 '+c+' 天':''):hi?'指數在高檔，飆股'+(t>=75?'也很強':'中等'):'指數不在高檔，這一項不適用')+'</span></div>';
 if(both(i))h+='<p class="bo"><b>留意：「波段跑不遠」10 天內也亮過。</b>兩個一起出現，2018 年以來有 7 段，之後 60 個交易日 5 段跌過一成，比只有偏冷時多。次數少，只當提醒。</p>';
 var a=i;while(a>=0&&!hot(a))a--;if(a>=0&&!on)h+='<p class="cap">上一次「高檔又偏冷」：'+T.d[a].slice(0,4)+'/'+md(T.d[a])+(T.c[i]?'，到這天加權 '+((z)=>(z>0?'+':'')+z.toFixed(1))((T.c[i]/T.c[a]-1)*100)+'%':'')+'</p>';
 h+='<p class="cap">高檔又偏冷時，之後 60 個交易日跌過一成的：2018 年以來 13 段有 5 段；更早的 15 段只有 3 段。大跌前有一半沒出現過，所以只當觀察，不算亮燈。　<a href="heat.html">動能溫度計 →</a></p>';B.innerHTML=h}
/* 走勢圖：座標算法同 top-signal.html 的 chart()，要一起改 */
function plot(){if(!ok||CH.hidden)return;var g=RG.textContent.match(/\d{4}\/\d\d\/\d\d/g);if(!g||g.length<2)return;
 if(!S){CH.innerHTML='<div class="m1"><span><i style="background:var(--tx)"></i>動能溫度</span><span><i style="background:var(--up);opacity:.3"></i>熱</span><span><i style="background:#3b7ddd;opacity:.4"></i>冷</span><span><i style="background:var(--am);opacity:.6"></i>高檔又偏冷</span></div><div class="cap"><span><i style="background:var(--tx)"></i>動能溫度（每天）</span><span><i style="background:var(--up);opacity:.3"></i>75° 以上偏熱</span><span><i style="background:#3b7ddd;opacity:.4"></i>25° 以下偏冷</span><span><i style="background:var(--am);opacity:.6"></i>指數在高檔又偏冷</span><span>每月前 4 天不算</span></div>';
  S=document.createElementNS('http://www.w3.org/2000/svg','svg');S.id='tc';S.setAttribute('role','img');S.setAttribute('aria-label','每天的動能溫度走勢');CH.appendChild(S);['onpointerdown','onpointermove','onpointerleave'].forEach(function(k){S[k]=function(e){if(MA[k])MA[k](e)}})}
 var D=T.d,s=D.indexOf(iso(g[0])),e=D.indexOf(iso(g[1])),k=D.indexOf(iso(dt.textContent)),i,j;if(s<0||e<=s)return;
 var m=innerWidth<700,W=CHW(),H=m?130:TAB()?200:150,L=m?42:56,P=W-L-6,O=10,G=H-O-20,n=e-s,x=function(i){return L+(i-s)*P/n},y=function(v){return O+(100-v)/100*G},h='',V=function(i){return Q[D[i]]};
 h+='<rect x="'+L+'" width="'+P+'" y="'+y(100)+'" height="'+(y(75)-y(100))+'" style="fill:var(--up);opacity:.12"/><rect x="'+L+'" width="'+P+'" y="'+y(25)+'" height="'+(y(0)-y(25))+'" style="fill:#3b7ddd;opacity:.17"/>';
 for(i=s;i<=e;i++)if(hot(i)){j=i;while(j<e&&hot(j+1))j++;h+='<rect x="'+x(i-.5).toFixed(1)+'" y="'+O+'" width="'+Math.max(2.5,x(j+.5)-x(i-.5)).toFixed(1)+'" height="'+G+'" style="fill:var(--am);opacity:.42"/>';i=j}
 [0,25,75,100].forEach(function(t){h+='<line x1="'+L+'" x2="'+(W-6)+'" y1="'+y(t)+'" y2="'+y(t)+'"'+(t%100?' stroke-dasharray="5 4"':'')+' style="stroke:var('+(t%100?'--mu':'--ln')+');opacity:'+(t%100?.6:1)+'"/><text x="'+(L-6)+'" y="'+(y(t)+4)+'" text-anchor="end">'+t+'°</text>'});
 var p='';for(i=s;i<=e;i++){var v=V(i);if(v!=null)p+=(p?'L':'M')+x(i).toFixed(1)+' '+y(v).toFixed(1)}h+='<path d="'+p+'" fill="none" stroke-width="2" stroke-linejoin="round" style="stroke:var(--tx)"/>';
 for(i=0;i<5;i++){var u=Math.round(s+n*i/4);h+='<text x="'+x(u)+'" y="'+(H-4)+'" text-anchor="'+(i===0?'start':i===4?'end':'middle')+'">'+(n<180?D[u].slice(5):D[u].slice(2,7)).replace('-','/')+'</text>'}
 if(k>=s&&k<=e){h+='<line x1="'+x(k)+'" x2="'+x(k)+'" y1="'+O+'" y2="'+(O+G)+'" style="stroke:var(--tx)"/>';if(V(k)!=null)h+='<circle cx="'+x(k)+'" cy="'+y(V(k))+'" r="5" stroke-width="2" style="fill:var(--tx);stroke:var(--pn)"/>'}
 S.setAttribute('viewBox','0 0 '+W+' '+H);S.innerHTML=h}
var all=function(){draw();plot()},bad=function(){BT.hidden=true;if(window.TSP&&BT.getAttribute('aria-pressed')==='true')TSP('b')};
[dt,RG].forEach(function(e){new MutationObserver(all).observe(e,{childList:true,characterData:true,subtree:true})});IG.addEventListener('click',function(){setTimeout(plot,0)});addEventListener('resize',function(){setTimeout(plot,170)});
Promise.all([fetch('data/strength.json',{cache:'no-cache'}).then(function(r){if(!r.ok)throw 0;return r.json()}),fetch('data/top-swing.json').then(function(r){return r.json()}).catch(function(){return{d:[],lit:[]}})]).then(function(z){var j=z[0],M=j.m,at=function(z,k){return z.v[Math.min(k,z.v.length)-1]};
 M.forEach(function(c,i){if(i<12)return;c.v.forEach(function(v,q){var d=c.m+'-'+('0'+c.d[q]).slice(-2);K[d]=q+1;if(q>3)Q[d]=Math.round(M.slice(i-12,i).filter(function(z){return at(z,q+1)<v}).length/12*100)})});z[1].d.forEach(function(d,i){if(z[1].lit[i])LT[d]=1});ok=true;all()}).catch(bad)})();
