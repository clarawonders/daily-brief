/* 個股的新聞與題材（型態篩選用）。資料來源、比對規則和我的自選 my.html、個股總覽 chips.html 相同，改其中一頁時要一起改；
   題材詞共用 localStorage「my-kw」。近 14 天：盤前新聞、公司公告、盤前速覽、X／新聞風向雲。
   用法：await SF.load(); SF.theme(代號, 名稱, [族群]) → {D 直接點名, K 題材詞, G 同族群, cnt} */
window.SF=(()=>{
const tw=n=>new Date(Date.now()+8*3600e3+n*864e5).toISOString().slice(0,10),jget=u=>fetch(u,{cache:'no-cache'}).then(r=>r.ok?r.json():null).catch(()=>null),MKW=()=>{try{return JSON.parse(localStorage.getItem('my-kw')||'{}')||{}}catch(e){return{}}};
let FEED=null,TWD={},NMS=[],PM=null;
const SYN=[[/PQC|後量子|抗量子/i,'PQC|後量子|抗量子|CNSA'],[/光通訊|光模組|光收發/,'光通訊|光模組|光收發|光互連'],[/800G|1\.6T/i,'800G|1\\.6T'],[/CPO|矽光/i,'CPO|矽光'],[/HBM/i,'HBM|高頻寬記憶體']],rxe=x=>x.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'),kre=w=>new RegExp((SYN.find(s=>s[0].test(w))||[0,rxe(w)])[1],'i');
const kws=c=>MKW()[c]||((TWD._stock||{})[c]||[]),cdata=async f=>{try{const s=await(await fetch(f,{cache:'no-cache'})).text(),i=s.indexOf('const DATA'),a=s.indexOf('[',i);if(i<0)return[];let d=0,q=false;for(let k=a;k<s.length;k++){const h=s[k];if(q){if(h==='\\')k++;else if(h==='"')q=false}else if(h==='"')q=true;else if(h==='['||h==='{')d++;else if((h===']'||h==='}')&&!--d)return JSON.parse(s.slice(a,k+1).replace(/[\u0000-\u001f]/g,' '))}}catch(e){}return[]};
const b2u=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));async function dec(E,pw){const e=new TextEncoder(),km=await crypto.subtle.importKey('raw',e.encode(pw),'PBKDF2',false,['deriveKey']),k=await crypto.subtle.deriveKey({name:'PBKDF2',salt:b2u(E.s),iterations:E.n,hash:'SHA-256'},km,{name:'AES-GCM',length:256},false,['decrypt']);return JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({name:'AES-GCM',iv:b2u(E.i)},k,b2u(E.c))))}
async function feed(){const lo=tw(-14),F=[],U=u=>/^https?:\/\//.test(u||'')?u:'',put=o=>F.push(o),DR={up:1,dn:-1,'偏多':1,'偏空':-1};let pw=null;try{pw=localStorage.getItem('pat-pw')}catch(e){}
const [W,X,N,B,I]=await Promise.all(['data/theme-words.json','x-index.json','news-cloud-index.json','brief/index.json','news/index.json'].map(jget));TWD=W||{};const J=[];
/* X／新聞風向雲：k＝可拿來比對題材的主題層級；貼文層級只拿來找「點名」 */
[[X,'X 風向雲'],[N,'新聞風向雲']].forEach(([L,src])=>(L||[]).filter(z=>z.d>=lo).forEach(z=>J.push(cdata(z.f).then(D=>D.forEach(x=>{put({d:z.d,src,h:x.text,t:x.sum||'',s:DR[x.s]||0,u:z.f,k:1});(x.posts||[]).forEach(p=>put({d:z.d,src:src[0]==='X'?'X @'+p.a:p.a,h:'',t:p.p||'',s:DR[p.s]||0,u:U(p.u)||z.f}))})))));
/* 舊的每日文字雲只到 2026-12-12 */
for(let k=0;k<=14;k++){const d=tw(-k);if(d<='2026-12-12')J.push(cdata(d+'-wordcloud.html').then(D=>D.forEach(x=>put({d,src:'每日文字雲',h:x.text,t:String(x.description||'').replace(/【[^】]*】/g,' '),s:0,u:d+'-wordcloud.html',k:1}))))}
(B||[]).filter(z=>z.d>=lo).forEach(z=>J.push(jget('brief/'+z.d+'.json').then(j=>{if(!j)return;const u='brief.html?d='+z.d,src='盤前速覽';(j.gr||[]).forEach(x=>put({d:z.d,src,h:x.n,t:x.w||'',s:DR[x.d]||0,u,k:1,g:x.n,nm:x.s||''}));(j.ev||[]).forEach(x=>{put({d:z.d,src,h:'',t:x.t||'',s:0,u,k:1});(x.b||[]).forEach(b=>put({d:z.d,src,h:'',t:b,s:0,u}))});(j.st||[]).forEach(x=>put({d:z.d,src,h:x.n,t:x.t||'',s:0,u}))})));
((I||{}).days||[]).filter(d=>d>=lo).forEach(d=>J.push(jget('news/'+d+'.json').then(async j=>{if(!j)return;(j.items||[]).forEach(x=>put({d,src:String(x.src||'新聞').split('・')[0],h:'',t:x.t||'',s:0,u:U(x.u),n:1}));(j.mo||[]).forEach(x=>put({d,src:'公司公告',h:'',t:x.t||'',s:0,u:U(x.u),c:x.c0}));
/* 重點追蹤（加密）：在盤前新聞頁解鎖過的裝置才讀得到，只在記憶體裡用，不另存 */
if(pw&&j.fx&&window.crypto&&crypto.subtle)try{const f=await dec(j.fx,pw),a=Array.isArray(f)?f:f.items||[];a.forEach(x=>x&&x.t&&put({d,src:String(x.src||'重點追蹤').split('・')[0],h:'',t:x.t,s:0,u:U(x.u),n:1}))}catch(e){}})));
await Promise.all(J);const sk=x=>(x.k?0:1)+x.src+'|'+x.h+x.t;FEED=F.sort((a,b)=>{if(a.d!==b.d)return a.d<b.d?1:-1;const p=sk(a),q=sk(b);return p<q?-1:p>q?1:0});TC={}}
let TC={};const cut=(x,re)=>{const a=x.t.split(/[。；;]/).map(z=>z.trim()).filter(Boolean),s=(re&&a.find(z=>re.test(z)))||a[0]||'';return x.h&&!s.includes(x.h)?x.h+'：'+s:s||x.h};
function theme(c,name,groups){if(!FEED)return null;if(TC[c])return TC[c];const nm=name.replace(/\*$/,'').replace(/-?KY.*$/,''),stop=(TWD._stop||[]).includes(nm),lg=NMS.filter(x=>x.length>nm.length&&x.includes(nm)&&x.replace(/-?KY.*$/,'')!==nm),cre=new RegExp('[（(]\\s*'+c+'(?!\\d)'),hit=t=>{if(cre.test(t))return true;if(stop||nm.length<2||!t.includes(nm))return false;lg.concat(TWD._skip||[]).forEach(x=>t=t.split(x).join('　'));return t.includes(nm)};
const seen=new Set(),uq=(a,n)=>{const o=[];for(const z of a){const k=z.x.replace(/[\s「」，、：]/g,'').slice(0,16);if(seen.has(k))continue;seen.add(k);o.push(z);if(o.length>=n)break}return o},nre=new RegExp(rxe(nm)+'|'+c);
const D=uq(FEED.filter(x=>x.c?x.c===c:hit(x.h+' '+x.t)).map(x=>({...x,x:cut(x,nre)})),6),cnt={},K=[];
kws(c).forEach(w=>{const re=kre(w),a=FEED.filter(x=>(x.k||x.n)&&re.test(x.h+' '+x.t));cnt[w]=a.length;/* 整理過的主題排在新聞標題前面 */a.sort((p,q)=>p.d===q.d?(q.k||0)-(p.k||0):0);K.push(...uq(a.slice(0,12).map(x=>({...x,w,x:cut(x,re)})),2))});
const KK=K.slice(0,8),G=[];(groups||[]).forEach(g=>{let re=null;try{re=TWD[g]?new RegExp(TWD[g]):null}catch(e){}FEED.filter(x=>x.k&&(x.g===g||re&&re.test(x.h+' '+x.t))).slice(0,12).forEach(x=>G.push({...x,w:g.split('（')[0],x:cut(x,re)}))});
return TC[c]={D,K:KK,G:uq(G.sort((a,b)=>a.d<b.d?1:-1),3),cnt}}
/* 全部股名：避免「中菲行」被算成「中菲」 */
const names=()=>new Promise(ok=>{const go=()=>{NMS=Object.values((window.CK||{}).S||{}).map(x=>String(x[0]).replace(/\*$/,''));ok()};if(window.CK)return go();const s=document.createElement('script');s.src='chips-data.js';s.onload=s.onerror=go;document.body.append(s)});
/* 找某個詞（例如大客戶名）的消息：整理過的主題和新聞標題，近 14 天 */
const find=(src,n)=>{if(!FEED)return null;let re;try{re=new RegExp(src,'i')}catch(e){return[]}const seen=new Set(),o=[];for(const x of FEED){if(!(x.k||x.n)||!re.test(x.h+' '+x.t))continue;const t=cut(x,re),k=t.replace(/[\s「」，、：]/g,'').slice(0,16);if(seen.has(k)||!re.test(t))continue;seen.add(k);o.push({...x,x:t});if(o.length>=n)break}return o};
return{find,load:()=>PM||(PM=names().then(feed).catch(()=>{FEED=FEED||[]})),ready:()=>!!FEED,theme,kws,setK(c,a){const m=MKW();m[c]=a;try{localStorage.setItem('my-kw',JSON.stringify(m))}catch(e){}delete TC[c]}}})();
