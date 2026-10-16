"""Standalone ShapeShift comparison page for the local ACRE service."""

SHAPESHIFT_DEMO = r'''<!doctype html>
<html lang="nl">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ACRE × ShapeShift</title>
<style>
:root{color-scheme:light dark;--bg:#f5f7fb;--panel:#fff;--soft:#f0f3f8;--ink:#162033;--muted:#667085;--line:#d9dfeb;--accent:#f5bd32;--green:#138a5b;--red:#bf3f45;--blue:#356ae6;--shadow:0 18px 55px rgba(30,45,75,.11)}
@media(prefers-color-scheme:dark){:root{--bg:#10131a;--panel:#171c26;--soft:#202735;--ink:#eef2fa;--muted:#aab4c7;--line:#30394a;--accent:#ffd15b;--green:#55c995;--red:#ff858b;--blue:#85a8ff;--shadow:0 18px 55px rgba(0,0,0,.28)}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 Inter,ui-sans-serif,system-ui,sans-serif}.shell{max-width:1540px;margin:0 auto;padding:36px 22px 60px}.eyebrow{font-size:12px;text-transform:uppercase;letter-spacing:.13em;color:var(--muted)}h1{font-size:clamp(28px,4vw,48px);line-height:1.08;margin:8px 0 12px;font-weight:650}h2{font-size:18px;margin:0}p{margin:0;color:var(--muted)}.intro{max-width:900px}.composer{margin:30px 0 18px;background:var(--panel);border:1px solid var(--line);border-radius:20px;box-shadow:var(--shadow);padding:18px}.input-row{display:flex;gap:12px}.input-row input{width:100%;min-height:52px;border:1px solid var(--line);border-radius:13px;background:var(--bg);color:var(--ink);padding:0 16px;font:inherit;font-size:16px}.input-row input:focus{outline:3px solid color-mix(in srgb,var(--blue) 24%,transparent);border-color:var(--blue)}button{border:0;border-radius:13px;background:var(--ink);color:var(--panel);font:inherit;font-weight:650;padding:0 20px;min-height:52px;cursor:pointer}button:disabled{opacity:.5;cursor:wait}.samples{display:flex;flex-wrap:wrap;gap:8px;margin-top:13px}.sample{min-height:34px;padding:6px 11px;background:var(--soft);color:var(--ink);border:1px solid var(--line);font-size:13px;font-weight:500}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}.lane{background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:18px;min-width:0}.lane-head{display:flex;align-items:start;justify-content:space-between;gap:12px;margin-bottom:16px}.badge{display:inline-flex;align-items:center;border-radius:999px;background:var(--soft);padding:4px 9px;color:var(--muted);font-size:12px;white-space:nowrap}.badge.good{color:var(--green)}.badge.bad{color:var(--red)}.card{min-height:190px;border-radius:16px;background:var(--soft);padding:18px;display:flex;flex-direction:column;justify-content:center;transition:transform .22s ease,background .22s ease}.card.has-result{transform:translateY(-2px)}.card-title{font-size:13px;text-transform:uppercase;letter-spacing:.1em;color:var(--muted);margin-bottom:8px}.card-main{font-size:24px;font-weight:650;overflow-wrap:anywhere}.card-detail{margin-top:10px;color:var(--muted);white-space:pre-wrap;overflow-wrap:anywhere}.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:14px 0}.metric{background:var(--soft);border-radius:11px;padding:10px}.metric span{display:block;color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.06em}.metric strong{display:block;margin-top:3px;font-size:13px;overflow-wrap:anywhere}.section{border-top:1px solid var(--line);padding-top:12px;margin-top:12px}.section summary{cursor:pointer;color:var(--muted);font-size:13px}.section pre{white-space:pre-wrap;overflow-wrap:anywhere;font:12px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace;color:var(--muted)}.guardrails{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}.guard{border:1px solid var(--line);border-radius:999px;padding:3px 8px;font-size:11px;color:var(--muted)}.status{min-height:24px;margin:10px 2px 0;color:var(--muted)}.foot{display:flex;justify-content:space-between;gap:18px;margin-top:20px;font-size:12px;color:var(--muted)}a{color:var(--blue)}@media(max-width:1080px){.grid{grid-template-columns:1fr 1fr}.lane:last-child{grid-column:1/-1}}@media(max-width:760px){.grid{grid-template-columns:1fr}.lane:last-child{grid-column:auto}.input-row{flex-direction:column}.input-row button{width:100%}.metrics{grid-template-columns:1fr}.foot{flex-direction:column}}
</style>
</head>
<body><main class="shell">
<div class="eyebrow">Lokale vergelijkingsdemo</div>
<h1>ACRE × ShapeShift</h1>
<p class="intro">Dezelfde invoer en deterministische kaartparser via drie routes: een directe LLM, ACRE met een grounded LLM-response plus EmbeddingGemma 2, en ACRE met uitsluitend EmbeddingGemma 2 voor de decision.</p>
<section class="composer">
  <form id="form" class="input-row"><input id="input" maxlength="2000" autocomplete="off" value="split €240 between 3 people" aria-label="ShapeShift invoer"><button id="run" type="submit">Vergelijk</button></form>
  <div class="samples" aria-label="Voorbeelden">
    <button class="sample" type="button">buy milk, eggs, bread and coffee</button>
    <button class="sample" type="button">25 min focus</button>
    <button class="sample" type="button">pizza or burgers?</button>
    <button class="sample" type="button">18% of 3450</button>
  </div>
  <div id="status" class="status" aria-live="polite">Kies een voorbeeld of voer eigen tekst in.</div>
</section>
<section class="grid">
  <article class="lane" id="direct-lane">
    <div class="lane-head"><div><h2>Zonder ACRE</h2><p>Directe LLM-classificatie</p></div><span class="badge">modelvoorstel</span></div>
    <div class="card" data-card><div class="card-title">Wacht op invoer</div><div class="card-main">Eén modelcall</div><div class="card-detail">Geen capability, evidence of ACRE-trace.</div></div>
    <div class="metrics" data-metrics></div><div class="guardrails" data-guards></div><details class="section"><summary>Ruwe response</summary><pre data-raw></pre></details>
  </article>
  <article class="lane" id="acre-lane">
    <div class="lane-head"><div><h2>Met ACRE</h2><p>LLM + EmbeddingGemma 2</p></div><span class="badge good">evidence-bound</span></div>
    <div class="card" data-card><div class="card-title">Wacht op invoer</div><div class="card-main">Capability → evidence → outputs</div><div class="card-detail">Decision kan abstainen en voert niets uit.</div></div>
    <div class="metrics" data-metrics></div><div class="guardrails" data-guards></div><details class="section"><summary>Run, evidence en trace</summary><pre data-raw></pre></details>
  </article>
  <article class="lane" id="embedding-lane">
    <div class="lane-head"><div><h2>ACRE decision-only</h2><p>Alleen EmbeddingGemma 2</p></div><span class="badge good">geen LLM</span></div>
    <div class="card" data-card><div class="card-title">Wacht op invoer</div><div class="card-main">Capability → evidence → decision</div><div class="card-detail">Geen tekstgeneratie; alleen begrensde ranking en abstention.</div></div>
    <div class="metrics" data-metrics></div><div class="guardrails" data-guards></div><details class="section"><summary>Decision-only run en trace</summary><pre data-raw></pre></details>
  </article>
</section>
<footer class="foot"><span>Kaartconcept geïnspireerd door <a href="https://github.com/anishfn/shapeshift" target="_blank" rel="noreferrer">ShapeShift</a> (MIT). Parsers rekenen deterministisch: het model kiest alleen het kaarttype.</span><span>Geen geselecteerde optie wordt automatisch uitgevoerd.</span></footer>
</main>
<script>
const form=document.getElementById('form'),input=document.getElementById('input'),button=document.getElementById('run'),status=document.getElementById('status');
document.querySelectorAll('.sample').forEach(x=>x.addEventListener('click',()=>{input.value=x.textContent;form.requestSubmit()}));
const esc=v=>v==null?'—':String(v);
function summary(card){if(!card)return {main:'Geen kaart',detail:'Classificatie leverde geen bruikbaar resultaat.'};
 if(card.type==='split')return {main:`${esc(card.per_person)} per persoon`,detail:`${esc(card.amount)} verdeeld over ${esc(card.people)} personen`};
 if(card.type==='calc')return {main:esc(card.result),detail:card.source_text};
 if(card.type==='todo')return {main:`${(card.items||[]).length} items`,detail:(card.items||[]).map(x=>'✓ '+x).join('\n')};
 if(card.type==='timer')return {main:card.duration?`${card.duration.value} ${card.duration.unit}`:'Timer',detail:card.source_text};
 if(card.type==='poll')return {main:'Poll',detail:(card.options||[]).join('  ·  ')};
 if(card.type==='expense')return {main:`${esc(card.currency)} ${esc(card.amount)}`,detail:card.source_text};
 if(card.type==='color')return {main:esc(card.color),detail:'Kleurkaart'};
 return {main:card.title||card.type,detail:card.details||card.source_text};}
function render(lane,data,isAcre){const card=lane.querySelector('[data-card]'),s=summary(data.card),label=isAcre&&!data.intent&&data.proposed_intent?`voorstel: ${data.proposed_intent}`:(data.intent||data.decision_status||data.status);card.classList.toggle('has-result',!!data.card);card.innerHTML=`<div class="card-title">${esc(label)}</div><div class="card-main"></div><div class="card-detail"></div>`;card.querySelector('.card-main').textContent=s.main;card.querySelector('.card-detail').textContent=s.detail;
 const metrics=isAcre?[['Run',data.status],['Decision',data.decision_status],['Confidence',data.confidence==null?'—':Number(data.confidence).toFixed(3)]]:[['Status',data.status],['Model',data.model],['Latency',`${Math.round(data.latency_ms||0)} ms`]];
 const metricsRoot=lane.querySelector('[data-metrics]');metricsRoot.replaceChildren();metrics.forEach(([k,v])=>{const box=document.createElement('div'),label=document.createElement('span'),value=document.createElement('strong');box.className='metric';label.textContent=k;value.textContent=esc(v);box.append(label,value);metricsRoot.append(box)});lane.querySelector('[data-guards]').innerHTML=(data.guardrails||[]).map(x=>`<span class="guard"></span>`).join('');[...lane.querySelectorAll('.guard')].forEach((x,i)=>x.textContent=data.guardrails[i]);lane.querySelector('[data-raw]').textContent=JSON.stringify(data,null,2);}
function routeResult(data){if(data.intent)return data.intent;if(data.proposed_intent)return `${data.proposed_intent} voorgesteld; abstain`;return data.decision_status||'geen keuze';}
form.addEventListener('submit',async e=>{e.preventDefault();const text=input.value.trim();if(text.length<2)return;button.disabled=true;status.textContent='Directe LLM en beide ACRE-routes worden uitgevoerd…';try{const response=await fetch('/demos/shapeshift/compare',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text})});const body=await response.json();if(!response.ok)throw new Error(body?.error?.message||'Demo request failed');render(document.getElementById('direct-lane'),body.direct,false);render(document.getElementById('acre-lane'),body.acre,true);render(document.getElementById('embedding-lane'),body.acre_decision_only,true);status.textContent=`Direct: ${body.direct.intent||'geen keuze'} · ACRE + LLM: ${routeResult(body.acre)} · ACRE embedding-only: ${routeResult(body.acre_decision_only)}.`;}catch(error){status.textContent=`Fout: ${error.message}`;}finally{button.disabled=false;}});
</script></body></html>'''

