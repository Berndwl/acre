"""Compact browser playground for the ACRE public decision API."""

PUBLIC_API_PLAYGROUND_HTML = r"""<!doctype html>
<html><head><meta charset="utf-8"><title>ACRE API Playground</title>
<style>body{font:15px system-ui;max-width:1050px;margin:30px auto;padding:0 18px;background:#10131a;color:#e8edf5}
textarea,input,button,select{font:inherit;border-radius:7px;border:1px solid #3b4658;background:#181e29;color:#eef;padding:9px}
textarea{width:100%;min-height:130px;box-sizing:border-box}button{cursor:pointer;background:#5b7cfa}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}
.card{background:#171c26;padding:18px;border-radius:12px}pre{white-space:pre-wrap;color:#bde5c8}@media(max-width:700px){.grid{grid-template-columns:1fr}}</style></head>
<body><h1>ACRE NEXT</h1><p>Give ACRE a goal, state and options. It chooses the next justified step.</p>
<div class="card"><label>Preset <select id="preset"><option>Order</option><option>Heating</option><option>Reminder</option><option>Package</option><option>Conflict</option><option>Model routing</option><option>Attention</option></select></label>
<p><input id="goal" style="width:97%" value="Fulfill order 1842"></p><div class="grid"><div><b>State JSON</b><textarea id="state"></textarea></div><div><b>Candidate JSON</b><textarea id="options"></textarea></div></div><p><button id="run">Choose next</button></p></div>
<div class="card"><b>NEXT · MODE · WHY · MODEL REQUIRED? · MISSING INFORMATION · EVIDENCE USED</b><pre id="out">Ready.</pre></div>
<script>const demos={Order:{goal:'Fulfill order 1842',state:[{key:'payment',value:'paid',status:'VERIFIED'},{key:'inventory',value:null,status:'UNKNOWN'}],options:[{id:'ship_order',type:'ACTION',metadata:{requires:['payment','inventory']}},{id:'check_inventory',type:'OBSERVE',metadata:{resolves:['inventory'],authoritative:true}},{id:'ask_model',type:'MODEL'}]},Heating:{goal:'Keep the house comfortable',state:[{key:'boiler_state',value:null,status:'UNKNOWN'}],options:[{id:'read_boiler_state',type:'OBSERVE',metadata:{resolves:['boiler_state']}},{id:'ask_model',type:'MODEL'}]},Reminder:{goal:'Put bin outside',state:[{key:'goal_satisfied',value:true,status:'VERIFIED'}],options:[{id:'no_action',type:'NO_ACTION'}]}};
function load(){let d=demos[preset.value]||demos.Order;goal.value=d.goal;state.value=JSON.stringify(d.state,null,2);options.value=JSON.stringify(d.options,null,2)}preset.onchange=load;load();run.onclick=async()=>{out.textContent='Deciding…';try{let r=await fetch('/v1/next',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({goal:goal.value,state:JSON.parse(state.value),options:JSON.parse(options.value)})});out.textContent=JSON.stringify(await r.json(),null,2)}catch(e){out.textContent=e}};</script></body></html>"""
