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
function past(){var o=[],last=-99;J.lit.forEach(function(v,i){if(v){if(i-last>20)o.push(J.d[i].replace(/-/g,'/'));last=i}});
 g('ws4').textContent='觀察中，不影響警報等級。2009 年以來亮過 20 次；21 個大跌前的高點，只有 6 個附近亮過。最近幾次：'+o.slice(-4).join('、')+'。'}
var st=document.createElement('style');st.textContent='#sw .rt{margin-top:6px;gap:8px 28px}#sw .r{align-items:baseline}#sw .r i{font-style:normal;display:inline-block;min-width:76px;text-align:right;margin-left:10px;font-size:13.5px;color:var(--mu)}#sw #ws4{display:block}';
document.head.appendChild(st);new MutationObserver(draw).observe(dt,{childList:true,characterData:true,subtree:true});
fetch('data/top-swing.json').then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(j){J=j;j.d.forEach(function(d,i){X[d]=i});past();draw()}).catch(function(){B.hidden=true})})();
