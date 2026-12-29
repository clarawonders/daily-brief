/* 藏金閣：頭部警報頁的總結、指標按鈕上的數字，和觀察項目「新高新低」「櫃買背離」（py 2026-12-29）。
   資料：data/top-div-hist.json（到 base 為止，固定）＋ data/top-div.json（daily-trade.yml 每天更新）。計算程式在 GitHub Secrets 的 TOPDIV，規則不寫在公開檔案。
   只當觀察，不影響警報等級和守夜鴞。總結只把頁面上已算好的狀態寫成幾句，不另外判斷。 */
(function(){var $=function(i){return document.getElementById(i)},T=window.TS,IG=$('ig'),dt=$('dt'),MA=$('a'),RG=$('rgx');if(!T||!IG||!dt)return;
var X={},PK=[],LW=[],W=null,HS=null,HC=null,iso=function(x){return x.trim().replace(/\//g,'-')},fd=function(d){return d.replace(/-/g,'/')},sg=function(v){return(v>0?'+':'')+v.toFixed(1)},p1=function(v){return v.toFixed(1)+'%'},NM=['同步','留意','背離','反彈無力'];
var js=function(u){return fetch(u).then(function(r){if(!r.ok)throw 0;return r.json()})},txt=function(i){var e=$(i);return e?e.textContent:''};
function put(J){var q=function(k,i){var v=(J[k]||[])[i];return v==null?null:v};J.d.forEach(function(d,i){X[d]={o:J.o[i],v:q('v',i),l:q('l',i),n:q('n',i),s:J.s[i],g:J.g[i],r:J.r[i],q:J.q[i]}})}
/* ---- 五個燈：哪一天亮哪幾個（總結的「亮燈」和圖底部紅色條共用） */
var SL=null;function lights(i){var a=[],o=X[T.d[i]],u=i;if(!(T.lv[i]>0))return a;while(u>i-3&&u>0&&T.mr&&T.mr[u]==null)u--;
 if(T.x[i]>=25)a.push('熱門股倒下');if(T.nar[i]>=2)a.push('資金變窄');if(T.mr&&T.mr[u]>=177)a.push('融資過熱');if(SL&&SL[T.d[i]])a.push('波段跑不遠');if(o&&o.s>=2)a.push('櫃買'+NM[o.s]);return a}
/* ---- 加權圖上的櫃買線、底部色條（top-signal.html 的 chart() 會來拿） */
function ready(){
 window.OTV=function(s,e){var b=s;while(b<e&&!X[T.d[b]])b++;var B=X[T.d[b]],o=[];for(var i=s;i<=e;i++){var r=X[T.d[i]];o.push(B&&r?r.o/B.o*T.c[b]:null)}return o};
 /* 重大事件標註：[台股反應那天, 標籤, 說明, 重要度]。日期、說法和 data/crash-notes.json（重挫頁）一致，新增時兩邊一起看；放不下的只畫線不寫字（重要度高的先放） */
 var EV=[['2015-08-24','陸股股災','中國股災、人民幣貶值',2],['2018-02-06','美股急跌','美股急跌，台股跟著重挫',1],['2018-10-11','貿易戰','升息、中美貿易戰',2],['2020-01-30','疫情','新冠疫情，春節後第一個交易日',4],['2021-05-12','本土疫情','國內本土疫情爆發',2],['2022-02-24','俄烏戰爭','俄羅斯入侵烏克蘭',3],['2022-10-11','晶片禁令','美國公布晶片管制後補跌',1],['2024-08-05','日圓平倉','日圓套利平倉、美國衰退疑慮',3],['2025-04-07','關稅','川普對等關稅，連假後補跌',4],['2026-03-04','美伊戰爭','美伊戰事升溫',2],['2026-04-08','美伊停火','美伊宣布停火兩週，台股大漲 4.6%',1],['2026-07-17','韓股槓桿','韓國槓桿、台積電法說失望',3],['2026-10-15','AI 融資','AI 融資疑慮、升息預期',4],['2026-11-16','輝達換帥','黃仁勳辭去輝達執行長、新晶片延後疑慮',2]];
 window.OTE=function(s,e,x,y,l,r,bt){var h=rcm(s,e,x,y,bt-38),R=[[],[]];EV.map(function(v){return{i:T.d.indexOf(v[0]),v:v}}).filter(function(q){return q.i>=s&&q.i<=e}).sort(function(a,b){return b.v[3]-a.v[3]||b.i-a.i}).forEach(function(q){var c=x(q.i),w=q.v[1].replace(/[ -~]/g,'').length*12+q.v[1].replace(/[^ -~]/g,'').length*7+8,a=Math.max(l,Math.min(r-w,c-w/2)),k=[1,0].filter(function(n){return R[n].every(function(z){return a>z[1]+3||a+w<z[0]-3})})[0],Y=y(q.i)-3;
  if(k==null){h='<line x1="'+c+'" x2="'+c+'" y1="40" y2="'+Y+'" style="stroke:var(--mu);opacity:.55" stroke-dasharray="2 3"/>'+h;return}R[k].push([a,a+w]);var t=2+k*20;
  h='<line x1="'+c+'" x2="'+c+'" y1="'+(t+17)+'" y2="'+Y+'" style="stroke:var(--mu);opacity:.55" stroke-dasharray="2 3"/>'+h+'<g data-ev="'+q.i+'" style="cursor:pointer"><title>'+q.v[0].replace(/-/g,'/')+' '+q.v[2]+'</title><rect x="'+a.toFixed(1)+'" y="'+t+'" width="'+w+'" height="17" rx="4" style="fill:var(--pn);stroke:var(--mu)"/><text x="'+(a+w/2).toFixed(1)+'" y="'+(t+12.8)+'" text-anchor="middle" style="font-size:12px;font-weight:600;fill:var(--tx)">'+q.v[1]+'</text></g>'});return h};
 window.OTB=function(s,e,x,y){var h='<rect x="'+x(s)+'" y="'+(y-29)+'" width="'+(x(e)-x(s))+'" height="29" style="fill:var(--pn)"/>';for(var i=s;i<=e;){var r=X[T.d[i]],g=r&&r.s;if(g>=2){var j=i;while(j<e&&X[T.d[j+1]]&&X[T.d[j+1]].s===g)j++;var a=x(i-.5);h+='<rect x="'+a.toFixed(1)+'" y="'+(y-27)+'" width="'+Math.max(2,x(j+.5)-a).toFixed(1)+'" height="9" style="fill:'+(g===3?'#8b5cf6':'#ea7a00')+'"/>';i=j+1}else i++}
  /* 下排：3 燈以上的日子相隔 20 個交易日內（或畫面上會疊到）併成一個標籤，寫那一段最多亮幾燈 */
  var R=[],Z=16;for(i=s;i<=e;i++){var n=lights(i).length;if(n<3)continue;var q=R[R.length-1];if(q&&(i-q.b<=20||x(i)-x(q.b)<2||x(i)-Math.max(x(q.b),x(q.a)+Z)<2)){q.b=i;q.n=Math.max(q.n,n)}else R.push({a:i,b:i,n:n})}
  R.forEach(function(q){var w=Math.max(Z,x(q.b)-x(q.a)),l=Math.max(x(s),Math.min(x(e)-w,(x(q.a)+x(q.b)-w)/2)),k=q.n>3?4:3;h+='<rect x="'+l.toFixed(1)+'" y="'+(y-16)+'" width="'+w.toFixed(1)+'" height="16" rx="4" style="fill:var(--l'+k+')"/><text x="'+(l+w/2).toFixed(1)+'" y="'+(y-3.8)+'" text-anchor="middle" style="font-size:12px;font-weight:800;fill:var(--t'+k+')">'+q.n+'</text>'});return h};
 [].forEach.call(document.querySelectorAll('.ox'),function(n){n.hidden=false});dispatchEvent(new Event('resize'))}
/* 新高新低走勢（12/29 py 要求三條線一起看，取消「看頭部／看底部」切換）：0 在中間，往上 v＝近 20 個交易日內至少創過一次一年新高的占比、n＝一個月新高占比 3 日平均；
   往下 l＝當天創一年新低的占比（累積的試過，不可靠）。上下同一個刻度。上半虛線＝每波指數高點，下半虛線＝每波低點。mode() 只決定下面先放高點表還是低點表，照最新一天。 */
var mode=function(){return T.dd[T.dd.length-1]>=-10?'t':'b'};
/* ---- 新高新低走勢圖（座標算法同 top-signal.html 的 chart()，要一起改） */
function plot(){var CH=$('ph');if(!W||!CH||CH.hidden)return;var g=RG.textContent.match(/\d{4}\/\d\d\/\d\d/g);if(!g||g.length<2)return;
 if(!HS){HC=document.createElement('div');HC.className='cap';HC.innerHTML='<span><i style="background:var(--up)"></i>一年新高（近 20 日內創過）</span><span><i style="background:#f59e0b"></i>一個月新高（3 日平均）</span><span><i style="background:var(--dn)"></i>一年新低（當天）</span><span><i style="background:var(--dn);opacity:.3"></i>底色：新低多過一月新高</span><span>虛線：每波高點、低點</span>';CH.appendChild(HC);HS=document.createElementNS('http://www.w3.org/2000/svg','svg');HS.id='hc';HS.setAttribute('role','img');HS.setAttribute('aria-label','創一年新高、一個月新高、一年新低的股票占比走勢');CH.appendChild(HS);
  ['onpointerdown','onpointermove','onpointerleave'].forEach(function(k){HS[k]=function(e){if(MA[k])MA[k](e)}})}
 var D=T.d,s=D.indexOf(iso(g[0])),e=D.indexOf(iso(g[1])),k=D.indexOf(iso(dt.textContent)),i;if(s<0||e<=s)return;
 var m=innerWidth<700,WD=CHW(),H=m?272:TAB()?290:innerHeight<820?216:268,L=m?42:56,P=WD-L-6,T0=20,G=H-T0-36,n=e-s,u=5,w=5,A=function(i,j){var r=X[D[i]];return r?r[j]:null};
 for(i=s;i<=e;i++){u=Math.max(u,A(i,'v')||0,A(i,'n')||0);w=Math.max(w,A(i,'l')||0)}var sp=u+w>70?20:u+w>30?10:5;u=Math.ceil(u/5)*5;w=Math.ceil(w/5)*5;   /* 上下留白貼近資料（12/29 py：筆電上太高），格線照 sp；最深的新低不截斷，要比每次有沒有變少 */
 var x=function(i){return L+(i-s)*P/n},y=function(v){return T0+(u-v)/(u+w)*G},h='',LN=[['n','#f59e0b',1.5,1],['v','var(--up)',2.4,1],['l','var(--dn)',1.8,-1]];
 /* 底色：一年新低（3 日平均）多過一個月新高（3 日平均） */
 var X3=function(i){var a=0,c=0;for(var q=Math.max(0,i-2);q<=i;q++){var v=A(q,'l');if(v!=null){a+=v;c++}}var o=A(i,'n');return c&&o!=null&&a/c>o};
 for(i=s;i<=e;i++)if(X3(i)){var j0=i;while(j0<e&&X3(j0+1))j0++;h+='<rect x="'+x(i-.5).toFixed(1)+'" y="'+T0+'" width="'+Math.max(1.5,x(j0+.5)-x(i-.5)).toFixed(1)+'" height="'+G+'" style="fill:var(--dn);opacity:.2"/>';i=j0}
 for(var t=-Math.floor(w/sp)*sp;t<=u;t+=sp)h+='<line x1="'+L+'" x2="'+(WD-6)+'" y1="'+y(t)+'" y2="'+y(t)+'" style="stroke:'+(t?'var(--ln)':'var(--mu)')+'"/><text x="'+(L-6)+'" y="'+(y(t)+4)+'" text-anchor="end">'+Math.abs(t)+'%</text>';
 LN.forEach(function(j){var p='',f='',on=0,a=0;for(var i=s;i<=e;i++){var v=A(i,j[0]);if(v==null){if(on)f+='L'+x(i-1).toFixed(1)+' '+y(0)+'Z';on=0;continue}var q=x(i).toFixed(1)+' '+y(v*j[3]).toFixed(1);p+=(on?'L':'M')+q;f+=on?'L'+q:'M'+x(i).toFixed(1)+' '+y(0)+'L'+q;on=1}if(on)f+='L'+x(e).toFixed(1)+' '+y(0)+'Z';if(j[3]<0)h+='<path d="'+f+'" style="fill:'+j[1]+';opacity:.16"/>';h+='<path d="'+p+'" fill="none" stroke-width="'+j[2]+'" stroke-linejoin="round" style="stroke:'+j[1]+'"/>'});
 [[PK,0],[LW,1]].forEach(function(z){var ed=[];z[0].slice().reverse().forEach(function(r){var i=D.indexOf(r[0]);if(i<s||i>e)return;var c=x(i),q=Math.max(L+14,Math.min(WD-20,c));h+='<line x1="'+c+'" x2="'+c+'" y1="'+(z[1]?y(0):T0-3)+'" y2="'+(z[1]?T0+G+3:y(0))+'" stroke-dasharray="3 3" style="stroke:var(--mu)"/>';
  if(ed.every(function(p){return Math.abs(p-q)>42})){h+='<text class="wl" x="'+q+'" y="'+(z[1]?T0+G+15:T0-7)+'" text-anchor="middle">'+(z[1]?p1(r[2]):r[0].slice(5).replace('-','/'))+'</text>';ed.push(q)}})});
 for(i=0;i<5;i++){var f=Math.round(s+n*i/4);h+='<text x="'+x(f)+'" y="'+(H-4)+'" text-anchor="'+(i===0?'start':i===4?'end':'middle')+'">'+(n<180?D[f].slice(5):D[f].slice(2,7)).replace('-','/')+'</text>'}
 if(k>=s&&k<=e){h+='<line x1="'+x(k)+'" x2="'+x(k)+'" y1="'+T0+'" y2="'+(T0+G)+'" style="stroke:var(--tx)"/>';
 LN.forEach(function(j){var v=A(k,j[0]);if(v!=null)h+='<circle cx="'+x(k)+'" cy="'+y(v*j[3])+'" r="4.5" stroke-width="2" style="fill:'+j[1]+';stroke:var(--pn)"/>'})}
 HS.setAttribute('viewBox','0 0 '+WD+' '+H);HS.innerHTML=h}
/* ---- 每波高點表 */
function waves(){var B=$('wv');if(!B||!W)return;var lo=mode()==='b'&&LW.length,U=document.createElement('div'),V=document.createElement('div'),F=document.createElement('details');highs(U);if(LW.length)lows(V);F.className='ot';F.innerHTML='<summary>'+(lo?'每波高點的一年新高':'每波低點的一年新低')+'</summary>';F.appendChild(lo?U:V);B.textContent='';B.appendChild(lo?V:U);if(LW.length)B.appendChild(F)}
function highs(B){var wd=function(k){return k===0?'重新起算':k>0?'擴大':k===-1?'縮小':'連縮 '+(-k)+' 波'},tw=function(a,b){return'<b>'+(a==null?'—':a+' 家')+'</b><small>'+(b==null?'':p1(b))+'</small>'};
 var tr=function(r){return'<tr><td>'+fd(r[0])+'<small>'+r[1].toLocaleString('en-US')+'</small></td><td>'+tw(r[5],r[2])+'</td><td'+(r[3]<=-2?' class="wx"':r[3]===0?' class="mu"':'')+'>'+wd(r[3])+'</td><td>'+(r[4]==null?'—':r[4].toFixed(0)+'%')+(r[8]?'<sup>*</sup>':'')+'</td></tr>'};
 var R=W.rows.slice().reverse(),TH='<tr><th>指數高點</th><th>一年新高</th><th>新高變化</th><th>後來最深</th></tr>',c=3;
 B.innerHTML='<div class="hd"><span class="big">'+W.big+'</span><span class="why">'+W.why+'</span></div><div class="tw"><table>'+TH+R.slice(0,c).map(tr).join('')+'</table></div><details><summary>更早的 '+(R.length-c)+' 波</summary><div class="tw"><table>'+TH+R.slice(c).map(tr).join('')+'</table></div></details><p class="cap">'+fd(W.day).slice(5)+'：一年新高 '+W.hn+' 家。'+W.note+(R.some(function(r){return r[8]})?'* 還沒漲回高點，數字可能再變。':'')+'</p><p class="cap">2009 年以來連縮 2 波只有 3 次，後來都跌超過兩成；但 6 次跌超過兩成的高點，有 3 次事前沒有連縮。</p>'}
/* ---- 每波低點表（看底部）。r＝[日期, 加權, 新低%, 0 沒得比／-1 變少／1 變多, 反彈成立後 60 日內比低點再跌多少%, 已過幾天] */
function lows(B){var R=LW.slice().reverse(),c=4,ok=function(r){return r[5]>=60||r[4]<0},S=function(k){var a=LW.filter(function(r){return r[3]===k&&ok(r)});return[a.length,a.filter(function(r){return r[4]<0}).length]},a=S(-1),b=S(1),f=R[0];
 var tr=function(r){return'<tr><td>'+fd(r[0])+'<small>'+r[1].toLocaleString('en-US')+'</small></td><td><b>'+p1(r[2])+'</b></td><td'+(r[3]<0?' class="wx"':r[3]?'':' class="mu"')+'>'+(r[3]<0?'變少':r[3]?'變多':'沒得比')+'</td><td>'+(r[4]<0?'破底 '+r[4].toFixed(0)+'%':r[5]<60?'<span class="mu">第 '+r[5]+' 天，沒破</span>':'沒破')+'</td></tr>'},TH='<tr><th>指數低點</th><th>一年新低</th><th>比前一低點</th><th>之後 60 日</th></tr>';
 B.innerHTML='<div class="hd"><span class="big">'+(f[3]<0?'新低變少':f[3]?'新低變多':'沒有前一低點可比')+'</span><span class="why">最近低點 '+fd(f[0]).slice(5)+'，創一年新低的股票 '+p1(f[2])+'</span></div><div class="tw"><table>'+TH+R.slice(0,c).map(tr).join('')+'</table></div><details><summary>更早的 '+(R.length-c)+' 個低點</summary><div class="tw"><table>'+TH+R.slice(c).map(tr).join('')+'</table></div></details><p class="cap">指數再探低點時，創新低的股票比前一個低點少，代表賣壓在退。2008 年以來變少的 '+a[0]+' 次，之後 60 個交易日又破底的有 '+a[1]+' 次；變多的 '+b[0]+' 次，又破底 '+b[1]+' 次。次數很少，只當觀察。低點要反彈一段才會列出來。</p>'}
function otc(){var e=$('xo'),R=X[iso(dt.textContent)];if(!e)return;e.innerHTML=(R&&R.g!=null?'<div class="r"><span>櫃買離半年高點</span><b>'+sg(R.g)+'%</b></div><div class="r"><span>近 60 日比加權多漲或少漲</span><b>'+sg(R.r)+' 個百分點</b></div><div class="r"><span>櫃買離季線</span><b>'+sg(R.q)+'%</b></div>':'<div class="r"><span>這一天沒有資料</span></div>')+'<p class="cap">背離：加權在高檔，櫃買沒跟上。反彈無力：加權彈回高點附近，櫃買還在季線下。走勢看上面的圖。</p><p class="cap">出現後 60 個交易日內跌過一成的機會，2018 年以後：反彈無力 70%、背離 36%、都沒有 9%；2017 年以前：17%、15%、8%。反彈無力 2008 年以來只有 13 次，次數很少。</p>'}
/* ---- 長黑收復（逮底部的觀察項目）。r＝[長黑日, 長紅日, 防守點, 年線往上=1, 跌破日, 第幾天跌破, 60 日內最高漲%, 已過幾天, 又破底=1]；RC(i)＝到第 i 天為止最近一次，只用當天以前的收盤 */
var RL=[],NW={};function RC(i){for(var z=RL.length-1;z>=0;z--){var r=RL[z],a=T.d.indexOf(r[1]);if(a<0||a>i)continue;var b=-1;if(r[2])for(var q=a+1;q<=i&&q<=a+60;q++)if(T.c[q]<r[2]){b=q;break}return{r:r,a:a,n:i-a,b:b}}return null}
function rec(){var B=$('rcv');if(!B||!RL.length)return;var i=T.d.indexOf(iso(dt.textContent)),o=RC(i),f=function(v){return Math.round(v).toLocaleString('en-US')},md=function(d){return fd(d).slice(5)},c=T.c[i],on=o&&o.b<0&&o.n<=60;
 var big=!o||o.n>60?'長黑收復：沒有訊號':on?'長黑收復：'+(o.n>6?'守住中':'觀察中'):'長黑收復：已失效',why=!o||o.n>60?'等下一次長黑很快被收復':on?md(o.r[1])+' 長紅，第 '+o.n+' 天':md(o.r[1])+' 長紅，'+md(T.d[o.b])+' 收盤跌破';
 var ro=function(a,b,k){return'<div class="r"><span>'+a+'</span><span class="'+(k||'')+'">'+b+'</span></div>'},live=o&&o.n<=60;
 var tr=function(r){var w=r[7]>=60;return'<tr><td>'+fd(r[1])+'<small>守 '+(r[2]?f(r[2]):'待補')+'</small></td><td'+(r[3]?'':' class="mu"')+'>'+(r[3]==null?'—':r[3]?'往上':'往下')+'</td><td'+(r[4]?' class="mu"':' class="wx"')+'>'+(r[4]?'第 '+r[5]+' 天跌破':w?'守住':'第 '+r[7]+' 天，守住中')+'</td><td>'+(r[4]?(r[8]?'又破底':'還沒破底'):'最高 +'+r[6].toFixed(0)+'%')+'</td></tr>'},R=RL.slice().reverse(),TH='<tr><th>長紅日</th><th>年線</th><th>防守點</th><th>60 日內</th></tr>',k=4;
 var S=function(u){var a=RL.filter(function(r){return r[3]===u&&(r[4]||r[7]>=60)});return[a.length,a.filter(function(r){return!r[4]}).length]},u=S(1),d=S(0),op=B.querySelector('details'),was=op&&op.open;
 B.innerHTML='<div class="sg vh"><b class="'+(on?'on':'')+'">'+big+'</b></div><p class="vp">'+why+'</p><div class="two rt"><div>'+ro('防守點（長紅那天最低）',live?(o.r[2]?'<b>'+f(o.r[2])+'</b>'+(on?'<i class="u">'+sg((o.r[2]/c-1)*100)+'%</i>':''):'待補'):'—')+ro('年線方向（長紅那天）',live?(o.r[3]?'往上'+(on?'，條件較好':''):'往下'+(on?'，成功很少':'')):'—',on&&o.r[3]?'ck':'')+'</div><div><p class="vp">收盤跌破防守點就失效，盤中跌破不算。前 6 個交易日最關鍵。</p></div></div><div class="tw"><table>'+TH+R.slice(0,k).map(tr).join('')+'</table></div><details'+(was?' open':'')+'><summary>更早的 '+(R.length-k)+' 次</summary><div class="tw"><table>'+TH+R.slice(k).map(tr).join('')+'</table></div></details><p class="cap">急跌的長黑很快被一根長紅收復，才列出來。2008 年以來，年線往上時 '+u[0]+' 次守住 '+u[1]+' 次，年線往下時 '+d[0]+' 次守住 '+d[1]+' 次。條件是看過這些資料後選的，次數也少，只當觀察。</p>'}
/* 走勢圖上的空心菱形：橘＝到圖的最後一天還守著，灰＝後來跌破 */
function rcm(s,e,x,y,b){return RL.map(function(r){var i=T.d.indexOf(r[1]);if(i<s||i>e)return'';var q=x(i),p=Math.min(b,y(i)+30);return'<path d="M'+q+' '+(p-7)+'l6 7l-6 7l-6-7z" stroke-width="2" style="fill:var(--pn);stroke:'+(r[4]?'var(--mu)':'#d98a00')+'"><title>'+fd(r[1])+' 長黑收復，'+(r[4]?'後來跌破':'守住')+'</title></path>'}).join('')}
/* ---- 按鈕上的數字，和最上面的總結 */
var SN={b:'倒下',c:'維持率',w:'跑不遠',h:'高／低',o:'櫃買'};
/* 手機版（700px 以下，py 12/29：圖例太長，兩張圖沒辦法比對）：按鈕縮成一排移到圖上面，兩張圖緊貼，各留一行短圖例 .m1，完整圖例收在下面的 #mlg。樣式在 top-signal.html 的 #mob-css，電腦版不變 */
(function(){var c=function(x,t){return'<span><i style="background:'+x+'"></i>'+t+'</span>'},CH=$('ch'),Z={b:c('var(--ac)','倒下比例（在高檔）')+c('var(--mu)','不在高檔'),c:c('var(--ac)','融資維持率')+'<span>177% 過熱，140% 低檔</span>',w:c('var(--up)','漲過又跌回')+c('var(--ac)','漲超過 10%')+c('#f59e0b','亮起'),h:c('var(--up)','一年高')+c('#f59e0b','一月高')+c('var(--dn)','一年低')+c('color-mix(in srgb,var(--dn) 30%,var(--pn))','低多過高')};
 var add=function(p,h,k){var d=document.createElement('div');d.className='m1';d.innerHTML=h;p.insertBefore(d,k)};
 add(CH,c('var(--ac)','加權')+c('var(--tx)','櫃買')+'<span><b class="u">▲</b><b class="d">▼</b>翻多空</span><span><b style="color:#d98a00">◆</b>V轉</span><span><b style="color:#d98a00">◇</b>長黑收復</span>',MA);
 for(var k in Z)if($('p'+k))add($('p'+k),Z[k],$('p'+k).firstChild);
 var D=document.createElement('details');D.id='mlg';D.innerHTML='<summary>圖例說明</summary><div></div>';var zb=document.querySelector('.zb');zb.parentNode.insertBefore(D,zb.nextSibling);
 var fill=function(){if(!D.open)return;var o=D.lastChild,b=IG.querySelector('[aria-pressed=true]'),q=b&&$('p'+b.dataset.p).querySelector('.cap');o.textContent='';[CH.querySelector(':scope>.cap'),q].forEach(function(x){if(x)o.appendChild(x.cloneNode(true))})};
 D.addEventListener('toggle',fill);IG.addEventListener('click',function(){setTimeout(fill,30)})})();
var LB={b:'熱門股倒下',c:'融資維持率',w:'波段跑不遠',h:'一年新高／新低',o:'櫃買背離'};
function rbs(){if(window.RBT)window.RBS=RBT(T.d.map(function(d){return X[d]?X[d].o:null}))}
function sum(){if(window.RBA!==rbs.a||!window.RBS){rbs();rbs.a=window.RBA}var i=T.d.indexOf(iso(dt.textContent));if(i<0)return;var lv=T.lv[i],near=lv>0,x=T.x[i],na=T.nar[i],u=i;while(u>i-3&&u>0&&T.mr&&T.mr[u]==null)u--;
 var mr=T.mr&&T.mr[u],wt=txt('ws1'),o=X[T.d[i]],V={
 b:[x==null?'—':x+'%',!near?'na':x>=30?'hi':x>=25?'am':''],c:[mr==null?'—':Math.round(mr)+'%',mr==null?'':T.dd[i]>=-3?(mr>=177?'hi':''):mr<140?'am':''],
 w:[wt==='波段跑不遠'?'亮起':wt==='波段沒有亮'?'沒有亮':wt||'—',wt==='波段跑不遠'?'am':wt==='不適用'?'na':''],h:[!o||o.v==null||o.l==null?'—':o.v.toFixed(0)+'／'+o.l.toFixed(0)+'%',''],o:[!o?'—':o.s==null?'不適用':NM[o.s],o&&o.s>=2?'am':o&&o.s==null?'na':'']};
 [].forEach.call(IG.children,function(b){var v=V[b.dataset.p];if(!v)return;var s='<span class="ln">'+LB[b.dataset.p]+'</span><span class="sn">'+SN[b.dataset.p]+'</span><b class="'+v[1]+'">'+v[0]+'</b>';if(b.innerHTML!==s)b.innerHTML=s});
 var a=window.RBA&&RBA[i],w=window.RBS&&RBS[i],at=w?RBN[w.s]:'',last=i===T.d.length-1,on=[];
 /* 五個燈：只在高檔算，同時亮幾個比單看哪一個準（回測見私人 SITE.md）；3 個以上變紅。新高占比連縮、融資殺到低檔沒算進燈數，放在提醒 */
 on=lights(i);
 /* 固定五行、每行保留固定高度（#sm-css 的 min-height），換日期時下面的圖才不會上下跳；要加內容就併進現有的行 */
 var f=function(v){return Math.round(v).toLocaleString('en-US')},L=[],c=T.c[i],pc=function(v){return sg((v/c-1)*100)+'%'},R=[],vv=window.RBV&&RBV[i],k=-1;
 L.push(['位置','離半年高點 '+(T.dd[i]===0?0:T.dd[i])+'%，'+(near?'在高檔':'不在高檔')]);
 L.push(['大盤',a&&a.m60?(w&&w.s===4?(a.b?'跌破季線第 '+a.b+' 天，櫃買也在季線下。':w.q?'破月線，櫃買破季線。':'還在月線下，櫃買剛站回季線。'):w&&w.s===3?(a.b?'跌破季線第 '+a.b+' 天。':'破月線，櫃買還在季線上。'):a.on&&(a.v!==2||a.b)?txt('rs')+'。':'站在月線、季線上。')+'季線 '+f(a.m60)+'（'+pc(a.m60)+'）'+(a.on&&a.low&&c<a.m60&&a.v!==2?'，前低 '+f(a.low)+'（'+pc(a.low)+'）':''):'缺資料']);
 L.push(['亮燈',!near?'不在高檔，不算':'<b class="'+(on.length>=3?'hi':on.length?'am':'')+'">'+on.length+'／5</b>'+(on.length?'　'+on.join('、'):'')]);
 for(var z=i;z>=Math.max(0,i-40);z--)if(T.lv[z]>3){k=z;break}
 if(k>=0)R.push('<b class="hi">'+(k===i?'這一天亮真警報':fd(T.d[k]).slice(5)+' 亮過真警報')+'</b>');
 if(V.c[1]==='am')R.push('<b class="am">融資殺到低檔</b>');if(last&&W&&W.k!=null&&W.k<=-2)R.push('<b class="am">新高占比連縮 '+(-W.k)+' 波</b>');
 if(T.bd[i]>=0)R.push('<b class="am">'+fd(T.d[T.bd[i]]).slice(5)+' 起連 3 天破月線'+'</b>');
 if(vv&&!vv.off&&vv.t>=0)R.push('<b class="am">'+fd(T.d[vv.t]).slice(5)+' 亮 V 轉試單</b>');
 var rc=RC(i);if(rc&&rc.b<0&&rc.n<=20)R.push('<b class="am">'+fd(rc.r[1]).slice(5)+' 長黑收復'+(rc.r[2]?'，守 '+f(rc.r[2]):'')+(rc.r[3]?'':'（年線往下）')+'</b>');else if(rc&&rc.b>=0&&i-rc.b<=5)R.push(fd(rc.r[1]).slice(5)+' 長黑收復已失效');
 L.push(['提醒',R.length?R.join('、'):'沒有']);
 /* 第五行：3、4 燈該注意什麼，文字在 rebound.js 的 ltm()，首頁和 close.html 共用 */
 var G=window.LTM&&LTM(function(q){return lights(q).length},i,w?w.s:-1,T.d,NW);L.push(['留意',G?'<b class="lt k'+G.k+(G.o?' old':'')+'">'+G.t+'</b>':'<span class="no">近 40 個交易日沒有亮過 3 燈</span>']);
 var S=$('sm'),h=L.map(function(q){return'<div><span>'+q[0]+'</span><p>'+q[1]+'</p></div>'}).join('');if(S&&S.innerHTML!==h)S.innerHTML=h;
 /* 不在高檔時，大字改寫大盤態度；class 不動，守夜鴞照原本的狀態睜眼 */
 var s=$('s'),t=lv===0&&at?'大盤'+at:null;if(t&&s.textContent!==t)s.textContent=t;s.dataset.v=t&&w?w.s:'';var y=fd(T.d[i])+(at&&lv!==0?'　大盤'+at:'');if($('why').textContent!==y)$('why').textContent=y}
var all=function(){sum();if(W){plot();otc();rec()}},ob=function(e){if(e)new MutationObserver(all).observe(e,{childList:true,characterData:true,subtree:true})};
ob(dt);ob(RG);ob($('ws1')&&$('sw'));ob($('rb'));addEventListener('resize',function(){setTimeout(all,170)});IG.addEventListener('click',function(){setTimeout(plot,0)});all();
if(location.hash==='#rb'){var rx=$('rx');if(rx){rx.open=true;setTimeout(function(){rx.scrollIntoView()},300)}}
Promise.all([js('data/top-div-hist.json'),js('data/top-div.json'),js('data/top-swing.json').catch(function(){return{d:[],lit:[]}})]).then(function(z){SL={};z[2].d.forEach(function(d,i){if(z[2].lit[i])SL[d]=1});put(z[0]);put(z[1]);rbs.a=null;W=z[1].w;PK=W.rows;LW=z[1].lw||[];RL=z[1].rc||[];(z[0].nw||[]).concat(z[1].nw||[]).forEach(function(x){NW[x[0]]=x});waves();ready();all()}).catch(function(){['h','o'].forEach(function(p){var b=IG.querySelector('[data-p='+p+']');b.hidden=true;if(window.TSP&&b.getAttribute('aria-pressed')==='true')TSP('b')})})})();
