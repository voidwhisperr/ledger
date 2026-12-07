
/* Диспетчер подій. Розмітка несе data-act="назва" (клік) або
   data-change / data-input / data-keydown / data-blur, аргументи — JSON
   у data-args. Виконується ACTS[name].apply(el, args), тому this = елемент
   (як в inline-обробника). Токени в data-args:
     "@el"      → сам елемент
     "@event"   → подія, що прийшла в диспетчер
     "@value"   → el.value
     "@checked" → el.checked (boolean)
   Жодного eval/new Function: обробники — звичайні функції з ACTS. */
const ACTS = Object.create(null);
const ACT_ATTR = {click:"data-act", change:"data-change", input:"data-input",
                  keydown:"data-keydown", blur:"data-blur"};
function actArgs(el, ev, attr){
  /* аргументи можуть бути свої для кожної події: data-keydown-args */
  const raw = (attr && el.getAttribute(attr + "-args")) || el.getAttribute("data-args");
  if(!raw) return [];
  let list;
  try{ list = JSON.parse(raw); }catch(e){ return []; }
  if(!Array.isArray(list)) list = [list];
  /* {$s:"…"} — це ЛІТЕРАЛЬНИЙ рядок, а не токен: так користувацьке значення,
     що випадково дорівнює "@checked", не стане boolean (Bug 2026-12-02). */
  return list.map(v => {
    if(v && typeof v === "object" && !Array.isArray(v) && typeof v.$s === "string") return v.$s;
    return v === "@el" ? el : v === "@event" ? ev
         : v === "@value" ? el.value : v === "@checked" ? !!el.checked : v;
  });
}
function actRun(el, ev, attr){
  const name = el.getAttribute(attr);
  if(!name) return;
  const fn = ACTS[name];
  if(typeof fn !== "function"){ console.warn("act: немає обробника «" + name + "»"); return; }
  try{ fn.apply(el, actArgs(el, ev, attr)); }
  catch(err){ console.error("act «" + name + "»:", err); }
}
for(const _ev of Object.keys(ACT_ATTR)){
  const _attr = ACT_ATTR[_ev];
  document.addEventListener(_ev, ev => {
    const t = ev.target;
    const el = (t && t.closest) ? t.closest("[" + _attr + "]") : null;
    if(el) actRun(el, ev, _attr);
  }, _ev === "blur");   /* blur не спливає — фаза перехоплення */
}
window.__acts = ACTS;

/* Обгортки для колишніх inline-виразів (не простий виклик одного fn(...)). */
function reloadPage(){ location.reload(); }
function tabEl(name){ return document.getElementById("tab-btn-" + name); }
function navMail(){ sw("mail", this); loadMailQueue(); }
function navChannels(){ sw("channels", this); loadPlatforms(); loadEldorado(); }
function navSupply(){ sw("supply", this); loadSupply(); }
function navBuy(){ sw("buy", this); loadBuyList(true); }
function navTaobao(){ sw("taobao", this); loadTaobao(); }
function navInventory(){ sw("inventory", this); loadInventory(); }
function navStats(){ sw("stats", this); renderStats(); setTimeout(renderRevenueChart, 80); }
function navPlus(){ sw("plus", this); loadPlus(); }
function navSetup(){ sw("setup", this); loadBackupList(); loadSettings(); loadMobile(); initDesktopPrefs(); }
function ovGoTracker(){ sw("tracker", tabEl("tracker")); }
function ovGoChannels(){ sw("channels", tabEl("channels")); loadPlatforms(true); }
function ovGoTaobao(){ sw("taobao", tabEl("taobao")); }
function ovGoMail(){ sw("mail", tabEl("mail")); loadMailQueue(); }
function plFeeInput(){ plClearErr(this); updateFeePreview(); }
function plRangeChange(){ toggleCustomDateRange(); renderPurchases(); }
function dealClearAll(){ if(confirm(t("deal.clearConfirm"))){ purchases = []; savePL(); renderPurchases(); } }
function edPageReset(){ edPg = 1; renderEldorado(); }
function edRangeChange(){ toggleEdRange(); edPg = 1; renderEldorado(); }
function tbHowOpen(){ const el = document.getElementById("tbHow"); if(!el) return; el.open = true; el.scrollIntoView({behavior:"smooth"}); }
function tbSetGame(){ tbGame = this.value; renderTaobao(); }
function tbSetSeg(){ tbSeg = this.value; renderTaobao(); }
function tbSetRegion(){ tbRegion = this.value; renderTaobao(); }
function tbSetSort(){ tbSort = this.value; renderTaobao(); }
function pwaBackdropClose(ev){ if(ev && ev.target === this) closePwaHelp(); }
function pwaHelpClose(ev){ if(ev) ev.preventDefault(); closePwaHelp(); return false; }
function diagAndTokens(){ diagLoad(); tokensCheck(); }
function closeBulkRename(){ const m = g("bulkRenameModal"); if(m) m.style.display = "none"; }
function closeBulkFee(){ const m = g("bulkFeeModal"); if(m) m.style.display = "none"; }
function cmdkBackdrop(ev){ if(ev && ev.target === this) closeCmdk(); }
function tbShowAllNow(){ tbShowAll = true; renderTaobao(); }
function printPage(){ window.print(); }
/* Експорт по GET не створює бекап-пароль (навмисно) — тому спершу робимо
   бекап (він і створює ключ), потім віддаємо файл. href лишається як fallback. */
function backupExport(ev){
  if(ev) ev.preventDefault();
  const go = () => { location.href = '/api/backup/export'; };
  try{
    fetch('/api/backup/run', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'})
      .then(go, go);
  }catch(e){ go(); }
}
function closeEdModal(){ const m = document.getElementById("edModal"); if(m) m.remove(); }
function cmdkKeys(ev){
  if(!ev) return;
  if(ev.key === "Escape") closeCmdk();
  if(ev.key === "Enter"){
    const b = document.querySelector("#cmdkList .cmdk-item");
    if(b) b.click();
  }
}


/* Обгортки для колишніх inline-виразів (не простий виклик). */

function actAttr(name, args, ev){
  const attr = ev ? ("data-" + ev) : "data-act";
  /* Рядки, що збігаються з токенами, загортаємо в {$s}, щоб дані користувача
     ніколи не інтерпретувалися як токен. */
  const TOK = {"@el":1, "@event":1, "@value":1, "@checked":1};
  /* {tok:"@value"} — явний токен; рядок, що просто збігається з токеном, — дані. */
  const payload = JSON.stringify((args || []).map(v =>
    (v && typeof v === "object" && typeof v.tok === "string") ? v.tok
    : (typeof v === "string" && TOK[v]) ? {"$s": v} : v));
  const safe = String(name).replace(/[^A-Za-z0-9_$]/g, "");
  if(payload === "[]") return attr + '="' + safe + '"';
  const json = String(payload).replace(/&/g, "&amp;").replace(/"/g, "&quot;")
                              .replace(/</g, "&lt;").replace(/>/g, "&gt;");
  return attr + '="' + safe + '" data-args="' + json + '"';
}
