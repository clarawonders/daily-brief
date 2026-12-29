/* 藏金閣：頭部警報頁的「波段跑不遠」觀察項目（py 2026-12-28 提的看法）。
   資料 data/top-swing.json 每天由 daily-trade.yml 更新，計算程式在 GitHub Secrets 的 TOPSWING；規則不寫在公開檔案。
   只當觀察，不影響警報等級。 */
(function(){var B=document.getElementById('sw'),dt=document.getElementById('dt');if(!B||!dt)return;
var g=function(i){return document.getElementById(i)},J=null,X={};
B.innerHTML='<div class="hd"><span class="big" id="ws1"></span><span class="why" id="ws2"></span></div><div class="two rt"><div><div class="cap">最近買強勢股的人，現在怎麼樣</div><div id="ws3"></div></div><div><div class="cap">過去亮起後，大盤 60 個交易日內</div>'+
'<div class="r"><span>先跌 5%</span><span><b>50%</b><i>平常 29%</i></span></div><div class="r"><span>先漲 5%</span><span><b>35%</b><i>平常 46%</i></span></div></div></div><p class="cap" id="ws4"></p>';
function rk(a,i){var n=0,k=0;for(var j=Math.max(0,i-249);j<=i;j++)if(a[j]!=null){n++;if(a[j]<=a[i])k++}return n>=120?Math.round(k/n*100):null}
function word(p){return p==null?'':p>=80?'一年來很高':p>=60?'一年來偏高':p>40?'一年來普通':p>20?'一年來偏低':'一年來很低'}
function draw(){if(!J)return;var i=X[dt.textContent.trim().replace(/\//g,'-')],s,w,l='l0',a=i==null?null:J.rt[i],b=i==null?null:J.far[i];
 if(a==null||b==null){s='缺資料';w='這一天沒有資料'}
 else if(!J.hi[i]){s='不適用';w='大盤不在高檔，或已在月線下'}
 else if(J.lit[i]){s='波段跑不遠';w='漲了又跌回的變多，跑遠的變少';l='l3'}
 else{s='波段沒有亮';w='沒亮不代表安全';l='l1'}
 g('ws1').textContent=s;g('ws1').className='big '+l;g('ws2').textContent=dt.textContent+(innerWidth<700?' ':'　')+w;
 g('ws3').innerHTML=[['漲過又跌回去',a],['漲超過 10%',b]].map(function(q,k){return '<div class="r"><span>'+q[0]+'</span><span><b>'+(q[1]==null?'—':Math.round(q[1])+'%')+'</b><i>'+(q[1]==null?'':word(rk(k?J.far:J.rt,i)))+'</i></span></div>'}).join('')}
/* 走勢圖：接在融資維持率圖下面，日期範圍和點選跟著上面的圖（座標算法同 top-signal.html 的 chart()，要一起改） */
var CH=g('pw')||g('ch'),RG=g('rgx'),MA=g('a'),S=null;
function plot(){if(!J||!CH||!RG||!MA||!window.TS)return;var q=RG.textContent.match(/\d{4}\/\d\d\/\d\d/g);if(!q||q.length<2)return;
 if(!S){var c=document.createElement('div');c.className='cap';c.innerHTML='<span>觀察中</span><span><i style="background:var(--up)"></i>漲過又跌回去</span><span><i style="background:var(--ac)"></i>漲超過 10%</span><span><i style="background:#f59e0b;opacity:.6"></i>亮起</span><span>大盤不在高檔時變淡</span>';CH.appendChild(c);
  S=document.createElementNS('http://www.w3.org/2000/svg','svg');S.id='wc';S.setAttribute('role','img');S.setAttribute('aria-label','漲過又跌回去、漲超過 10% 的比例走勢');CH.appendChild(S);
  ['onpointerdown','onpointermove','onpointerleave'].forEach(function(k){S[k]=function(e){if(MA[k])MA[k](e)}})}
 var D=window.TS.d,iso=function(x){return x.trim().replace(/\//g,'-')},s=D.indexOf(iso(q[0])),e=D.indexOf(iso(q[1])),k=D.indexOf(iso(dt.textContent));if(s<0||e<=s)return;
 var m=innerWidth<700,W=CHW(),H=m?130:TAB()?200:160,L=m?42:56,P=W-L-6,G=H-28,n=e-s,A=function(a,i){var j=X[D[i]];return j==null?null:a[j]},top=60,i;
 for(i=s;i<=e;i++)top=Math.max(top,A(J.rt,i)||0,A(J.far,i)||0);top=Math.ceil(top/20)*20;
 var x=function(i){return L+(i-s)*P/n},y=function(v){return 8+(top-v)/top*G},h='';
 for(i=s;i<=e;i++)if(A(J.lit,i)){var w=Math.max(4,P/n);h+='<rect x="'+(x(i)-w/2).toFixed(1)+'" y="8" width="'+w.toFixed(1)+'" height="'+G+'" style="fill:#f59e0b;opacity:.4"/>'}
 for(var t=0;t<=top;t+=20)h+='<line x1="'+L+'" x2="'+(W-6)+'" y1="'+y(t)+'" y2="'+y(t)+'" style="stroke:var(--ln)"/><text x="'+(L-6)+'" y="'+(y(t)+4)+'" text-anchor="end">'+t+'%</text>';
 [[J.far,'--ac'],[J.rt,'--up']].forEach(function(z){var o=['',''],pv=null;for(var i=s;i<=e;i++){var v=A(z[0],i);if(v!=null&&pv!=null)o[A(J.hi,i)?1:0]+='M'+x(i-1).toFixed(1)+' '+y(pv).toFixed(1)+'L'+x(i).toFixed(1)+' '+y(v).toFixed(1);pv=v}
  o.forEach(function(d,j){if(d)h+='<path d="'+d+'" fill="none" stroke-linecap="round" stroke-width="'+(j?2:1.4)+'" style="stroke:var('+z[1]+');opacity:'+(j?1:.35)+'"/>'})});
 for(i=0;i<5;i++){var u=Math.round(s+n*i/4);h+='<text x="'+x(u)+'" y="'+(H-4)+'" text-anchor="'+(i===0?'start':i===4?'end':'middle')+'">'+(n<180?D[u].slice(5):D[u].slice(2,7)).replace('-','/')+'</text>'}
 if(k>=s&&k<=e){h+='<line x1="'+x(k)+'" x2="'+x(k)+'" y1="8" y2="'+(8+G)+'" style="stroke:var(--tx)"/>';[[J.far,'--ac'],[J.rt,'--up']].forEach(function(z){var v=A(z[0],k);if(v!=null)h+='<circle cx="'+x(k)+'" cy="'+y(v)+'" r="4.5" style="fill:var('+z[1]+');stroke:var(--pn)" stroke-width="2"/>'})}
 S.setAttribute('viewBox','0 0 '+W+' '+H);S.innerHTML=h}
function past(){var o=[],last=-99;J.lit.forEach(function(v,i){if(v){if(i-last>20)o.push(J.d[i].replace(/-/g,'/'));last=i}});
 g('ws4').textContent='觀察中，不影響警報等級。2009 年以來亮過 20 次；21 個大跌前的高點，只有 5 個在離高點 5% 以內亮過。最近幾次：'+o.slice(-4).join('、')+'。走勢在下面，按「波段跑不遠」。'}
var st=document.createElement('style');st.textContent='#sw .rt{margin-top:6px;gap:8px 28px}#sw .r{align-items:baseline}#sw .r i{font-style:normal;display:inline-block;min-width:76px;text-align:right;margin-left:10px;font-size:13.5px;color:var(--mu)}#sw #ws4{display:block}';
document.head.appendChild(st);new MutationObserver(draw).observe(dt,{childList:true,characterData:true,subtree:true});if(RG)new MutationObserver(plot).observe(RG,{childList:true,characterData:true,subtree:true});new MutationObserver(plot).observe(dt,{childList:true,characterData:true,subtree:true});addEventListener('resize',function(){setTimeout(plot,160)});
fetch('data/top-swing.json').then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(j){J=j;j.d.forEach(function(d,i){X[d]=i});past();draw();plot()}).catch(function(){B.hidden=true;var b=document.querySelector('#ig [data-p=w]');if(b){b.hidden=true;if(window.TSP&&b.getAttribute('aria-pressed')==='true')TSP('b')}})})();
