/* 藏金閣：頭部警報頁的總結、指標按鈕上的數字，和觀察項目「新高新低」「櫃買背離」（py 2026-12-29）。
   資料：data/top-div-hist.json（到 base 為止，固定）＋ data/top-div.json（daily-trade.yml 每天更新）。計算程式在 GitHub Secrets 的 TOPDIV，規則不寫在公開檔案。
   只當觀察，不影響警報等級和守夜鴞。總結只把頁面上已算好的狀態寫成幾句，不另外判斷。 */
(function(){var $=function(i){return document.getElementById(i)},T=window.TS,IG=$('ig'),dt=$('dt'),MA=$('a'),RG=$('rgx');if(!T||!IG||!dt)return;
var X={},PK=[],W=null,HS=null,HC=null,CAP=30,iso=function(x){return x.trim().replace(/\//g,'-')},fd=function(d){return d.replace(/-/g,'/')},sg=function(v){return(v>0?'+':'')+v.toFixed(1)},p1=function(v){return v.toFixed(1)+'%'},NM=['同步','留意','背離','反彈無力'];
var js=function(u){return fetch(u).then(function(r){if(!r.ok)throw 0;return r.json()})},txt=function(i){var e=$(i);return e?e.textContent:''};
function put(J){J.d.forEach(function(d,i){X[d]={o:J.o[i],h:J.h[i],l:J.l[i],m:J.m[i],n:J.n[i],s:J.s[i],g:J.g[i],r:J.r[i],q:J.q[i]}})}
/* ---- 加權圖上的櫃買線、底部色條（top-signal.html 的 chart() 會來拿） */
function ready(){
 window.OTV=function(s,e){var b=s;while(b<e&&!X[T.d[b]])b++;var B=X[T.d[b]],o=[];for(var i=s;i<=e;i++){var r=X[T.d[i]];o.push(B&&r?r.o/B.o*T.c[b]:null)}return o};
 window.OTB=function(s,e,x,y){var h='';for(var i=s;i<=e;){var r=X[T.d[i]],g=r&&r.s;if(g>=2){var j=i;while(j<e&&X[T.d[j+1]]&&X[T.d[j+1]].s===g)j++;var a=x(i-.5);h+='<rect x="'+a.toFixed(1)+'" y="'+(y-9)+'" width="'+Math.max(2,x(j+.5)-a).toFixed(1)+'" height="9" style="fill:'+(g===3?'#8b5cf6':'#ea7a00')+'"/>';i=j+1}else i++}return h};
 [].forEach.call(document.querySelectorAll('.ox'),function(n){n.hidden=false});dispatchEvent(new Event('resize'))}
/* 頭部看一年新高＋一個月新低，底部看一個月新高＋一年新低：指數在高點時，個股要先跌很久才會創一年新低，太慢；底部同理。沒手動選就看當天離高點多遠 */
var MD=null,mode=function(i){return MD||(T.dd[i]>=-10?'t':'b')};
/* ---- 新高新低走勢圖（座標算法同 top-signal.html 的 chart()，要一起改） */
function plot(){var CH=$('ph');if(!W||!CH||CH.hidden)return;var g=RG.textContent.match(/\d{4}\/\d\d\/\d\d/g);if(!g||g.length<2)return;
 if(!HS){var sg0=document.createElement('div');sg0.className='seg';sg0.id='hm';sg0.innerHTML='<button type="button" data-m="t">看頭部</button><button type="button" data-m="b">看底部</button>';CH.appendChild(sg0);sg0.onclick=function(e){if(e.target.dataset.m){MD=e.target.dataset.m;all()}};HC=document.createElement('div');HC.className='cap';CH.appendChild(HC);HS=document.createElementNS('http://www.w3.org/2000/svg','svg');HS.id='hc';HS.setAttribute('role','img');HS.setAttribute('aria-label','創一年新高、新低的股票占比走勢');CH.appendChild(HS);
  ['onpointerdown','onpointermove','onpointerleave'].forEach(function(k){HS[k]=function(e){if(MA[k])MA[k](e)}})}
 var D=T.d,s=D.indexOf(iso(g[0])),e=D.indexOf(iso(g[1])),k=D.indexOf(iso(dt.textContent)),i;if(s<0||e<=s)return;var md=mode(k),HK=md==='t'?'h':'n',LK=md==='t'?'m':'l';[].forEach.call($('hm').children,function(b){b.setAttribute('aria-pressed',b.dataset.m===md)});
 var m=innerWidth<700,WD=m?380:940,H=m?202:242,L=m?42:56,P=WD-L-6,T0=34,G=H-T0-20,n=e-s,u=4,d=4,A=function(i,j){var r=X[D[i]];return r?r[j]:null};
 for(i=s;i<=e;i++){u=Math.max(u,A(i,HK)||0);d=Math.max(d,A(i,LK)||0)}var up=function(v){return Math.min(CAP,Math.ceil(v/5)*5)};u=up(u);d=up(d);
 var x=function(i){return L+(i-s)*P/n},y=function(v){return T0+(u-v)/(u+d)*G},h='',sp=Math.max(u,d)>10?10:5;
 for(var t=-Math.floor(d/sp)*sp;t<=u;t+=sp)h+='<line x1="'+L+'" x2="'+(WD-6)+'" y1="'+y(t)+'" y2="'+y(t)+'" style="stroke:'+(t?'var(--ln)':'var(--mu)')+'"/><text x="'+(L-6)+'" y="'+(y(t)+4)+'" text-anchor="end">'+Math.abs(t)+'%</text>';
 var st=Math.max(1,Math.floor(n/P)),z0=y(0).toFixed(1);
 [HK,LK].forEach(function(j){var on=false,q='',lx=0,c=j===LK?'dn':'up';for(var i=s;i<=e;i+=st){var v=null;for(var b=i;b<Math.min(i+st,e+1);b++){var a=A(b,j);if(a!=null)v=Math.max(v==null?0:v,a)}if(v==null)continue;v=Math.min(v,CAP)*(j===LK?-1:1);lx=x(i).toFixed(1);q+=on?'L'+lx+' '+y(v).toFixed(1):'M'+lx+' '+z0+'L'+lx+' '+y(v).toFixed(1);on=true}
  if(on)h+='<path d="'+q+'L'+lx+' '+z0+'z" stroke-width=".8" stroke-linejoin="round" style="fill:var(--'+c+');fill-opacity:.55;stroke:var(--'+c+')"/>'});
 var ed=[-99,-99];if(md==='t')PK.forEach(function(r){var i=D.indexOf(r[0]);if(i<s||i>e)return;var c=x(i),q=Math.max(L+14,Math.min(WD-20,c)),j=q-ed[0]>40?0:q-ed[1]>40?1:-1;h+='<line x1="'+c+'" x2="'+c+'" y1="'+T0+'" y2="'+(T0+G)+'" stroke-dasharray="3 3" style="stroke:var(--mu)"/>';
  if(j>=0){h+='<text class="wl" x="'+q+'" y="'+(j?28:13)+'" text-anchor="middle">'+p1(r[2])+'</text>';ed[j]=q}});
 for(i=0;i<5;i++){var f=Math.round(s+n*i/4);h+='<text x="'+x(f)+'" y="'+(H-4)+'" text-anchor="'+(i===0?'start':i===4?'end':'middle')+'">'+D[f].slice(2,7).replace('-','/')+'</text>'}
 if(k>=s&&k<=e)h+='<line x1="'+x(k)+'" x2="'+x(k)+'" y1="'+T0+'" y2="'+(T0+G)+'" style="stroke:var(--tx)"/>';
 HC.innerHTML='<span><i style="background:var(--up)"></i>創'+(md==='t'?'一年':'一個月')+'新高</span><span><i style="background:var(--dn)"></i>創'+(md==='t'?'一個月':'一年')+'新低</span>'+(md==='t'?'<span>虛線＝每波指數高點，上面是新高占比</span>':'')+(u>=CAP||d>=CAP?'<span>超過 30% 的部分截掉</span>':'');
 HS.setAttribute('viewBox','0 0 '+WD+' '+H);HS.innerHTML=h}
/* ---- 每波高點表 */
function waves(){var B=$('wv');if(!B||!W)return;var wd=function(k){return k===0?'重新起算':k>0?'擴大':k===-1?'縮小':'連縮 '+(-k)+' 波'},tw=function(a,b){return'<b>'+(a==null?'—':a+' 家')+'</b><small>'+(b==null?'':p1(b))+'</small>'};
 var tr=function(r){return'<tr><td>'+fd(r[0])+'<small>'+r[1].toLocaleString('en-US')+'</small></td><td>'+tw(r[5],r[2])+'</td><td>'+tw(r[6],r[7])+'</td><td'+(r[3]<=-2?' class="wx"':r[3]===0?' class="mu"':'')+'>'+wd(r[3])+'</td><td>'+(r[4]==null?'—':r[4].toFixed(0)+'%')+(r[8]?'<sup>*</sup>':'')+'</td></tr>'};
 var R=W.rows.slice().reverse(),TH='<tr><th>指數高點</th><th>一年新高</th><th>一個月新低</th><th>新高變化</th><th>後來最深</th></tr>',c=3;
 B.innerHTML='<div class="hd"><span class="big">'+W.big+'</span><span class="why">'+W.why+'</span></div><div class="tw"><table>'+TH+R.slice(0,c).map(tr).join('')+'</table></div><details><summary>更早的 '+(R.length-c)+' 波</summary><div class="tw"><table>'+TH+R.slice(c).map(tr).join('')+'</table></div></details><p class="cap">'+fd(W.day).slice(5)+'：一年新高 '+W.hn+' 家、新低 '+W.ln+' 家；一個月新高 '+W.hm+' 家、新低 '+W.lm+' 家。'+W.note+(R.some(function(r){return r[8]})?'* 還沒漲回高點，數字可能再變。':'')+'</p><p class="cap">2009 年以來連縮 2 波只有 3 次，後來都跌超過兩成；但 6 次跌超過兩成的高點，有 3 次事前沒有連縮。</p><p class="cap">看頭部：一個月新低在指數最高那天多半還很少，高點過後 5～10 個交易日才明顯變多。15 個頭部有 13 個出現，但一般拉回也常出現，只當提醒。</p><p class="cap">看底部：低點過後，創一個月新高的股票大量增加時，之後又破底的有 10 次中 4 次；平常是 19 次中 14 次。次數很少。</p>'}
function otc(){var e=$('xo'),R=X[iso(dt.textContent)];if(!e)return;e.innerHTML=(R&&R.g!=null?'<div class="r"><span>櫃買離半年高點</span><b>'+sg(R.g)+'%</b></div><div class="r"><span>近 60 日比加權多漲或少漲</span><b>'+sg(R.r)+' 個百分點</b></div><div class="r"><span>櫃買離季線</span><b>'+sg(R.q)+'%</b></div>':'<div class="r"><span>這一天沒有資料</span></div>')+'<p class="cap">背離：加權在高檔，櫃買沒跟上。反彈無力：加權彈回高點附近，櫃買還在季線下。走勢看上面的圖。</p><p class="cap">出現後 60 個交易日內跌過一成的機會，2018 年以後：反彈無力 70%、背離 36%、都沒有 9%；2017 年以前：17%、15%、8%。反彈無力 2008 年以來只有 13 次，次數很少。</p>'}
/* ---- 按鈕上的數字，和最上面的總結 */
var LB={b:'熱門股倒下',c:'融資維持率',w:'波段跑不遠',h:'新高／新低',o:'櫃買背離'};
function sum(){var i=T.d.indexOf(iso(dt.textContent));if(i<0)return;var lv=T.lv[i],near=lv>0,x=T.x[i],na=T.nar[i],u=i;while(u>i-3&&u>0&&T.mr&&T.mr[u]==null)u--;
 var mr=T.mr&&T.mr[u],wt=txt('ws1'),o=X[T.d[i]],V={
 b:[x==null?'—':x+'%',!near?'na':x>=30?'hi':x>=25?'am':''],c:[mr==null?'—':Math.round(mr)+'%',mr==null?'':T.dd[i]>=-3?(mr>=177?'hi':''):mr<140?'am':''],
 w:[wt==='波段跑不遠'?'亮起':wt==='波段沒有亮'?'沒有亮':wt||'—',wt==='波段跑不遠'?'am':wt==='不適用'?'na':''],h:[!o?'—':mode(i)==='t'?(o.h==null||o.m==null?'—':o.h.toFixed(1)+'／'+o.m.toFixed(0)+'%'):(o.n==null||o.l==null?'—':o.n.toFixed(0)+'／'+o.l.toFixed(1)+'%'),''],o:[!o?'—':o.s==null?'不適用':NM[o.s],o&&o.s>=2?'am':o&&o.s==null?'na':'']};
 [].forEach.call(IG.children,function(b){var v=V[b.dataset.p];if(!v)return;var s='<span>'+LB[b.dataset.p]+'</span><b class="'+v[1]+'">'+v[0]+'</b>';if(b.innerHTML!==s)b.innerHTML=s});
 var a=window.RBA&&RBA[i],at=a&&a.v!=null?['偏空','中性','翻多'][a.v]:'',last=i===T.d.length-1,on=[];
 if(V.b[1]==='hi'||V.b[1]==='am')on.push('熱門股倒下 '+x+'%');if(near&&na>=2)on.push('資金變窄');if(V.c[1]==='hi')on.push('融資過熱');if(V.c[1]==='am')on.push('融資殺到低檔');if(V.w[1]==='am')on.push('波段跑不遠');if(o&&o.s>=2)on.push('櫃買'+NM[o.s]);if(last&&W&&W.k!=null&&W.k<=-2)on.push('新高占比連縮 '+(-W.k)+' 波');
 var f=function(v){return Math.round(v).toLocaleString('en-US')},L=[],c=T.c[i],pc=function(v){return sg((v/c-1)*100)+'%'};
 L.push(['位置','離半年高點 '+(T.dd[i]===0?0:T.dd[i])+'%'+(near?'，在高檔，要看頭部訊號':'，離高點遠，先不看頭部訊號')]);
 if(a&&a.m60)L.push(['大盤',(a.on&&a.v!==2||a.on&&a.b?txt('rs')+'。':'')+(c<a.m60?'季線 '+f(a.m60)+'（'+pc(a.m60)+'）':'站在季線上，季線 '+f(a.m60)+'（'+pc(a.m60)+'）')+(a.on&&a.low&&c<a.m60?'，前低 '+f(a.low)+'（'+pc(a.low)+'）':'')]);
 L.push(['亮燈',on.length?'<b class="am">'+on.join('、')+'</b>':'沒有指標亮燈']);
 if(T.bd[i]>=0)L.push(['確認','<b class="am">'+txt('mb')+'</b>']);var m=$('m4');if(m&&/\brd\b/.test(m.className))L.push(['警報','<b class="hi">'+m.textContent+'</b>']);
 var vv=window.RBV&&RBV[i];if(vv&&!vv.off&&vv.t>=0)L.push(['試單','<b class="am">'+txt('vs')+'</b>']);
 var S=$('sm'),h=L.map(function(q){return'<div><span>'+q[0]+'</span><p>'+q[1]+'</p></div>'}).join('');if(S&&S.innerHTML!==h)S.innerHTML=h;
 /* 不在高檔時，大字改寫大盤態度；class 不動，守夜鴞照原本的狀態睜眼 */
 var s=$('s'),t=lv===0&&at?'大盤'+at:null;if(t&&s.textContent!==t)s.textContent=t;s.dataset.v=t?a.v:'';var y=fd(T.d[i])+(at&&lv!==0?'　大盤'+at:'');if($('why').textContent!==y)$('why').textContent=y}
var all=function(){sum();if(W){plot();otc()}},ob=function(e){if(e)new MutationObserver(all).observe(e,{childList:true,characterData:true,subtree:true})};
ob(dt);ob(RG);ob($('ws1')&&$('sw'));ob($('rb'));addEventListener('resize',function(){setTimeout(all,170)});IG.addEventListener('click',function(){setTimeout(plot,0)});all();
if(location.hash==='#rb'){var rx=$('rx');if(rx){rx.open=true;setTimeout(function(){rx.scrollIntoView()},300)}}
Promise.all([js('data/top-div-hist.json'),js('data/top-div.json')]).then(function(z){put(z[0]);put(z[1]);W=z[1].w;PK=W.rows;waves();ready();all()}).catch(function(){['h','o'].forEach(function(p){var b=IG.querySelector('[data-p='+p+']');b.hidden=true;if(window.TSP&&b.getAttribute('aria-pressed')==='true')TSP('b')})})})();
