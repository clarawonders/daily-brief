/* 處置股小標籤：我的自選、個股總覽、交易日誌共用。讀 data/punish.json（scripts/punish.py 每天更新），只寫事實。
   用法：PUN.load(重畫函式)；PUN.txt(代號) 回傳文字、PUN.tag(代號) 回傳標籤 HTML，沒有就是空字串；PUN.note() 資料太舊或沒抓到時的提醒。
   只抓一份全市場清單再比對，不會把你看的股票傳出去。 */
window.PUN=(()=>{let J=null,P={},W={};
const E=s=>String(s??'').replace(/[&<>"]/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[m])),day=()=>new Date(Date.now()+8*3600e3).toISOString().slice(0,10),md=d=>(+d.slice(5,7))+'/'+(+d.slice(8,10));
const load=cb=>fetch('data/punish.json',{cache:'no-cache'}).then(r=>r.ok?r.json():null).catch(()=>null).then(j=>{if(!j||!Array.isArray(j.p))return;J=j;P={};W={};j.p.forEach(x=>P[x.c]=x);(j.w||[]).forEach(x=>W[x.c]=x);cb&&cb()});
/* 恢復日當天起就不再顯示；處置優先於注意累計 */
const txt=c=>{const T=day(),x=P[c];if(x&&x.o>T)return x.s>T?md(x.s)+' 起處置，'+md(x.o)+' 恢復':x.e<T?md(x.o)+' 恢復正常':'處置中，'+md(x.o)+' 恢復';return W[c]?'注意累計，可能被處置':''};
const why=c=>{const x=P[c];return x&&x.o>day()?'處置 '+md(x.s)+'～'+md(x.e)+'，原因：'+x.r+'（'+x.w+'）':W[c]?'官方公布：'+W[c].t:''};
const css=()=>{if(document.getElementById('pun-css'))return;const s=document.createElement('style');s.id='pun-css';s.textContent='.pun{display:inline-block;font-size:12.5px;font-weight:700;line-height:1.5;border-radius:6px;padding:1px 8px;white-space:nowrap;color:var(--or,#c2570c);background:color-mix(in srgb,var(--or,#c2570c) 13%,transparent)}';document.head.append(s)};
const tag=c=>{const t=txt(c);if(!t)return'';css();return '<span class="pun" title="'+E(why(c))+'">'+E(t)+'</span>'};
/* 平日每天會更新兩次；超過 5 天沒更新，或有來源沒抓到，就寫出來，免得以為沒有處置股 */
const note=()=>{if(!J)return'';const S=Object.entries(J.src||{}).filter(([,v])=>!v.ok),old=(Date.parse(day())-Date.parse(J.at.slice(0,10)))/864e5>5;return S.length?'處置股資料沒抓齊（'+S.map(([k,v])=>k+(v.at?'只到 '+md(v.at.slice(0,10)):'還沒有資料')).join('、')+'）。':old?'處置股資料只到 '+md(J.at.slice(0,10))+'。':''};
return{load,txt,tag,why,note}})();
