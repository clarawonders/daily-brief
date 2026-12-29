/* 藏金閣：頭部警報頁的總結、指標按鈕上的數字，和觀察項目「新高新低」「櫃買背離」（py 2026-12-29）。
   資料：data/top-div-hist.json（到 base 為止，固定）＋ data/top-div.json（daily-trade.yml 每天更新）。計算程式在 GitHub Secrets 的 TOPDIV，規則不寫在公開檔案。
   只當觀察，不影響警報等級和守夜鴞。總結只把頁面上已算好的狀態寫成幾句，不另外判斷。 */
(function(){var $=function(i){return document.getElementById(i)},T=window.TS,IG=$('ig'),dt=$('dt'),MA=$('a'),RG=$('rgx');if(!T||!IG||!dt)return;
var X={},PK=[],LW=[],W=null,HS=null,HC=null,CAP=100,iso=function(x){return x.trim().replace(/\//g,'-')},fd=function(d){return d.replace(/-/g,'/')},sg=function(v){return(v>0?'+':'')+v.toFixed(1)},p1=function(v){return v.toFixed(1)+'%'},NM=['同步','留意','背離','反彈無力'];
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
 window.OTE=function(s,e,x,y,l,r){var h='',R=[[],[]];EV.map(function(v){return{i:T.d.indexOf(v[0]),v:v}}).filter(function(q){return q.i>=s&&q.i<=e}).sort(function(a,b){return b.v[3]-a.v[3]||b.i-a.i}).forEach(function(q){var c=x(q.i),w=q.v[1].replace(/[ -~]/g,'').length*12+q.v[1].replace(/[^ -~]/g,'').length*7+8,a=Math.max(l,Math.min(r-w,c-w/2)),k=[1,0].filter(function(n){return R[n].every(function(z){return a>z[1]+3||a+w<z[0]-3})})[0],Y=y(q.i)-3;
  if(k==null){h='<line x1="'+c+'" x2="'+c+'" y1="40" y2="'+Y+'" style="stroke:var(--mu);opacity:.55" stroke-dasharray="2 3"/>'+h;return}R[k].push([a,a+w]);var t=2+k*20;
  h='<line x1="'+c+'" x2="'+c+'" y1="'+(t+17)+'" y2="'+Y+'" style="stroke:var(--mu);opacity:.55" stroke-dasharray="2 3"/>'+h+'<g data-ev="'+q.i+'" style="cursor:pointer"><title>'+q.v[0].replace(/-/g,'/')+' '+q.v[2]+'</title><rect x="'+a.toFixed(1)+'" y="'+t+'" width="'+w+'" height="17" rx="4" style="fill:var(--pn);stroke:var(--mu)"/><text x="'+(a+w/2).toFixed(1)+'" y="'+(t+12.8)+'" text-anchor="middle" style="font-size:12px;font-weight:600;fill:var(--tx)">'+q.v[1]+'</text></g>'});return h};
 window.OTB=function(s,e,x,y){var h='<rect x="'+x(s)+'" y="'+(y-29)+'" width="'+(x(e)-x(s))+'" height="29" style="fill:var(--pn)"/>';for(var i=s;i<=e;){var r=X[T.d[i]],g=r&&r.s;if(g>=2){var j=i;while(j<e&&X[T.d[j+1]]&&X[T.d[j+1]].s===g)j++;var a=x(i-.5);h+='<rect x="'+a.toFixed(1)+'" y="'+(y-27)+'" width="'+Math.max(2,x(j+.5)-a).toFixed(1)+'" height="9" style="fill:'+(g===3?'#8b5cf6':'#ea7a00')+'"/>';i=j+1}else i++}
  /* 下排：3 燈以上的日子相隔 20 個交易日內（或畫面上會疊到）併成一個標籤，寫那一段最多亮幾燈 */
  var R=[],Z=16;for(i=s;i<=e;i++){var n=lights(i).length;if(n<3)continue;var q=R[R.length-1];if(q&&(i-q.b<=20||x(i)-x(q.b)<2||x(i)-Math.max(x(q.b),x(q.a)+Z)<2)){q.b=i;q.n=Math.max(q.n,n)}else R.push({a:i,b:i,n:n})}
  R.forEach(function(q){var w=Math.max(Z,x(q.b)-x(q.a)),l=Math.max(x(s),Math.min(x(e)-w,(x(q.a)+x(q.b)-w)/2)),k=q.n>3?4:3;h+='<rect x="'+l.toFixed(1)+'" y="'+(y-16)+'" width="'+w.toFixed(1)+'" height="16" rx="4" style="fill:var(--l'+k+')"/><text x="'+(l+w/2).toFixed(1)+'" y="'+(y-3.8)+'" text-anchor="middle" style="font-size:12px;font-weight:800;fill:var(--t'+k+')">'+q.n+'</text>'});return h};
 [].forEach.call(document.querySelectorAll('.ox'),function(n){n.hidden=false});dispatchEvent(new Event('resize'))}
/* 看頭部：v＝近 20 個交易日內至少創過一次一年新高的股票占比（單日尖刺太多）。頭部不放新低（12/29 試過單日、累積都不可靠）。
   看底部：l＝當天創一年新低的占比（累積會撐成箱子，看不出賣壓退了沒），n＝一個月新高占比 3 日平均；虛線標每波低點，比這次和前一個低點的新低。
   模式照最新一天決定一次，點別天不換（換了圖會跳） */
var MD=null,mode=function(){return MD||(T.dd[T.dd.length-1]>=-10?'t':'b')};
/* ---- 新高新低走勢圖（座標算法同 top-signal.html 的 chart()，要一起改） */
function plot(){var CH=$('ph');if(!W||!CH||CH.hidden)return;var g=RG.textContent.match(/\d{4}\/\d\d\/\d\d/g);if(!g||g.length<2)return;
 if(!HS){var sg0=document.createElement('div');sg0.className='seg';sg0.id='hm';sg0.innerHTML='<button type="button" data-m="t">看頭部</button><button type="button" data-m="b">看底部</button>';CH.appendChild(sg0);sg0.onclick=function(e){if(e.target.dataset.m){MD=e.target.dataset.m;waves();all()}};HC=document.createElement('div');HC.className='cap';CH.appendChild(HC);HS=document.createElementNS('http://www.w3.org/2000/svg','svg');HS.id='hc';HS.setAttribute('role','img');HS.setAttribute('aria-label','創一年新高、新低的股票占比走勢');CH.appendChild(HS);
  ['onpointerdown','onpointermove','onpointerleave'].forEach(function(k){HS[k]=function(e){if(MA[k])MA[k](e)}})}
 var D=T.d,s=D.indexOf(iso(g[0])),e=D.indexOf(iso(g[1])),k=D.indexOf(iso(dt.textContent)),i;if(s<0||e<=s)return;var md=mode(k),HK=md==='t'?'v':'n',LK=md==='t'?null:'l',LN=[[LK,'dn'],[HK,'up']].filter(function(j){return j[0]});[].forEach.call($('hm').children,function(b){b.setAttribute('aria-pressed',b.dataset.m===md)});
 var m=innerWidth<700,WD=m?380:940,H=m?202:242,L=m?42:56,P=WD-L-6,T0=34,G=H-T0-20,n=e-s,u=8,A=function(i,j){var r=X[D[i]];return r?r[j]:null};
 for(i=s;i<=e;i++)u=Math.max(u,A(i,HK)||0,LK?A(i,LK)||0:0);var sp=u>50?20:u>20?10:5;u=Math.min(CAP,Math.ceil(u/sp)*sp);
 var x=function(i){return L+(i-s)*P/n},y=function(v){return T0+(u-Math.min(v,CAP))/u*G},h='';
 for(var t=0;t<=u;t+=sp)h+='<line x1="'+L+'" x2="'+(WD-6)+'" y1="'+y(t)+'" y2="'+y(t)+'" style="stroke:'+(t?'var(--ln)':'var(--mu)')+'"/><text x="'+(L-6)+'" y="'+(y(t)+4)+'" text-anchor="end">'+t+'%</text>';
 LN.forEach(function(j){var p='',on=0;for(var i=s;i<=e;i++){var v=A(i,j[0]);if(v==null){on=0;continue}p+=(on?'L':'M')+x(i).toFixed(1)+' '+y(v).toFixed(1);on=1}h+='<path d="'+p+'" fill="none" stroke-width="2" stroke-linejoin="round" style="stroke:var(--'+j[1]+')"/>'});
 var ed=[[],[]],gap=function(j,q){return ed[j].every(function(p){return Math.abs(p-q)>42})};(md==='t'?PK:LW).slice().reverse().forEach(function(r){var i=D.indexOf(r[0]);if(i<s||i>e)return;var c=x(i),q=Math.max(L+14,Math.min(WD-20,c)),j=gap(0,q)?0:gap(1,q)?1:-1;h+='<line x1="'+c+'" x2="'+c+'" y1="'+T0+'" y2="'+(T0+G)+'" stroke-dasharray="3 3" style="stroke:var(--mu)"/>';
  if(j>=0){h+='<text class="wl" x="'+q+'" y="'+(j?28:13)+'" text-anchor="middle">'+(md==='t'?r[0].slice(5).replace('-','/'):p1(r[2]))+'</text>';ed[j].push(q)}});
 for(i=0;i<5;i++){var f=Math.round(s+n*i/4);h+='<text x="'+x(f)+'" y="'+(H-4)+'" text-anchor="'+(i===0?'start':i===4?'end':'middle')+'">'+D[f].slice(2,7).replace('-','/')+'</text>'}
 if(k>=s&&k<=e)h+='<line x1="'+x(k)+'" x2="'+x(k)+'" y1="'+T0+'" y2="'+(T0+G)+'" style="stroke:var(--tx)"/>';
 if(k>=s&&k<=e)LN.forEach(function(j){var v=A(k,j[0]);if(v!=null)h+='<circle cx="'+x(k)+'" cy="'+y(v)+'" r="4.5" stroke-width="2" style="fill:var(--'+j[1]+');stroke:var(--pn)"/>'});
 HC.innerHTML=md==='t'?'<span><i style="background:var(--up)"></i>近 20 個交易日內，創過一年新高的股票占比</span><span>虛線＝每波指數高點</span>':'<span><i style="background:var(--dn)"></i>當天創一年新低</span><span><i style="background:var(--up)"></i>創一個月新高（3 日平均）</span><span>虛線＝每波低點，上面是新低占比</span>';
 HS.setAttribute('viewBox','0 0 '+WD+' '+H);HS.innerHTML=h}
/* ---- 每波高點表 */
function waves(){var B=$('wv');if(!B||!W)return;if(mode()==='b'&&LW.length)return lows(B);var wd=function(k){return k===0?'重新起算':k>0?'擴大':k===-1?'縮小':'連縮 '+(-k)+' 波'},tw=function(a,b){return'<b>'+(a==null?'—':a+' 家')+'</b><small>'+(b==null?'':p1(b))+'</small>'};
 var tr=function(r){return'<tr><td>'+fd(r[0])+'<small>'+r[1].toLocaleString('en-US')+'</small></td><td>'+tw(r[5],r[2])+'</td><td'+(r[3]<=-2?' class="wx"':r[3]===0?' class="mu"':'')+'>'+wd(r[3])+'</td><td>'+(r[4]==null?'—':r[4].toFixed(0)+'%')+(r[8]?'<sup>*</sup>':'')+'</td></tr>'};
 var R=W.rows.slice().reverse(),TH='<tr><th>指數高點</th><th>一年新高</th><th>新高變化</th><th>後來最深</th></tr>',c=3;
 B.innerHTML='<div class="hd"><span class="big">'+W.big+'</span><span class="why">'+W.why+'</span></div><div class="tw"><table>'+TH+R.slice(0,c).map(tr).join('')+'</table></div><details><summary>更早的 '+(R.length-c)+' 波</summary><div class="tw"><table>'+TH+R.slice(c).map(tr).join('')+'</table></div></details><p class="cap">'+fd(W.day).slice(5)+'：一年新高 '+W.hn+' 家。'+W.note+(R.some(function(r){return r[8]})?'* 還沒漲回高點，數字可能再變。':'')+'</p><p class="cap">2009 年以來連縮 2 波只有 3 次，後來都跌超過兩成；但 6 次跌超過兩成的高點，有 3 次事前沒有連縮。</p>'}
/* ---- 每波低點表（看底部）。r＝[日期, 加權, 新低%, 0 沒得比／-1 變少／1 變多, 反彈成立後 60 日內比低點再跌多少%, 已過幾天] */
function lows(B){var R=LW.slice().reverse(),c=4,ok=function(r){return r[5]>=60||r[4]<0},S=function(k){var a=LW.filter(function(r){return r[3]===k&&ok(r)});return[a.length,a.filter(function(r){return r[4]<0}).length]},a=S(-1),b=S(1),f=R[0];
 var tr=function(r){return'<tr><td>'+fd(r[0])+'<small>'+r[1].toLocaleString('en-US')+'</small></td><td><b>'+p1(r[2])+'</b></td><td'+(r[3]<0?' class="wx"':r[3]?'':' class="mu"')+'>'+(r[3]<0?'變少':r[3]?'變多':'沒得比')+'</td><td>'+(r[4]<0?'破底 '+r[4].toFixed(0)+'%':r[5]<60?'<span class="mu">第 '+r[5]+' 天，沒破</span>':'沒破')+'</td></tr>'},TH='<tr><th>指數低點</th><th>一年新低</th><th>比前一低點</th><th>之後 60 日</th></tr>';
 B.innerHTML='<div class="hd"><span class="big">'+(f[3]<0?'新低變少':f[3]?'新低變多':'沒有前一低點可比')+'</span><span class="why">最近低點 '+fd(f[0]).slice(5)+'，創一年新低的股票 '+p1(f[2])+'</span></div><div class="tw"><table>'+TH+R.slice(0,c).map(tr).join('')+'</table></div><details><summary>更早的 '+(R.length-c)+' 個低點</summary><div class="tw"><table>'+TH+R.slice(c).map(tr).join('')+'</table></div></details><p class="cap">指數再探低點時，創新低的股票比前一個低點少，代表賣壓在退。2008 年以來變少的 '+a[0]+' 次，之後 60 個交易日又破底的有 '+a[1]+' 次；變多的 '+b[0]+' 次，又破底 '+b[1]+' 次。次數很少，只當觀察。低點要反彈一段才會列出來。</p>'}
function otc(){var e=$('xo'),R=X[iso(dt.textContent)];if(!e)return;e.innerHTML=(R&&R.g!=null?'<div class="r"><span>櫃買離半年高點</span><b>'+sg(R.g)+'%</b></div><div class="r"><span>近 60 日比加權多漲或少漲</span><b>'+sg(R.r)+' 個百分點</b></div><div class="r"><span>櫃買離季線</span><b>'+sg(R.q)+'%</b></div>':'<div class="r"><span>這一天沒有資料</span></div>')+'<p class="cap">背離：加權在高檔，櫃買沒跟上。反彈無力：加權彈回高點附近，櫃買還在季線下。走勢看上面的圖。</p><p class="cap">出現後 60 個交易日內跌過一成的機會，2018 年以後：反彈無力 70%、背離 36%、都沒有 9%；2017 年以前：17%、15%、8%。反彈無力 2008 年以來只有 13 次，次數很少。</p>'}
/* ---- 按鈕上的數字，和最上面的總結 */
var LB={b:'熱門股倒下',c:'融資維持率',w:'波段跑不遠',h:'新高／新低',o:'櫃買背離'};
function rbs(){if(window.RBT)window.RBS=RBT(T.d.map(function(d){return X[d]?X[d].o:null}))}
function sum(){if(window.RBA!==rbs.a||!window.RBS){rbs();rbs.a=window.RBA}var i=T.d.indexOf(iso(dt.textContent));if(i<0)return;var lv=T.lv[i],near=lv>0,x=T.x[i],na=T.nar[i],u=i;while(u>i-3&&u>0&&T.mr&&T.mr[u]==null)u--;
 var mr=T.mr&&T.mr[u],wt=txt('ws1'),o=X[T.d[i]],V={
 b:[x==null?'—':x+'%',!near?'na':x>=30?'hi':x>=25?'am':''],c:[mr==null?'—':Math.round(mr)+'%',mr==null?'':T.dd[i]>=-3?(mr>=177?'hi':''):mr<140?'am':''],
 w:[wt==='波段跑不遠'?'亮起':wt==='波段沒有亮'?'沒有亮':wt||'—',wt==='波段跑不遠'?'am':wt==='不適用'?'na':''],h:[mode()==='t'?(!o||o.v==null?'—':o.v.toFixed(0)+'%'):(!o||o.n==null||o.l==null?'—':o.n.toFixed(0)+'／'+o.l.toFixed(0)+'%'),''],o:[!o?'—':o.s==null?'不適用':NM[o.s],o&&o.s>=2?'am':o&&o.s==null?'na':'']};
 [].forEach.call(IG.children,function(b){var v=V[b.dataset.p];if(!v)return;var s='<span>'+(b.dataset.p==='h'&&mode()==='t'?'創一年新高':LB[b.dataset.p])+'</span><b class="'+v[1]+'">'+v[0]+'</b>';if(b.innerHTML!==s)b.innerHTML=s});
 var a=window.RBA&&RBA[i],w=window.RBS&&RBS[i],at=w?RBN[w.s]:'',last=i===T.d.length-1,on=[];
 /* 五個燈：只在高檔算，同時亮幾個比單看哪一個準（回測見私人 SITE.md）；3 個以上變紅。新高占比連縮、融資殺到低檔沒算進燈數，放在提醒 */
 on=lights(i);
 /* 固定四行、每行保留固定高度（#sm-css 的 min-height），換日期時下面的圖才不會上下跳；要加內容就併進現有的行 */
 var f=function(v){return Math.round(v).toLocaleString('en-US')},L=[],c=T.c[i],pc=function(v){return sg((v/c-1)*100)+'%'},R=[],vv=window.RBV&&RBV[i],k=-1;
 L.push(['位置','離半年高點 '+(T.dd[i]===0?0:T.dd[i])+'%，'+(near?'在高檔':'不在高檔')]);
 L.push(['大盤',a&&a.m60?(w&&w.s===4?(a.b?'跌破季線第 '+a.b+' 天，櫃買也在季線下。':w.q?'破月線，櫃買破季線。':'還在月線下，櫃買剛站回季線。'):w&&w.s===3?(a.b?'跌破季線第 '+a.b+' 天。':'破月線，櫃買還在季線上。'):a.on&&(a.v!==2||a.b)?txt('rs')+'。':'站在月線、季線上。')+'季線 '+f(a.m60)+'（'+pc(a.m60)+'）'+(a.on&&a.low&&c<a.m60&&a.v!==2?'，前低 '+f(a.low)+'（'+pc(a.low)+'）':''):'缺資料']);
 L.push(['亮燈',!near?'不在高檔，不算':'<b class="'+(on.length>=3?'hi':on.length?'am':'')+'">'+on.length+'／5</b>'+(on.length?'　'+on.join('、'):'')]);
 for(var z=i;z>=Math.max(0,i-40);z--)if(T.lv[z]>3){k=z;break}
 if(k>=0)R.push('<b class="hi">'+(k===i?'這一天亮真警報':fd(T.d[k]).slice(5)+' 亮過真警報')+'</b>');
 if(V.c[1]==='am')R.push('<b class="am">融資殺到低檔</b>');if(last&&W&&W.k!=null&&W.k<=-2)R.push('<b class="am">新高占比連縮 '+(-W.k)+' 波</b>');
 if(T.bd[i]>=0)R.push('<b class="am">'+fd(T.d[T.bd[i]]).slice(5)+' 起連 3 天破月線'+'</b>');
 if(vv&&!vv.off&&vv.t>=0)R.push('<b class="am">'+fd(T.d[vv.t]).slice(5)+' 亮 V 轉試單</b>');
 L.push(['提醒',R.length?R.join('、'):'沒有']);
 var S=$('sm'),h=L.map(function(q){return'<div><span>'+q[0]+'</span><p>'+q[1]+'</p></div>'}).join('');if(S&&S.innerHTML!==h)S.innerHTML=h;
 /* 不在高檔時，大字改寫大盤態度；class 不動，守夜鴞照原本的狀態睜眼 */
 var s=$('s'),t=lv===0&&at?'大盤'+at:null;if(t&&s.textContent!==t)s.textContent=t;s.dataset.v=t&&w?w.s:'';var y=fd(T.d[i])+(at&&lv!==0?'　大盤'+at:'');if($('why').textContent!==y)$('why').textContent=y}
var all=function(){sum();if(W){plot();otc()}},ob=function(e){if(e)new MutationObserver(all).observe(e,{childList:true,characterData:true,subtree:true})};
ob(dt);ob(RG);ob($('ws1')&&$('sw'));ob($('rb'));addEventListener('resize',function(){setTimeout(all,170)});IG.addEventListener('click',function(){setTimeout(plot,0)});all();
if(location.hash==='#rb'){var rx=$('rx');if(rx){rx.open=true;setTimeout(function(){rx.scrollIntoView()},300)}}
Promise.all([js('data/top-div-hist.json'),js('data/top-div.json'),js('data/top-swing.json').catch(function(){return{d:[],lit:[]}})]).then(function(z){SL={};z[2].d.forEach(function(d,i){if(z[2].lit[i])SL[d]=1});put(z[0]);put(z[1]);rbs.a=null;W=z[1].w;PK=W.rows;LW=z[1].lw||[];waves();ready();all()}).catch(function(){['h','o'].forEach(function(p){var b=IG.querySelector('[data-p='+p+']');b.hidden=true;if(window.TSP&&b.getAttribute('aria-pressed')==='true')TSP('b')})})})();
