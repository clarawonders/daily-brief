/* 動能溫度計：對照以前的事件（py 2027-01-01）。打字或貼一則新聞標題，列出以前因為類似的事成為當月主流的族群，和後來 1、3 個月的漲跌。
   只用 heat.html 已經有的 data/movers*.json（MV），另外加人工整理的「沒漲成的事件」data/movers-miss.json（格式和收錄標準在 scripts/miss_build.py）。「後來」是 g[7]，由 scripts/theme_high.py 的 after() 算。
   TY＝按鈕的事件類型；AL＝族群的別名（讓「銅」找得到電線電纜）；NO＝字面像、其實無關的詞。找不到該找到的，先改這三個。 */
(()=>{
const box=document.getElementById('fx');if(!box)return;
const TY={'關稅':/關稅/,'漲價缺貨':/漲價|缺貨|吃緊|供不應求|調漲|缺口|延長交期|銅價|合約價|減產|搶貨|價格走高|現貨價/,'戰爭軍工':/軍演|國防|無人機|戰後|停火|俄羅斯|軍工/,'政策預算':/政府|台電|國防部|央行|法規|貸款|打房|禁止|核准|資安即國安|反內卷|預算/,'大廠帶動':/輝達|台積電|特斯拉|馬斯克|SpaceX|OpenAI|黃仁勳|亞馬遜|Google|蘋果|博通/,'資金避險':/避險|避風頭|抗跌|抗通膨|沒漲的/};
/* 貼標題時，這些說法也算那一類 */
const SAY={'關稅':/關稅|加徵|課徵|232/,'漲價缺貨':/漲價|缺貨|吃緊|供不應求|調漲|短缺|缺口|報價.{0,3}漲|價.{0,4}(大漲|飆|創.{0,2}高)/,'戰爭軍工':/戰爭|開戰|開火|空襲|飛彈|軍演|國防|無人機|軍工|停火|重建/,'政策預算':/預算|補助|補貼|政策|法案|打房/,'資金避險':/避險|避風頭/};
const AL={'電線電纜':'第一銅 銅 銅線 銅價 精煉銅 線纜 電纜 電線','鋼鐵':'鋼 鋼鋁 鋼材 鋁','鋼鐵工業':'鋼 鋼鋁 鋼材 鋼鐵','貨櫃航運':'貨櫃 航運 海運 運價 SCFI 紅海 塞港 搶運 關稅休兵','散裝航運':'散裝 航運 運價 BDI 鐵礦石','航運業':'航運 運價 貨櫃','重電／電力設備':'重電 缺電 電網 電力 變壓器 核電 電價','軍工／無人機／航太':'軍工 國防 無人機 航太 戰爭','記憶體 IC／製造':'記憶體 DRAM NAND DDR4 DDR5 HBM','記憶體模組／控制':'記憶體 DRAM NAND DDR4 DDR5 HBM','光收發／光被動':'CPO 矽光子 光通訊 光模組','化合物半導體／磊晶':'磷化銦 砷化鎵 三五族 CPO 矽光子 雷射','資安軟體／服務（含 PQC）':'資安 駭客 個資 PQC 量子','CCL 銅箔基板':'CCL 銅箔基板 銅箔','玻纖布／電子材料':'玻纖布 玻纖','先進封裝設備':'CoWoS 先進封裝 封裝','機器人／自動化':'機器人 人形機器人 自動化','低軌衛星／太空':'衛星 太空 SpaceX 星鏈','太陽能':'太陽能 綠能 光電','塑化':'塑化 塑膠 石化 油價 原油','塑膠工業':'塑化 塑膠 石化 油價 原油','航空':'航空 油價 機票','生技醫療業':'生技 疫情 疫苗 防疫','新藥生技':'生技 新藥 疫苗 防疫','營建':'營建 房市 打房 房貸','建材營造':'營建 房市 打房 房貸','AI 伺服器代工':'伺服器 AI伺服器','散熱':'散熱 水冷 液冷','金控':'金融 金控 升息 降息','金融保險業':'金融 金控 升息 降息','被動元件':'被動元件 MLCC','面板':'面板','矽晶圓':'矽晶圓','PCB 硬板':'PCB','食品工業':'食品 黃豆 小麥','工具機':'工具機','網通設備':'網通','晶圓代工':'晶圓代工 半導體','封測':'封測'};
const NO={'關稅':/關稅(股災|休兵|暫緩)/g,'銅':/銅箔基板|銅箔|銅鑼/g,'鋼':/鋼鐵人/g,'鋁':/電解鋁電容/g},WK=new Set(['川普','政府','台電','輝達','台積電','中國','美國','AI']);
const st=document.createElement('style');st.textContent='.fx{background:var(--pn);border:1px solid var(--ln);border-radius:16px;box-shadow:var(--sh);padding:10px 12px;margin:0 0 12px}.fx form{display:flex;gap:8px;margin:0}.fx input{flex:1;min-width:0;min-height:44px;font-size:16px}.fx form button,.fx .ty button,.fx .mr2{min-height:44px;border:1px solid var(--ln);background:var(--pn);color:var(--tx);border-radius:11px;padding:0 13px;font:inherit;font-size:15px;cursor:pointer;white-space:nowrap}.fx .ty{display:flex;flex-wrap:wrap;gap:7px;margin:9px 0 0}.fx .ty button{min-height:40px;font-size:14.5px;padding:0 12px}.fx .ty [aria-pressed=true]{background:var(--ac);border-color:var(--ac);color:#fff;font-weight:700}:root[data-t=dark] .fx .ty [aria-pressed=true]{color:#0b1020}'
+'.fx .sm{margin:12px 2px 4px;font-size:15.5px;line-height:1.65}.fx .it{padding:11px 2px;border-top:1px solid var(--ln)}.fx .it p{margin:3px 0 0;font-size:15px;line-height:1.6}.fx .it p.mu{font-size:14px}.fx .hd{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap}.fx .hd b{font-size:16.5px}.fx .hd span{color:var(--mu);font-size:14px}.fx .hd button{all:unset;cursor:pointer;margin-left:auto;color:var(--ac);font-size:14px;font-weight:700;padding:8px 0 8px 10px}.fx .hd button:focus-visible{outline:2px solid var(--ac);border-radius:6px}.fx .hd em{font-style:normal;font-size:13px;line-height:22px;padding:0 8px;border-radius:6px;background:var(--alt);color:var(--mu);border:1px solid var(--ln)}.fx mark{background:var(--amb);color:inherit;border-radius:4px;padding:0 2px}.fx .it a{color:var(--ac);font-size:13.5px;white-space:nowrap}'
+'.fx .af{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:7px 0 0}.fx .af div{background:var(--alt);border-radius:10px;padding:6px 11px;font-size:13.5px;color:var(--mu)}.fx .af b{font-size:16px;margin:0 4px}.fx .af i{font-style:normal;white-space:nowrap}.fx .ft{margin:8px 2px 2px;color:var(--mu);font-size:13.5px}.fx .mr2{width:100%;color:var(--ac);font-weight:700;margin-top:4px}.fx .ol .hd b{font-size:15px}';document.head.append(st);
box.className='fx';box.innerHTML='<form role="search"><input id="fq" type="search" enterkeyhint="search" autocomplete="off" aria-label="用現在的事件找以前的例子" placeholder="找以前的例子：銅 關稅"><button type="submit">找</button></form><div class="ty" hidden role="group" aria-label="事件類型">'+Object.keys(TY).map(k=>'<button type="button" data-t="'+k+'" aria-pressed="false">'+k+'</button>').join('')+'</div><div id="fr" aria-live="polite"></div>';
const inp=box.querySelector('#fq'),ty=box.querySelector('.ty'),out=box.querySelector('#fr');
const cln=(t,w)=>NO[w]?t.replace(NO[w],m=>'　'.repeat(m.length)):t,has=(t,w)=>cln(t,w).toUpperCase().includes(w.toUpperCase());
let MS=null,VO=null,MORE=0,CUR='';
/* 可以從一句話裡認出來的詞：族群名、別名、領漲股 */
function voc(){if(VO&&VO.n==MV.m.length+(MS?'m':''))return VO.w;const w=new Set(WK);for(const k in AL)AL[k].split(' ').forEach(x=>w.add(x));MV.m.forEach(m=>m.g.forEach(g=>{g[0].split(/[／（）：、 ]+/).forEach(x=>{if(x.length>1&&!['製造','服務','控制','設備','含','IC','設計','介面'].includes(x))w.add(x)});g[4].forEach(z=>w.add(z[1].replace(/[-*].*$/,'')))}));(MS||[]).forEach(e=>e.r[4].forEach(z=>w.add(z[1].replace(/[-*].*$/,''))));VO={n:MV.m.length+(MS?'m':''),w:[...w].sort((a,b)=>b.length-a.length)};return VO.w}
/* 把輸入拆成［類型］和［詞］；長的詞先認，認過的字不重複用。認不出來的短詞直接拿去比對 */
function parse(q){const T=new Set(),W=new Set(),F=new Set();for(const k in SAY)if(SAY[k].test(q))T.add(k);if(TY[q])T.add(q);
 q.split(/[\s,，、。；;：:！!？?「」（）()／/]+/).filter(Boolean).forEach(p=>{let r=p,hit=0;if(TY[p])return;for(const w of voc()){const u=NO[w]?cln(r,w):r,i=u.toUpperCase().indexOf(w.toUpperCase());if(i>=0){W.add(w);r=r.slice(0,i)+' '+r.slice(i+w.length);hit=1}}
  if(!hit&&p.length<=8&&![...T].some(k=>SAY[k]&&SAY[k].test(p)))F.add(p)});return{T:[...T],W:[...W].concat([...F])}}
function search(q){const{T,W}=parse(q),R=[],O=[];
 const one=(m,i,g,e)=>{const why=g[5]||'',al=' '+(AL[g[0]]||'')+' ',hl=[];let s=0,gp=0,d=0;
  W.forEach(w=>{const k=WK.has(w)?.4:1,G=al.toUpperCase().includes(' '+w.toUpperCase()+' ')||(w.length>1&&has(g[0],w)),y=why&&has(why,w),z=g[4].some(c=>c[1].replace(/[-*].*$/,'')==w);if(G){s+=2*k;gp=1}if(y){s+=2*k;hl.push(w)}if(z){s+=1.5;gp=1}if((G||y||z)&&k==1)d=1});
  T.forEach(t=>{const x=cln(why,t).match(TY[t]);if(x||e&&e.t.includes(t)){if(t=='關稅')d=1;s+=t=='關稅'?3:2;if(x)hl.push(x[0])}});
  if(!s||s<1&&(W.length+T.length)>1)return;(why?R:gp?O:[]).push({i,m,g,s,hl,d,e})};
 MV.m.forEach((m,i)=>m.g.forEach(g=>one(m,i,g)));
 (MS||[]).forEach(e=>{const i=MV.m.findIndex(m=>m.m==e.d.slice(0,7));if(i>=0)one(MV.m[i],i,[e.g,e.r[2],0,0,e.r[4],e.w,e.s,e.r[5]],e)});
 /* 有說到是什麼東西（銅、記憶體…）或關稅時，只沾到「漲價」「政策」這種大類的就不列 */
 if(R.some(x=>x.d)||O.length)for(let k=R.length;k--;)if(!R[k].d)R.splice(k,1);
 const f=(a,b)=>b.s-a.s||b.i-a.i||(b.e&&a.e?b.e.d.localeCompare(a.e.d):0);return{R:R.sort(f),O:O.sort((a,b)=>b.i-a.i),n:T.length+W.length}}
const mark=(t,h)=>{let o=esc(t);[...new Set(h)].sort((a,b)=>b.length-a.length).forEach(w=>{o=o.replace(new RegExp(esc(w).replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'(?![^<]*<\\/mark>)','i'),x=>'<mark>'+x+'</mark>')});return o};
const af=(a,j,n)=>'<div>'+n+' 個月後'+(a&&a[j]!=null?'<b class="'+cl(Math.round(a[j]))+'">'+sm(Math.round(a[j]))+'</b><i>加權 '+sm(Math.round(a[j+1]))+'</i>':'<b class="mu">還沒到</b>')+'</div>';
const ym=m=>m.m.slice(0,4)+' 年 '+ +m.m.slice(5)+' 月';
const item=x=>'<div class="it'+(x.g[5]?'':' ol')+'"><div class="hd"><b>'+esc(x.g[0])+'</b><span>'+(x.e?x.e.d.replace(/-0?/g,'/'):ym(x.m))+'</span>'+(x.e?'<em>沒漲成</em>':'<b class="u">'+sm(Math.round(x.g[1]))+'</b>')+''+'<button type="button" data-m="'+x.m.m+'" aria-label="看 '+ym(x.m)+'">看那個月 ›</button></div>'+(x.g[5]?'<p>'+mark(x.g[5],x.hl)+(/^https:/.test(x.g[6]||'')?' <a href="'+esc(x.g[6])+'" target="_blank" rel="noopener noreferrer">來源</a>':'')+'</p>':'')+'<p class="mu">'+(x.e?'當天 '+sm(Math.round(x.e.r[0]))+'，整個月 '+sm(Math.round(x.g[1]))+'（加權 '+sm(Math.round(x.e.r[3]))+'）<br>當天最強：':x.g[5]?'':'沒寫原因｜')+x.g[4].map(z=>esc(z[1])+' '+sm(z[2])).join('、')+'</p><div class="af">'+af(x.g[7],0,1)+af(x.g[7],2,3)+'</div></div>';
function show(){const q=CUR;ty.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.t==q));if(!q){out.innerHTML='';return}
 const{R,O}=search(q),A=R.concat(O),N=3;if(!A.length){out.innerHTML='<p class="sm">沒找到類似的例子。換短一點的詞，例如「關稅」「缺電」「銅」。</p>';return}
 /* 同月同族群只算一次 */
 const U=[...new Map(A.map(x=>[x.m.m+x.g[0],x])).values()],d=U.filter(x=>x.g[7]&&x.g[7][2]!=null),w=d.filter(x=>x.g[7][2]>x.g[7][3]).length,Z=A.filter(x=>x.e),H=A.filter(x=>!x.e),n=v=>' <b>'+v+'</b> 次';
 /* 先列漲成、沒漲成各 2 次 */
 const S=MORE?A:A.filter(x=>Z.length&&H.length?Z.slice(0,2).includes(x)||H.slice(0,2).includes(x):A.indexOf(x)<N);
 out.innerHTML='<p class="sm">漲成主流'+n(H.length)+(Z.length?'、沒漲成'+n(Z.length):'')+'。'+(d.length?'3 個月後贏過加權'+n(w)+'，沒贏'+n(d.length-w)+'。':'')+'</p>'+S.map(item).join('')+(A.length>S.length?'<button type="button" class="mr2">再看 '+(A.length-S.length)+' 次</button>':'')+'<p class="ft">1、3 個月後從當月底算起。'+(Z.length?'「沒漲成」是人工整理的 '+MS.length+' 件，不是全部。':'沒漲成的只整理了關稅和漲價類。')+'</p>'}
