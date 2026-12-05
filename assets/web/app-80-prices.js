// ═══════════════════════════════════════════════
// ⚖ ПОРІВНЯННЯ ЦІН МІЖ МАГАЗИНАМИ
// ═══════════════════════════════════════════════
async function openCompare(id){
  const modal=g('cmpModal'), box=g('cmpBody');
  if(!modal||!box) return;
  modal.style.display='flex';
  box.innerHTML='<div class="none">'+t('loading')+'</div>';
  try{
    const d=await fetch('/api/suppliers/compare?id='+encodeURIComponent(id)).then(r=>r.json());
    if(!d.ok){ box.innerHTML='<div class="none">'+esc(d.error||t('sup.notFound'))+'</div>'; return; }
    const p=d.product||{}, ms=d.matches||[];
    const shopH = LANG==='ru'?'МАГАЗИН':LANG==='en'?'SHOP':'МАГАЗИН';
    const prodH = LANG==='ru'?'ТОВАР':LANG==='en'?'PRODUCT':'ТОВАР';
    const priceH = LANG==='ru'?'ЦЕНА':LANG==='en'?'PRICE':CT.price;
    const diffH = LANG==='ru'?'РАЗНИЦА':LANG==='en'?'DIFF':CT.diff;
    let html=`<div style="font-size:13px;font-weight:700;line-height:1.35">${esc(p.title||'')}</div>
      <div style="font-size:11px;color:var(--mu);margin:4px 0 12px">${t('sup.compareBase')}: ${esc(p.sourceName||'')} · $${(p.price||0).toFixed(2)}</div>`;
    if(!ms.length){
      html+='<div class="none">'+t('sup.compareNone')+'</div>';
    } else {
      html+='<table class="sup-table"><thead><tr><th>'+shopH+'</th><th>'+prodH+'</th><th style="text-align:right">'+priceH+'</th><th style="text-align:right">'+diffH+'</th></tr></thead><tbody>';
      ms.forEach(m=>{
        const diff=Number(m.diff||0);
        const cls=diff<0?'pr-cheaper':diff>0?'pr-expensive':'pr-same';
        html+=`<tr><td style="white-space:nowrap">${esc(m.sourceEmoji||'')} ${esc(m.sourceName||'')}</td>
          <td style="max-width:260px"><a href="${esc(safeLinkUrl(m.url))}" target="_blank" rel="noopener noreferrer" style="color:var(--tx);text-decoration:none">${esc((m.title||'').substring(0,80))}</a><span style="color:var(--mu);font-size:9px"> · ${m.match}%</span></td>
          <td style="text-align:right;font-family:var(--font)">$${(m.price||0).toFixed(2)}</td>
          <td style="text-align:right" class="cmp-pr ${cls}">${diff>0?'+':''}${diff.toFixed(2)}$</td></tr>`;
      });
      html+='</tbody></table>';
      if(d.best){
        const bestTxt = LANG==='ru'?'✅ Дешевле всего:':LANG==='en'?'✅ Cheapest:':'✅ Найдешевше:';
        html+=`<div style="margin-top:12px;font-size:12px;color:var(--gr)">${bestTxt} <b>${esc(d.best.sourceName||'')}</b> — $${(d.best.price||0).toFixed(2)}</div>`;
      }
    }
    box.innerHTML=html;
  }catch(e){ box.innerHTML='<div class="none">⚠ '+esc(String(e))+'</div>'; }
}
function closeCmp(){ const m=g('cmpModal'); if(m) m.style.display='none'; }

// ═══════════════════════════════════════════════
// 📈 ІСТОРІЯ ЦІНИ
// ═══════════════════════════════════════════════
async function openHistory(id){
  const m=g('histModal'), box=g('histBody');
  if(!m||!box) return;
  m.style.display='flex';
  box.innerHTML='<div class="none">'+t('loading')+'</div>';
  try{
    const d=await fetch('/api/suppliers/history?id='+encodeURIComponent(id)).then(r=>r.json());
    if(!d.ok){ box.innerHTML='<div class="none">'+esc(d.error||t('sup.notFound'))+'</div>'; return; }
    const h=d.history||[];
    const nowTxt = LANG==='ru'?'сейчас':LANG==='en'?'now':'зараз';
    let html=`<div style="font-size:15px;font-weight:700;line-height:1.35;margin-bottom:4px">${esc(d.title||'')}</div>
      <div style="font-size:13px;color:var(--mu);margin-bottom:14px">${esc(d.sourceName||'')} · ${nowTxt} $${(d.price||0).toFixed(2)}</div>`;
    if(h.length<2){
      html+='<div class="none">'+t('sup.historyEmpty')+'</div>';
    } else {
      const vals=h.map(x=>Number(x[1]));
      const mn=Math.min(...vals), mx=Math.max(...vals);
      const W=540,H=150,pad=10,span=(mx-mn)||1;
      const pt=(x,i)=>{
        const px=pad+(W-2*pad)*(i/(h.length-1));
        const py=H-pad-(H-2*pad)*((Number(x[1])-mn)/span);
        return [px,py];
      };
      const pts=h.map(pt).map(p=>p[0].toFixed(1)+','+p[1].toFixed(1)).join(' ');
      const dots=h.map(pt).map(p=>`<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="3.2" fill="var(--a1)"/>`).join('');
      const first=Number(h[0][1]), last=Number(h[h.length-1][1]);
      const diff=last-first, pct=first?((last/first-1)*100):0;
      const color=diff<0?'var(--gr)':diff>0?'var(--rd)':'var(--mu)';
      html+=`<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;background:var(--bg2);border:1px solid var(--brd);border-radius:12px">
        <polyline points="${pts}" fill="none" stroke="var(--a1)" stroke-width="2.5" stroke-linejoin="round"/>${dots}
      </svg>
      <div style="display:flex;justify-content:space-between;margin-top:10px;font-size:13px">
        <span style="color:var(--mu)">${LANG==='ru'?'мин':LANG==='en'?'min':'мін'} $${mn.toFixed(2)} · ${LANG==='ru'?'макс':LANG==='en'?'max':'макс'} $${mx.toFixed(2)}</span>
        <span style="color:${color};font-weight:700">${diff>=0?'+':''}${diff.toFixed(2)}$ (${pct>=0?'+':''}${pct.toFixed(1)}%)</span>
      </div>
      <div style="margin-top:8px;font-size:12px;color:var(--mu)">${LANG==='ru'?'Точек':LANG==='en'?'Points':'Точок'}: ${h.length} · ${LANG==='ru'?'последнее изменение':LANG==='en'?'last change':'остання зміна'} ${new Date(Number(h[h.length-1][0])*1000).toLocaleString(dateLocale())}</div>`;
    }
    box.innerHTML=html;
  }catch(e){ box.innerHTML='<div class="none">⚠ '+esc(String(e))+'</div>'; }
}
function closeHist(){ const m=g('histModal'); if(m) m.style.display='none'; }

