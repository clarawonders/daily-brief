/* 訂單小標籤：我的自選、個股總覽共用。讀 data/orders.json（scripts/orders.py 每季更新），規則和 revenue.html「訂單」分頁相同。
   訂單增：合約負債約當 1 個月營收以上、年增為正，而且比單季營收年增高 10 個百分點以上。
   訂單減：合約負債連兩季各少 0.5% 以上（下降前也要有 1 個月營收以上）。兩個都符合時寫「訂單減」。
   用法：OTAG.load(重畫函式)；OTAG.tag(代號) 回傳標籤 HTML，沒有就是空字串；OTAG.get() 回傳整份資料。只抓整份清單再比對，不會把你看的股票傳出去。 */
window.OTAG=(()=>{let P=null,S={},Q='';
const get=()=>P||(P=fetch('data/orders.json',{cache:'no-cache'}).then(r=>r.ok?r.json():null).catch(()=>null).then(j=>{if(!j||!j.s){P=null;return null}S=j.s;Q=Object.values(S).map(x=>x.q).sort().pop()||'';return j}));
const load=cb=>get().then(j=>{if(j&&cb)cb()});
/* 只看最新一季；還沒公布新一季的公司先不標 */
const st=c=>{const x=S[c];if(!x||x.q!==Q||x.ck===0||x.mo==null)return 0;const a=x.c.slice(-3),n=x.qs.slice(-3);
if(a.length===3&&a.every(v=>v>0)&&(+n[2].slice(0,2)*4+ +n[2][3])-(+n[0].slice(0,2)*4+ +n[0][3])===2&&a[2]<a[1]*.995&&a[1]<a[0]*.995&&x.mo*a[0]/a[2]>=1)return-1;
return x.mo>=1&&x.cy>0&&x.ry!=null&&x.cy-x.ry>=10?1:0};
const pc=v=>(v>0?'+':'')+Math.round(v)+'%';
const tag=c=>{const k=st(c);if(!k)return'';const x=S[c],v=k>0?'--up':'--dn';return'<span title="20'+x.q+' 合約負債'+(k>0?'年增 '+pc(x.cy)+'，單季營收年增 '+pc(x.ry):'連兩季減少')+'。只供觀察，不是買賣訊號" style="display:inline-block;font-size:12.5px;font-weight:700;line-height:1.5;border-radius:6px;padding:1px 8px;white-space:nowrap;color:var('+v+');background:color-mix(in srgb,var('+v+') 12%,transparent)">訂單'+(k>0?'增':'減')+'</span>'};
return{get,load,tag,st}})();
