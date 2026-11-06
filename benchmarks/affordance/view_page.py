"""The inspection page: every screen as the model saw it, every action, every capability."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

PAGE = r"""<!doctype html>
<html lang="nl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Affordance inspectie</title>
<style>
:root{--bg:#f7f7f5;--panel:#fff;--ink:#1d1d1b;--muted:#6b6b66;--line:#e1e0da;--good:#1a7f4b;--bad:#b3261e;--warn:#9a6700;--accent:#2f5fb3}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#171716;--panel:#20201e;--ink:#ecebe6;--muted:#a3a29b;--line:#3a3935;--good:#5cc98f;--bad:#f2857c;--warn:#dcb04e;--accent:#8db1ee}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 system-ui,"Segoe UI",sans-serif}
header{padding:16px;border-bottom:1px solid var(--line);background:var(--panel)}h1{font-size:18px;margin:0 0 8px}
.stats{display:flex;flex-wrap:wrap;gap:6px 22px;color:var(--muted)}.stats b{color:var(--ink);font-size:16px;margin-right:4px}
nav{display:flex;gap:4px;padding:8px 16px;border-bottom:1px solid var(--line);background:var(--panel);position:sticky;top:0;z-index:5}
nav button{border:1px solid transparent;background:none;color:var(--muted);font:inherit;padding:6px 12px;border-radius:6px;cursor:pointer}
nav button[aria-selected=true]{color:var(--ink);border-color:var(--line);background:var(--bg);font-weight:600}
main{padding:16px}.split{display:grid;grid-template-columns:280px minmax(0,1fr);gap:16px;align-items:start}
.list{max-height:calc(100vh - 170px);overflow:auto;border:1px solid var(--line);border-radius:8px;background:var(--panel);position:sticky;top:60px}
.list button{display:block;width:100%;text-align:left;border:0;border-bottom:1px solid var(--line);background:none;color:inherit;font:inherit;padding:8px 10px;cursor:pointer}
.list button[aria-current=true]{background:var(--bg);box-shadow:inset 3px 0 var(--accent)}.list small{display:block;color:var(--muted);overflow-wrap:anywhere}
.legend{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px}.legend label{display:inline-flex;align-items:center;gap:5px;padding:2px 8px;border:1px solid var(--line);border-radius:999px;background:var(--panel);cursor:pointer;font-size:12px}
.swatch{width:10px;height:10px;border-radius:2px;display:inline-block}
.stage{position:relative;display:inline-block;max-width:100%;border:1px solid var(--line);background:#fff;line-height:0}.stage img{max-width:100%;display:block}.stage svg{position:absolute;inset:0;width:100%;height:100%}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin:0 0 12px}
.card{border:1px solid var(--line);border-radius:8px;background:var(--panel);padding:12px;margin-bottom:12px;overflow-wrap:anywhere}.card h3{margin:0 0 6px;font-size:14px}
.tag{display:inline-block;padding:1px 7px;border-radius:999px;font-size:12px;border:1px solid var(--line);margin-right:4px}.good{color:var(--good)}.bad{color:var(--bad)}.warn{color:var(--warn)}.muted{color:var(--muted)}
code{font:12px ui-monospace,Consolas,monospace}ul{margin:4px 0;padding-left:18px}#tip{position:fixed;pointer-events:none;background:#111;color:#fff;padding:3px 7px;border-radius:4px;font-size:12px;display:none;z-index:9;max-width:320px}
.pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}
@media (max-width:760px){.split{grid-template-columns:minmax(0,1fr)}.list{position:static;max-height:240px}}
</style></head><body>
<header><h1 id="h"></h1><div class="stats" id="stats"></div></header>
<nav role="tablist" id="tabs"></nav><main id="main"></main><div id="tip"></div>
<script id="data" type="application/json">__DATA__</script>
<script>
const {run,records}=JSON.parse(document.getElementById('data').textContent);
const COLORS={title:'#7b2cbf',nav_link:'#0077b6',link:'#00a6c7',cell_link:'#00b894',button:'#e8590c',label:'#c2255c',value:'#5c940d',header:'#845ef7',cell:'#868e96',input_value:'#f59f00',alert:'#e03131',text:'#adb5bd',input:'#f59f00',select:'#fab005',none:'#ced4da'};
const NAMES={title:'titel',nav_link:'navigatie',link:'link',cell_link:'link in tabel',button:'knop',label:'veldnaam',value:'waarde',header:'kolomkop',cell:'cel',input_value:'tekst in veld',alert:'melding',text:'tekst'};
const off=new Set();const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const screens=records.filter(r=>r.kind==='screen');const actions=records.filter(r=>r.kind!=='screen');
const writes=run.replays||[];const verified=writes.filter(r=>r.reported&&r.actual).length;const falseS=writes.filter(r=>r.reported&&!r.actual).length;
document.getElementById('h').textContent='Wat het model zag en deed: '+run.app;
const stat=(n,l)=>`<span><b>${n}</b>${l}</span>`;
document.getElementById('stats').innerHTML=stat(screens.length,'schermen gezien')+stat(run.pages,'gebruikt')+stat(run.experiments,'proefacties')+stat((run.induced||[]).length,'capabilities')+stat(verified+' / '+writes.length,'geverifieerd herhaald')+stat(falseS,'valse successen')+stat((run.crawl_mutations||[]).length,'klikken die iets wijzigden tijdens het rondkijken')+(run.error?`<span class="bad">Afgebroken: ${esc(run.error)}</span>`:'');
const overlay=(r,tip=true)=>{const parts=[];(r.boxes||[]).filter(b=>b.role!=='none'&&!off.has(b.role)).forEach(b=>parts.push(`<rect x="${b.x}" y="${b.y}" width="${b.w}" height="${b.h}" fill="none" stroke="${COLORS[b.role]}" stroke-width="2" stroke-dasharray="5 3"/>`));
(r.segments||[]).filter(s=>!off.has(s.role)).forEach(s=>parts.push(`<rect data-t="${esc(NAMES[s.role]||s.role)}: ${esc(s.text)}" x="${s.x-1}" y="${s.y-1}" width="${s.w+2}" height="${s.h+2}" fill="${COLORS[s.role]}" fill-opacity=".18" stroke="${COLORS[s.role]}" stroke-width="1.5"/>`));
if(r.click)parts.push(`<circle cx="${r.click.x}" cy="${r.click.y}" r="14" fill="none" stroke="#e03131" stroke-width="3"/>`);return parts.join('');};
function draw(host,r){const st=document.createElement('div');st.className='stage';const img=new Image();img.alt='Screenshot van '+r.url;img.src=r.image;const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
img.onload=()=>{svg.setAttribute('viewBox',`0 0 ${img.naturalWidth} ${img.naturalHeight}`);svg.innerHTML=overlay(r);};st.append(img,svg);st.redraw=()=>{svg.innerHTML=overlay(r)};host.append(st);return st;}
const tip=document.getElementById('tip');document.addEventListener('mousemove',e=>{const t=e.target.dataset&&e.target.dataset.t;tip.style.display=t?'block':'none';if(t){tip.textContent=t;tip.style.left=Math.min(e.clientX+12,innerWidth-330)+'px';tip.style.top=e.clientY+12+'px';}});
const main=document.getElementById('main');
const TABS={'Capabilities':capsTab,'Schermen':screensTab,'Proefacties':actionsTab};
const nav=document.getElementById('tabs');Object.keys(TABS).forEach((n,i)=>{const b=document.createElement('button');b.textContent=n;b.setAttribute('role','tab');b.onclick=()=>select(n);nav.append(b);});
function select(n){[...nav.children].forEach(b=>b.setAttribute('aria-selected',b.textContent===n));main.innerHTML='';TABS[n]();}
function legend(host,redraw){const roles=Object.keys(NAMES);const l=document.createElement('div');l.className='legend';roles.forEach(k=>{const lab=document.createElement('label');const c=document.createElement('input');c.type='checkbox';c.checked=!off.has(k);c.onchange=()=>{c.checked?off.delete(k):off.add(k);redraw();};lab.append(c);lab.insertAdjacentHTML('beforeend',`<span class="swatch" style="background:${COLORS[k]}"></span>${NAMES[k]}`);l.append(lab);});host.append(l);}
function screensTab(){const w=document.createElement('div');w.className='split';const list=document.createElement('div');list.className='list';const right=document.createElement('div');w.append(list,right);main.append(w);
if(!screens.length){right.textContent='Nog geen schermen.';return;}
screens.forEach((r,i)=>{const b=document.createElement('button');b.innerHTML=`${esc(r.title||'(geen titel)')}<small>${esc(r.url)}</small>${r.alerts.length?'<small class="warn">bevat tekst gelezen als melding</small>':''}`;b.onclick=()=>show(i,b);list.append(b);});
function show(i,btn){[...list.children].forEach(x=>x.removeAttribute('aria-current'));btn.setAttribute('aria-current','true');const r=screens[i];right.innerHTML='';let st;legend(right,()=>st.redraw());
const f=document.createElement('div');f.className='facts';const li=a=>a.length?'<ul>'+a.map(x=>`<li>${esc(x)}</li>`).join('')+'</ul>':'<span class="muted">geen</span>';
f.innerHTML=`<div class="card"><h3>Knoppen</h3>${li(r.buttons)}</div><div class="card"><h3>Invoervelden</h3>${li(r.controls.map(c=>`${c.label||'(geen naam)'} [${c.kind}]`))}</div><div class="card"><h3>Meldingen</h3>${li(r.alerts)}</div>`;right.append(f);st=draw(right,r);}
show(0,list.children[0]);}
function actionsTab(){if(!actions.length){main.textContent='Geen proefacties uitgevoerd.';return;}
const groups=[];actions.forEach(a=>{if(a.kind==='filled'){groups.push({filled:a});}else{const g=groups[groups.length-1];if(g&&!g.result&&g.filled)g.result=a;else groups.push({result:a});}});
const f=document.createElement('p');f.className='muted';f.textContent='Links het ingevulde scherm met de rode cirkel op de knop die wordt ingedrukt, rechts het resultaat met wat er in de database veranderde.';main.append(f);
groups.forEach(g=>{const r=g.result||{};const c=document.createElement('div');c.className='card';const ch=r.changed||{};const n=Object.keys(ch);
c.innerHTML=`<h3>${esc(r.stage==='replay'?'Herhaling':'Proef')}: ${esc(r.action||(g.filled&&g.filled.click.text)||'')}</h3><div>${r.kind==='failed'?`<span class="bad">Mislukt: ${esc(r.error)}</span>`:n.length?`<span class="good">Database gewijzigd:</span> ${n.map(t=>esc(t)+' ('+(ch[t]>0?'+':'')+ch[t]+')').join(', ')}`:'<span class="warn">Database niet gewijzigd</span>'}</div><div class="muted"><code>${esc(JSON.stringify(r.values||{}))}</code></div>`;
const p=document.createElement('div');p.className='pair';if(g.filled)draw(p,g.filled);if(g.result)draw(p,g.result);c.append(p);main.append(c);});}
function capsTab(){const caps=run.induced||[];if(!caps.length){const p=document.createElement('p');p.textContent=run.experiments?'Nog geen capabilities afgeleid.':'Nog geen capabilities: de verkenning loopt of heeft geen acties gevonden. Kijk bij Schermen wat er herkend is.';main.append(p);}
const rep=Object.fromEntries(writes.map(r=>[r.id,r]));caps.forEach(c=>{const m=c.metadata?.affordance||{};const r=rep[c.id];const verdict=!r?'':!r.attempted?`<span class="tag warn">niet herhaald: ${esc(r.reason)}</span>`:r.reported&&r.actual?'<span class="tag good">geverifieerd: melding en database kloppen</span>':r.reported?'<span class="tag bad">VALS SUCCES: gemeld maar niet in database</span>':r.actual?'<span class="tag warn">wel gebeurd, maar eigen controle zag het niet</span>':'<span class="tag warn">niet gelukt, en dat meldde het ook</span>';
const props=Object.entries(c.argument_schema?.properties||{});const card=document.createElement('div');card.className='card';
card.innerHTML=`<h3>${esc(c.id)}</h3><div><span class="tag">${c.side_effect==='SIDE_EFFECT'?'schrijft':'leest'}</span><span class="tag">risico ${esc(c.risk)}</span>${verdict}</div><p class="muted" style="margin:6px 0">${esc(c.description||'')}</p>${props.length?'<b>Invoer:</b> '+props.map(([k,v])=>`<code>${esc(k)}</code> <span class="muted">${esc(v.type||'')}</span>`).join(', '):''}${(c.expected_effects||[]).length?'<br><b>Verwacht effect:</b> <code>'+esc(JSON.stringify(c.expected_effects))+'</code>':''}${(m.unverified_arguments||[]).length?'<br><b class="warn">Niet bewezen, dus nooit ingevuld:</b> '+m.unverified_arguments.map(esc).join(', '):''}`;main.append(card);});}
select('Capabilities');
</script></body></html>
"""


def write_view(path: Path, run: Dict[str, Any], records: List[Dict[str, Any]]) -> None:
    payload = json.dumps({"run": run, "records": records}, ensure_ascii=False, default=str).replace("</", "<\\/")
    path.write_text(PAGE.replace("__DATA__", payload), encoding="utf-8")
