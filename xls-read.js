/* 讀 Excel（.xls 是 BIFF8、.xlsx 見最下面），給交易日誌匯入券商對帳單用；只在瀏覽器內讀，不上傳。
   XLSR(ArrayBuffer) 回傳第一張工作表的二維陣列（全部是文字）。只取文字和數字，不管格式、公式、日期格式。 */
window.XLSR=buf=>{
 const D=new DataView(buf),B=new Uint8Array(buf),u2=o=>D.getUint16(o,true),u4=o=>D.getUint32(o,true),bad=m=>{throw Error(m||'不是 Excel 檔')};
 if(B.length<1536||u4(0)!=0xE011CFD0)bad();
 const ss=1<<u2(30),ms=1<<u2(32),cut=u4(56),pos=s=>(s+1)*ss,END=0xFFFFFFF0,ps=ss/4;
 /* FAT：前 109 個在檔頭，其他在 DIFAT 鏈 */
 const ds=[];for(let i=0;i<109;i++){const s=u4(76+i*4);if(s<END)ds.push(s)}
 for(let s=u4(68),n=0;s<END&&n++<9999;){for(let i=0;i<ps-1;i++){const v=u4(pos(s)+i*4);if(v<END)ds.push(v)}s=u4(pos(s)+ss-4)}
 const fat=s=>{const q=ds[Math.floor(s/ps)];return q==null?END:u4(pos(q)+s%ps*4)};
 const chain=(s,nx,at,sz)=>{const a=[];for(let n=0;s<END;s=nx(s)){if(n++>1e6||at(s)+sz>buf.byteLength+sz)bad('檔案不完整');a.push(at(s))}return a};
 const join=(a,sz,src=B)=>{const o=new Uint8Array(a.length*sz);a.forEach((p,i)=>o.set(src.subarray(p,p+sz),i*sz));return o};
 const dir=join(chain(u4(48),fat,pos,ss),ss),V=new DataView(dir.buffer);let wb=null,root=null;
 for(let o=0;o+128<=dir.length;o+=128){const n=V.getUint16(o+64,true);let s='';for(let i=0;i<n/2-1;i++)s+=String.fromCharCode(V.getUint16(o+i*2,true));const e={s:V.getUint32(o+116,true),n:V.getUint32(o+120,true)};if(dir[o+66]==5)root=e;else if(s=='Workbook')wb=e}
 if(!wb)bad('這個 .xls 版本太舊，請用 Excel 另存成 CSV');
 let S;if(wb.n>=cut)S=join(chain(wb.s,fat,pos,ss),ss);else{const mini=join(chain(root.s,fat,pos,ss),ss),mf=join(chain(u4(60),fat,pos,ss),ss),M=new DataView(mf.buffer);S=join(chain(wb.s,s=>M.getUint32(s*4,true),s=>s*ms,ms),ms,mini)}
 const W=new DataView(S.buffer),w2=o=>W.getUint16(o,true),w4=o=>W.getUint32(o,true),len=Math.min(wb.n,S.length);
 const rk=v=>{let x;if(v&2)x=(v|0)>>2;else{const t=new DataView(new ArrayBuffer(8));t.setUint32(4,(v&0xFFFFFFFC)>>>0,true);x=t.getFloat64(0,true)}return v&1?x/100:x};
 const num=x=>String(+x.toFixed(6));
 /* 共用字串：超過一筆記錄的長度時接在 CONTINUE，字串切到一半時下一段開頭會再給一次編碼旗標 */
 const sst=seg=>{let k=0,o=seg[0][0]+8,e=seg[0][1];const nx=()=>{if(++k>=seg.length)bad('檔案不完整');[o,e]=seg[k]},fx=()=>{if(o>=e)nx()},skip=n=>{while(n>0){fx();const t=Math.min(n,e-o);o+=t;n-=t}};
  const n=w4(seg[0][0]+4),L=[];for(let i=0;i<n;i++){fx();let c=w2(o),f=S[o+2],r=0,x=0,s='';o+=3;if(f&8){r=w2(o);o+=2}if(f&4){x=w4(o);o+=4}
   while(c>0){if(o>=e){nx();f=f&~1|S[o++]&1}const z=f&1?2:1,t=Math.min(c,Math.floor((e-o)/z));if(!t)bad('檔案不完整');for(let j=0;j<t;j++,o+=z)s+=String.fromCharCode(z==2?w2(o):S[o]);c-=t}skip(r*4+x);L.push(s)}return L};
 let T=[],R=[],sheet=-1,lv=0;const put=(r,c,v)=>{(R[r]??=[])[c]=v};
 for(let o=0;o+4<=len;){const id=w2(o),n=w2(o+2),p=o+4;o=p+n;if(o>S.length)break;
  if(id==0x809){if(!lv++){sheet++;if(!sheet&&w2(p)!=0x600)bad('這個 .xls 版本太舊，請用 Excel 另存成 CSV')}}
  else if(id==0xA){if(!--lv&&sheet==1)break}
  else if(id==0x2F)bad('這個檔案有密碼，請先用 Excel 打開另存');
  else if(id==0xFC){const g=[[p,p+n]];while(o+4<=len&&w2(o)==0x3C){const m=w2(o+2);g.push([o+4,o+4+m]);o+=4+m}T=sst(g)}
  else if(sheet==1&&lv==1){const r=w2(p),c=w2(p+2);
   if(id==0xFD)put(r,c,T[w4(p+6)]??'');else if(id==0x203)put(r,c,num(W.getFloat64(p+6,true)));else if(id==0x27E)put(r,c,num(rk(w4(p+6))));
   else if(id==0xBD)for(let i=0;i<(n-6)/6;i++)put(r,c+i,num(rk(w4(p+4+i*6+2))));
   else if(id==0x204){const m=w2(p+6),w=S[p+8]&1;let s='';for(let i=0;i<m;i++)s+=String.fromCharCode(w?w2(p+9+i*2):S[p+9+i]);put(r,c,s)}
   else if(id==6&&w2(p+12)!=0xFFFF)put(r,c,num(W.getFloat64(p+6,true)))}}
 return Array.from(R,a=>Array.from(a||[],v=>v??''))};