async function go(q){CUR=q.trim();MORE=0;if(!CUR)return show();if(!hasH()||!MS)out.innerHTML='<p class="sm">載入以前的紀錄…</p>';if(!MS)try{const r=await fetch('data/movers-miss.json',{cache:'no-cache'});if(r.ok)MS=(await r.json()).e.filter(e=>e.r)}catch(e){}
 if(hasH())return show();
 needH(()=>{keep();show()},()=>{out.innerHTML='<p class="sm">以前的紀錄暫時讀不到，請再按一次「找」。</p>'})}
box.querySelector('form').onsubmit=e=>{e.preventDefault();inp.blur();go(inp.value)};
inp.onfocus=()=>{ty.hidden=false};inp.oninput=()=>{if(!inp.value){CUR='';show()}};
box.onclick=e=>{const b=e.target.closest('button');if(!b)return;if(b.dataset.t){const t=CUR==b.dataset.t?'':b.dataset.t;inp.value=t;go(t)}else if(b.className=='mr2'){MORE=1;show()}
 else if(b.dataset.m){const k=MV.m.findIndex(x=>x.m==b.dataset.m);VY=b.dataset.m>=r12()?0:+b.dataset.m.slice(0,4);MI=k;keep();$('tm').scrollIntoView({block:'start',behavior:'auto'})}};
box.hidden=false;
})();
