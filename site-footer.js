/* 藏金閣：共用資料來源與免責聲明（頁尾）。在頁面 </body> 前加 <script src="site-footer.js" defer></script>；
   盤前速覽頁加 data-extra="news"，X 熱詞雲加 data-extra="x"。
   首頁有自己的頁尾（#ft-legal），文字放進那裡，不另外加一塊。 */
(function(){
  var me=document.currentScript||document.querySelector('script[src*="site-footer.js"]');
  var extra=me&&me.getAttribute('data-extra');
  var lines=[
    '資料來源：公開資訊觀測站、臺灣證券交易所、證券櫃檯買賣中心、臺灣期貨交易所、臺灣集中保管結算所。',
    '本站內容為個人資訊整理與觀察紀錄，數據由程式自動抓取，可能有延遲或錯誤，請以官方公告為準。所有內容僅供參考，不構成任何投資建議，投資決策與盈虧請自行評估與負責。'
  ];
  if(extra==='news')lines.splice(1,0,'新聞與社群觀點整理自公開報導及 X 貼文，未逐一查證。');
  if(extra==='x')lines.splice(1,0,'X 貼文內容僅代表發文者個人觀點，未經查證。');
  function add(){
    if(document.getElementById('site-legal'))return;
    var h=document.getElementById('ft-legal');
    if(h){
      var L=[['資料來源',lines[0].replace('資料來源：','')],['使用聲明',lines.slice(1).join('')]],at=h.firstChild;
      L.forEach(function(x){['dt','dd'].forEach(function(t,i){var e=document.createElement(t);e.textContent=x[i];h.insertBefore(e,at)})});
      return;
    }
    var d=document.createElement('div');
    d.id='site-legal';
    d.setAttribute('style','max-width:1100px;margin:8px auto 24px;padding:12px 16px 0;border-top:1px solid var(--ln,#dfe4f0);font-size:12px;line-height:1.7;color:var(--mu,#5b6480)');
    lines.forEach(function(t){var p=document.createElement('p');p.style.margin='0 0 4px';p.textContent=t;d.appendChild(p)});
    document.body.appendChild(d);
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',add);else add();
})();