/* 新版 Excel（.xlsx）：壓縮檔裡的 XML，回傳格式同上，第一張工作表 */
window.XLSXR=async buf=>{
 const D=new DataView(buf),B=new Uint8Array(buf),td=new TextDecoder(),bad=()=>{throw Error('檔案不完整')};let e=buf.byteLength-22;
 while(e>=0&&D.getUint32(e,true)!=0x06054b50)e--;if(e<0)bad();
 const F={};for(let p=D.getUint32(e+16,true),n=D.getUint16(e+10,true);n--;){if(D.getUint32(p,true)!=0x02014b50)bad();const a=D.getUint16(p+28,true);F[td.decode(B.subarray(p+46,p+46+a))]=[D.getUint16(p+10,true),D.getUint32(p+20,true),D.getUint32(p+42,true)];p+=46+a+D.getUint16(p+30,true)+D.getUint16(p+32,true)}
 const xml=async n=>{const f=F[n];if(!f)return null;const s=f[2]+30+D.getUint16(f[2]+26,true)+D.getUint16(f[2]+28,true),z=B.subarray(s,s+f[1]),t=f[0]?await new Response(new Blob([z]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).text():td.decode(z);return new DOMParser().parseFromString(t,'application/xml')};
 const T=(x,n)=>x?[...x.getElementsByTagNameNS('*',n)]:[],tx=x=>T(x,'t').filter(t=>t.parentNode.localName!='rPh').map(t=>t.textContent).join('');
 const wb=await xml('xl/workbook.xml'),rl=await xml('xl/_rels/workbook.xml.rels'),s0=T(wb,'sheet')[0],id=s0&&[...s0.attributes].find(a=>a.localName=='id'&&a.prefix)?.value,tg=T(rl,'Relationship').find(r=>r.getAttribute('Id')==id)?.getAttribute('Target');
 const sh=await xml(tg?(tg[0]=='/'?tg.slice(1):'xl/'+tg):'xl/worksheets/sheet1.xml');if(!sh)bad();
 const S=T(await xml('xl/sharedStrings.xml'),'si').map(tx),R=[];
 for(const c of T(sh,'c')){const m=(c.getAttribute('r')||'').match(/^([A-Z]+)(\d+)$/);if(!m)continue;const k=[...m[1]].reduce((a,h)=>a*26+h.charCodeAt(0)-64,0)-1,t=c.getAttribute('t'),v=T(c,'v')[0]?.textContent??'';(R[m[2]-1]??=[])[k]=t=='s'?S[+v]??'':t=='inlineStr'?tx(c):t||v===''?v:String(+(+v).toFixed(6))}
 return Array.from(R,a=>Array.from(a||[],v=>v??''))};
