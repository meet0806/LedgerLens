const $ = id => document.getElementById(id);
const usd = n => n == null ? '—' : (n/100).toLocaleString('en-US',{style:'currency',currency:'USD'});
const esc = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
let rows, cases, current, model, mode;
const drafts = new Map(), pending = new Set();
async function api(path,post) {
  const r = await fetch('/api/'+path, post ? {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(post)} : {});
  if (!r.ok) throw Error('Request failed');
  return r.json();
}
async function init(){
  const data = await api('batch');
  rows = data.rows; model = data.model; mode = data.embeddings;
  cases = rows.filter(c=>c.flags.length);
  current = cases.find(c=>c.status==='Open') || cases[0];
  render();
}
function render(){
  const reviewed = cases.filter(c=>c.status==='Reviewed').length;
  const sum = key=>rows.reduce((n,c)=>n+c[key],0);
  const metric = (label,value,detail)=>`<div class="metric">${label}<b>${value}</b>${detail}</div>`;
  $('stats').innerHTML = metric('Invoices checked',rows.length,usd(sum('total'))+' billed')
    + metric('Exceptions',cases.length,(rows.length-cases.length)+' matched')
    + metric('Flagged amount',usd(sum('exposure')),'Before human review')
    + metric('Review progress', reviewed+' / '+cases.length,`<div class="track"><div style="width:${100*reviewed/(cases.length||1)}%"></div></div>`);
  const visible = cases.filter(c=>$('filter').value==='All'||c.status===$('filter').value);
  if (!visible.includes(current)) current = visible[0];
  $('list').innerHTML = visible.map(c=>`
    <button class="row ${current===c?'active':''}" aria-pressed="${current===c}" data-row="${cases.indexOf(c)}">
    <span class="between"><strong>${esc(c.vendor)}</strong><strong>${usd(c.exposure)}</strong></span>
    <span class="sub">${esc(c.invoice)} · ${c.status==='Open'?'Open':'✓ Reviewed'}</span>
    <span class="sub">${esc(c.flags[0].split(' ·')[0].split(' by ')[0])}${c.flags.length>1?' +1':''}</span></button>`).join('') || '<p class="empty">No invoices in this view.</p>';
  document.querySelectorAll('.row').forEach(btn=>btn.onclick=()=>{current=cases[btn.dataset.row];render()});
  if (!current) { $('detail').innerHTML='<p>Select another filter to see invoices.</p>'; return; }
  detail(current);
}
async function detail(c){
  const done = c.status==='Reviewed';
  $('detail').innerHTML = `<div class="between">
    <div><div class="title"><h2>${esc(c.vendor)}</h2><span class="pill ${done?'done':''}">${c.status}</span></div>
    <p>Invoice ${esc(c.invoice)} · ${esc(c.po)}</p></div>
    <div class="amount"><small>Flagged amount</small><b>${usd(c.exposure)}</b></div></div>
    <table><thead><tr><th>Record</th><th>Units</th><th>Unit price</th><th>Total</th></tr></thead>
    <tbody><tr><td>Invoice</td><td>${c.qty}</td><td>${usd(c.unit_price)}</td><td>${usd(c.total)}</td></tr>
    <tr><td>Order</td><td>${c.ordered??'—'}</td><td>${usd(c.rate)}</td><td>${usd(c.rate==null?null:c.ordered*c.rate)}</td></tr>
    <tr><td>Receipt</td><td>${c.received??'—'}</td><td>—</td><td>—</td></tr></tbody></table>
    ${c.flags.map(f=>`<div class="flag">● &nbsp;${esc(f)}</div>`).join('')}
    <div id="policies" aria-live="polite"><p class="policy">Retrieving policies from Chroma…</p></div>
    <div class="assist"><div class="between"><div><h3>✧ &nbsp;AI handoff</h3><small>Local model · ${esc(model)}</small></div>
    <button id="generate" class="btn">Draft request</button></div>
    <div id="draft" aria-live="polite"></div></div>
    <div class="between actions"><small>Review status only · No payment approval</small>
    <button class="btn primary" id="review">${done?'Reopen case':'Mark reviewed'}</button></div>`;
  $('review').onclick=async e=>{
    e.target.disabled=true;
    try {const result=await api('cases/'+c.id+'/review',{status:done?'Open':'Reviewed'});
      c.status=result.status;render();
    } catch {e.target.disabled=false;alert('Could not save this review.');}
  };
  $('generate').onclick=()=>generate(c);
  showDraft(c);
  try {
    const policies=await api('cases/'+c.id+'/policies');
    if (c!==current) return;
    $('policies').innerHTML=policies.map(p=>`<div class="policy"><h3><span class="code">${esc(p.id)}</span>${esc(p.title)}</h3>
      <p>${esc(p.text)}</p><small>Owner · ${esc(p.owner)} &nbsp; / &nbsp; Chroma · ${esc(mode)}</small></div>`).join('');
  } catch {if (current===c) $('policies').textContent='Policy search unavailable. Check the embedding setup.'}
}
function showDraft(c){
  const d=drafts.get(c.id), busy=pending.has(c.id);
  $('generate').disabled=busy;
  $('generate').textContent=busy?'Drafting…':d?'Regenerate':'Draft request';
  $('draft').innerHTML=busy?'<p>Running locally. You can review other cases while you wait.</p>':
    d?.error?'<p>Draft unavailable. Check the local server.</p>':d?
    `<textarea aria-label="Editable request" rows="4">${esc(d.message)}</textarea>
    <p>${esc(d.source)} · ${esc(d.citations.join(', '))}</p><small>Verify before use. Edits last until refresh.</small>`:
    '<small>Generate an editable request using the findings and policy text.</small>';
  const field=$('draft').querySelector('textarea');
  if (field) field.oninput=()=>d.message=field.value;
}
async function generate(c){
  pending.add(c.id);showDraft(c);
  try {drafts.set(c.id,await api('cases/'+c.id+'/draft',{}))}
  catch {drafts.set(c.id,{error:true})}
  finally {pending.delete(c.id);if(current===c) showDraft(c)}
}
$('filter').onchange=render;
init().catch(()=>$('list').textContent='Unable to load the batch. Restart the server.');
