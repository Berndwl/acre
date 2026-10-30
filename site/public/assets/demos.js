/* Haillo interactive product demos. Each demo mounts into [data-demo="<slug>"]. */
(function () {
  "use strict";

  const h = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const shell = (title, right = "") => `
    <div class="demo">
      <div class="demo-bar"><span class="t">${title}</span>${right}</div>
      <div class="demo-body"></div>
    </div>`;
  const seg = (items, on) => `<div class="seg">${items.map((it, i) => `<button data-i="${i}" class="${i === on ? "on" : ""}">${it}</button>`).join("")}</div>`;
  const bindSeg = (root, fn) => root.querySelectorAll(".seg button").forEach((b) => b.addEventListener("click", () => {
    root.querySelectorAll(".seg button").forEach((x) => x.classList.toggle("on", x === b));
    fn(+b.dataset.i);
  }));

  /* ------------------------------------------------------------------ */
  /* Canvas — GenUI: files become working apps                           */
  /* ------------------------------------------------------------------ */
  const CANVAS = [
    {
      tab: "Photo of a work order",
      input: `<div class="paper">
        <div class="ph">WORK ORDER #2291</div>
        <div class="pl"><b>Customer</b> Jansen Bakery</div>
        <div class="pl"><b>Address</b> Molenstraat 14, Utrecht</div>
        <div class="pl"><b>Equipment</b> Oven — Rational 61</div>
        <div class="pl"><b>Issue</b> Door seal leaking</div>
        <div class="pl"><b>Technician</b> ____________</div>
        <div class="pl"><b>Signature</b> ____________</div>
      </div>`,
      steps: ["Read the photo — 6 fields, 2 left empty", "Recognised a field-service work order", "Picked components: form, photo upload, signature, status", "Bound fields to your customer list", "Checked every button has a real action"],
      app: `<div class="app"><div class="app-top"><b>Work orders</b><span class="st o">3 open</span></div>
        <div class="app-body">
          <div class="tabs"><span class="on">#2291 Jansen Bakery</span><span>#2290</span><span>#2288</span></div>
          <div class="row2"><div class="field"><label>Customer</label><div class="in">Jansen Bakery<svg viewBox="0 0 12 12" width="10" height="10" style="display:inline;vertical-align:middle;margin-left:4px" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M3 4.5l3 3 3-3"/></svg></div></div><div class="field"><label>Equipment</label><div class="in">Oven — Rational 61</div></div></div>
          <div class="field"><label>Issue</label><div class="in">Door seal leaking</div></div>
          <div class="row2"><div class="field"><label>Technician</label><div class="in">Select…<svg viewBox="0 0 12 12" width="10" height="10" style="display:inline;vertical-align:middle;margin-left:4px" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M3 4.5l3 3 3-3"/></svg></div></div><div class="field"><label>Status</label><div class="in"><span class="st o">In progress</span></div></div></div>
          <div class="row2"><div class="photo">Add photos</div><div class="photo">Customer signature</div></div>
          <div class="row2"><div class="abtn sec">Save draft</div><div class="abtn">Complete &amp; send report</div></div>
        </div></div>`,
    },
    {
      tab: "A spreadsheet",
      input: `<table class="sheet"><tr><th></th><th>Customer</th><th>City</th><th>Contract</th><th>Renewal</th></tr>
        <tr><td>1</td><td>Jansen Bakery</td><td>Utrecht</td><td>Gold</td><td>2026-11-30</td></tr>
        <tr><td>2</td><td>De Kaasboer</td><td>Gouda</td><td>Basic</td><td>2026-12-15</td></tr>
        <tr><td>3</td><td>Hotel Arena</td><td>Amsterdam</td><td>Gold</td><td>2027-01-04</td></tr>
        <tr><td>4</td><td>Bistro Noord</td><td>Zwolle</td><td>Silver</td><td>2026-11-12</td></tr>
        <tr><td>5</td><td>Café Oost</td><td>Utrecht</td><td>Basic</td><td>2027-02-20</td></tr></table>`,
      steps: ["Read 5 rows, 4 columns", "Typed columns: text, city, category, date", "Noticed renewals coming up — suggested a deadline view", "Picked components: KPIs, chart, sortable table", "Linked rows to a detail page"],
      app: `<div class="app"><div class="app-top"><b>Contracts</b><span class="st b">5 customers</span></div>
        <div class="app-body">
          <div class="kpis"><div class="kpi"><b>2</b><span>Renew in 30 days</span></div><div class="kpi"><b>2</b><span>Gold contracts</span></div><div class="kpi"><b>4</b><span>Cities</span></div></div>
          <div class="bars"><i style="height:90%"></i><i style="height:40%"></i><i style="height:60%"></i><i style="height:30%"></i><i style="height:75%"></i><i style="height:50%"></i></div>
          <table><tr><th>Customer</th><th>Contract</th><th>Renewal</th></tr>
            <tr><td>Bistro Noord</td><td>Silver</td><td><span class="st r">in 15 days</span></td></tr>
            <tr><td>Jansen Bakery</td><td>Gold</td><td><span class="st o">in 33 days</span></td></tr>
            <tr><td>De Kaasboer</td><td>Basic</td><td><span class="st g">Dec 15</span></td></tr></table>
        </div></div>`,
    },
    {
      tab: "One sentence",
      input: `<div class="bubble">I want to track which team member borrowed which equipment, and get a reminder when something is overdue.</div>`,
      steps: ["Understood: a loan register with due dates", "Asked nothing — every field was clear", "Picked components: list, status filter, reminder rule", "Created data model: item, person, due date", "Wired the overdue reminder to a real schedule"],
      app: `<div class="app"><div class="app-top"><b>Equipment loans</b><span class="abtn" style="padding:5px 10px">New loan</span></div>
        <div class="app-body">
          <div class="tabs"><span class="on">All</span><span>Out</span><span>Overdue</span><span>Returned</span></div>
          <div class="item"><div>Laser level<small>Sanne · due Oct 30</small></div><span class="st o">Out</span></div>
          <div class="item"><div>Thermal camera<small>Pieter · due Oct 24</small></div><span class="st r">Overdue · reminder sent</span></div>
          <div class="item"><div>Drill set<small>Ahmed · returned Oct 22</small></div><span class="st g">Returned</span></div>
          <div class="item"><div>Ladder 6m<small>Lisa · due Nov 4</small></div><span class="st o">Out</span></div>
        </div></div>`,
    },
  ];

  function mountCanvas(el) {
    const auto = el.dataset.autoplay !== undefined;
    el.innerHTML = shell("Haillo Canvas", `<span class="chip ok dot">Runs locally</span>`);
    const body = el.querySelector(".demo-body");
    body.innerHTML = `
      <p class="demo-hint">Pick what you already have. Canvas turns it into an app you can use and change.</p>
      <div class="drow" style="margin-bottom:16px">${seg(CANVAS.map((c) => c.tab), 0)}<button class="dbtn primary" data-go>Generate app</button></div>
      <div class="cv-grid">
        <div class="dpanel cv-input"><h6><span>Your input</span></h6><div data-in></div><div class="cv-log" data-log></div></div>
        <div class="dpanel cv-app"><h6><span>Generated app</span><span data-badge></span></h6><div data-app></div></div>
      </div>`;
    let cur = 0, run = 0, userTouched = false;
    const $ = (s) => body.querySelector(s);
    const reset = () => {
      run++;
      $("[data-in]").innerHTML = CANVAS[cur].input;
      $("[data-log]").innerHTML = "";
      $("[data-badge]").innerHTML = "";
      $("[data-app]").innerHTML = `<div class="cv-empty">Press “Generate app” to build it.</div>`;
    };
    const go = async () => {
      const id = ++run, sc = CANVAS[cur];
      $("[data-app]").innerHTML = `<div class="cv-empty"><div><div class="cv-log"><div><span class="spin"></span>Building…</div></div></div></div>`;
      $("[data-log]").innerHTML = "";
      for (const s of sc.steps) {
        const row = h(`<div><span class="spin"></span>${esc(s)}</div>`);
        $("[data-log]").appendChild(row);
        await sleep(520);
        if (id !== run) return;
        row.innerHTML = `<span class="done" aria-hidden="true"></span>${esc(s)}`;
      }
      const app = h(`<div class="fade-in">${sc.app}</div>`);
      $("[data-app]").innerHTML = ""; $("[data-app]").appendChild(app);
      $("[data-badge]").innerHTML = `<span class="chip ok">Ready to use and edit</span>`;
      if (auto && !userTouched) { await sleep(4200); if (id !== run || userTouched) return; cur = (cur + 1) % CANVAS.length; body.querySelectorAll(".seg button").forEach((b, i) => b.classList.toggle("on", i === cur)); reset(); await sleep(700); if (!userTouched) go(); }
    };
    bindSeg(body, (i) => { userTouched = true; cur = i; reset(); });
    $("[data-go]").addEventListener("click", () => { userTouched = true; go(); });
    reset();
    if (auto) onVisible(el, () => go());
  }

  /* ------------------------------------------------------------------ */
  /* Sight — text + geometry instead of selectors or screenshots          */
  /* ------------------------------------------------------------------ */
  // Positions in % of the stage: [x, y, w, h]
  const SIGHT_VERSIONS = [
    { name: "Original site", cls: "", ids: ["#name", "#email", "#zip"], layout: {
      title: [5, 6, 50, 12], lName: [5, 24, 30, 9], iName: [5, 34, 55, 13], lEmail: [5, 52, 30, 9], iEmail: [5, 62, 55, 13], lZip: [66, 52, 28, 9], iZip: [66, 62, 28, 13], btn: [5, 82, 30, 12] } },
    { name: "Redesign: side labels", cls: "v1", ids: [".f-a91", ".f-b07", ".f-c33"], layout: {
      title: [5, 6, 60, 12], lName: [5, 26, 24, 9], iName: [32, 24, 60, 13], lEmail: [5, 44, 24, 9], iEmail: [32, 42, 60, 13], lZip: [5, 62, 24, 9], iZip: [32, 60, 30, 13], btn: [62, 82, 30, 12] } },
    { name: "Redesign: new order", cls: "v2", ids: ["div>div:nth(3)", "[data-x=q2]", "—"], layout: {
      title: [38, 5, 58, 12], lEmail: [38, 22, 30, 9], iEmail: [38, 31, 58, 13], lName: [4, 22, 30, 9], iName: [4, 31, 30, 13], lZip: [38, 50, 30, 9], iZip: [38, 59, 30, 13], btn: [70, 82, 26, 12] } },
  ];
  const SIGHT_VALUES = { Name: "Noor van Dijk", Email: "noor@example.org", "Postal code": "3511 AB" };

  function mountSight(el) {
    el.innerHTML = shell("Haillo Sight: a checkout form", `<span class="chip">version <b data-vn style="margin-left:4px">1</b>/3</span>`);
    const body = el.querySelector(".demo-body");
    body.innerHTML = `
      <p class="demo-hint">A shop ships a redesign. Watch which scraper survives.</p>
      <div class="drow" style="margin-bottom:16px"><button class="dbtn primary" data-next>Ship a redesign →</button><button class="dbtn" data-reset>Reset</button><span class="dim" style="font-size:13px" data-vname></span></div>
      <div class="dcols">
        <div class="dpanel"><h6><span>Selector-based scraper</span><span data-a></span></h6><div class="st-stage" data-stage-a></div><div class="st-res" data-res-a></div></div>
        <div class="dpanel"><h6><span>Haillo Sight</span><span data-b></span></h6><div class="st-stage" data-stage-b><svg class="st-overlay" viewBox="0 0 100 100" preserveAspectRatio="none"></svg></div><div class="st-res" data-res-b></div></div>
      </div>`;
    const $ = (s) => body.querySelector(s);
    const elements = [
      ["title", "title", "Checkout"], ["lName", "label", "Full name"], ["iName", "input", SIGHT_VALUES.Name],
      ["lEmail", "label", "Email"], ["iEmail", "input", SIGHT_VALUES.Email], ["lZip", "label", "Postal code"], ["iZip", "input", SIGHT_VALUES["Postal code"]], ["btn", "btn", "Pay now"],
    ];
    const build = (stage) => elements.forEach(([k, type, text]) => stage.appendChild(h(`<div class="st-el ${type}" data-k="${k}">${esc(text)}</div>`)));
    build($("[data-stage-a]")); build($("[data-stage-b]"));
    let v = 0;
    const pairs = [["lName", "iName", "Name"], ["lEmail", "iEmail", "Email"], ["lZip", "iZip", "Postal code"]];
    const render = () => {
      const ver = SIGHT_VERSIONS[v];
      el.querySelector("[data-vn]").textContent = v + 1; $("[data-vname]").textContent = ver.name;
      ["a", "b"].forEach((side) => {
        const stage = $(`[data-stage-${side}]`);
        stage.className = "st-stage " + ver.cls;
        stage.querySelectorAll(".st-el").forEach((n) => {
          const [x, y, w, hh] = ver.layout[n.dataset.k];
          Object.assign(n.style, { left: x + "%", top: y + "%", width: w + "%", height: hh + "%" });
        });
      });
      // Selector side: only v0 selectors match
      const ok = v === 0;
      $("[data-a]").innerHTML = ok ? `<span class="chip ok">3/3</span>` : `<span class="chip bad">0/3 · broken</span>`;
      $("[data-res-a]").innerHTML = pairs.map(([, , name], i) => `<div><span>${name} <span class="st-sel">${esc(SIGHT_VERSIONS[0].ids[i])}</span></span>${ok ? `<span>${esc(SIGHT_VALUES[name])}</span>` : `<span style="color:var(--red)">not found</span>`}</div>`).join("");
      // Sight side: draw boxes + label→field links after the move animation
      const svg = $("[data-stage-b] svg");
      svg.innerHTML = "";
      $("[data-b]").innerHTML = `<span class="chip warn">reading…</span>`;
      $("[data-res-b]").innerHTML = pairs.map(([, , name]) => `<div><span>${name}</span><span class="dim">…</span></div>`).join("");
      setTimeout(() => {
        let s = "";
        pairs.forEach(([l, f]) => {
          const L = ver.layout[l], F = ver.layout[f];
          s += `<rect x="${L[0]}" y="${L[1]}" width="${L[2]}" height="${L[3]}" rx="1"/><rect x="${F[0]}" y="${F[1]}" width="${F[2]}" height="${F[3]}" rx="1"/>`;
          s += `<line x1="${L[0] + Math.min(L[2], 14)}" y1="${L[1] + L[3] / 2}" x2="${F[0] + 2}" y2="${F[1] + F[3] / 2}"/>`;
        });
        svg.innerHTML = s;
        $("[data-b]").innerHTML = `<span class="chip ok">3/3 · self-healed</span>`;
        $("[data-res-b]").innerHTML = pairs.map(([, , name]) => `<div class="fade-in"><span>${name}</span><span>${esc(SIGHT_VALUES[name])}</span></div>`).join("");
      }, 750);
    };
    $("[data-next]").addEventListener("click", () => { v = (v + 1) % SIGHT_VERSIONS.length; render(); });
    $("[data-reset]").addEventListener("click", () => { v = 0; render(); });
    render();
  }

  /* ------------------------------------------------------------------ */
  /* Firewall — Belnap four-valued evidence                               */
  /* ------------------------------------------------------------------ */
  const FW_SOURCES = [
    { name: "Terms & conditions (2025)", text: "Customers can cancel within 30 days for a full refund.", sup: 0.9, con: 0.05, on: true },
    { name: "Policy update (March 2026)", text: "From 1 March 2026 the refund window is 14 days.", sup: 0.05, con: 0.88, on: true },
    { name: "Company blog", text: "We love happy customers and great service!", sup: 0.05, con: 0.02, on: false },
  ];

  function mountFirewall(el) {
    el.innerHTML = shell("Haillo Firewall: a support assistant");
    const body = el.querySelector(".demo-body");
    body.innerHTML = `
      <p class="demo-hint">Question: <b style="color:var(--text)">“Can I cancel within 30 days and get a full refund?”</b> Switch sources on and off.</p>
      <div class="dcols">
        <div><div class="fw-sources" data-src></div></div>
        <div class="dpanel">
          <h6><span>Evidence map</span><span data-state></span></h6>
          <svg class="fw-diamond" viewBox="0 0 240 200" data-dia style="width:100%;max-height:220px"></svg>
          <div class="kv" style="margin-top:6px"><span class="k">Evidence for</span><div class="meter"><i data-tp style="background:var(--green)"></i></div><span class="mono" data-tpv></span><span class="k">Evidence against</span><div class="meter"><i data-tm style="background:var(--red)"></i></div><span class="mono" data-tmv></span></div>
        </div>
      </div>
      <div class="dcols" style="margin-top:14px"><div class="fw-out" data-rag></div><div class="fw-out" data-fw></div></div>`;
    const $ = (s) => body.querySelector(s);
    FW_SOURCES.forEach((s, i) => {
      const b = h(`<button class="fw-src ${s.on ? "" : "off"}"><span class="cb">✓</span><div><small>${esc(s.name)}</small><span>${esc(s.text)}</span></div></button>`);
      b.addEventListener("click", () => { s.on = !s.on; b.classList.toggle("off", !s.on); render(); });
      $("[data-src]").appendChild(b);
    });
    const render = () => {
      const on = FW_SOURCES.filter((s) => s.on);
      const tp = 1 - on.reduce((p, s) => p * (1 - s.sup), 1);
      const tm = 1 - on.reduce((p, s) => p * (1 - s.con), 1);
      $("[data-tp]").style.width = tp * 100 + "%"; $("[data-tm]").style.width = tm * 100 + "%";
      $("[data-tpv]").textContent = tp.toFixed(2); $("[data-tmv]").textContent = tm.toFixed(2);
      // Diamond: x = truth (tp - tm), y = knowledge (tp + tm - 1)
      const cx = 120, cy = 100, R = 80;
      const px = cx + (tp - tm) * R, py = cy - (tp + tm - 1) * R;
      let state, color;
      if (tp > 0.5 && tm > 0.5) { state = "Conflict"; color = "var(--amber)"; }
      else if (tp > 0.5) { state = "Supported"; color = "var(--green)"; }
      else if (tm > 0.5) { state = "Refuted"; color = "var(--red)"; }
      else { state = "Unknown"; color = "var(--blue)"; }
      $("[data-dia]").innerHTML = `
        <polygon points="${cx},${cy - R} ${cx + R},${cy} ${cx},${cy + R} ${cx - R},${cy}" fill="rgba(255,255,255,.02)" stroke="rgba(255,255,255,.15)"/>
        <line x1="${cx - R}" y1="${cy}" x2="${cx + R}" y2="${cy}" stroke="rgba(255,255,255,.06)"/><line x1="${cx}" y1="${cy - R}" x2="${cx}" y2="${cy + R}" stroke="rgba(255,255,255,.06)"/>
        <text x="${cx}" y="${cy - R - 6}" text-anchor="middle">CONFLICT</text><text x="${cx}" y="${cy + R + 14}" text-anchor="middle">UNKNOWN</text>
        <text x="${cx + R + 4}" y="${cy + 4}">TRUE</text><text x="${cx - R - 4}" y="${cy + 4}" text-anchor="end">FALSE</text>
        <circle cx="${px}" cy="${py}" r="14" fill="${color}" opacity=".18"><animate attributeName="r" values="10;18;10" dur="2s" repeatCount="indefinite"/></circle>
        <circle cx="${px}" cy="${py}" r="6" fill="${color}"/>`;
      $("[data-state]").innerHTML = `<span class="chip" style="color:${color};border-color:${color}">${state}</span>`;
      // Classic RAG collapses both axes into one score
      const net = tp - tm;
      const rag = $("[data-rag]"), fw = $("[data-fw]");
      if (net > 0.4) { rag.className = "fw-out good"; rag.innerHTML = `<div class="who"><span>Typical RAG assistant</span><span>score ${net.toFixed(2)}</span></div>Yes — you can cancel within 30 days for a full refund.`; }
      else if (net < -0.4) { rag.className = "fw-out good"; rag.innerHTML = `<div class="who"><span>Typical RAG assistant</span><span>score ${net.toFixed(2)}</span></div>No — the refund window is 14 days.`; }
      else { rag.className = "fw-out bad"; rag.innerHTML = `<div class="who"><span>Typical RAG assistant</span><span>score ${net.toFixed(2)}, reads as “no info”</span></div>“Yes, most shops offer a 30-day refund, so you should be fine.” <br><span class="dim" style="font-size:12px">The evidence cancelled out, so the model filled the gap from memory: confident, and wrong.</span>`; }
      const acts = {
        Supported: ["good", "Answer", "Yes — according to the terms you can cancel within 30 days for a full refund. [Terms 2025]"],
        Refuted: ["good", "Correct the premise", "No — since 1 March 2026 the refund window is 14 days, not 30. [Policy update]"],
        Conflict: ["warn", "Expose the conflict", "Your documents disagree: the 2025 terms say 30 days, the March 2026 update says 14 days. Routed to a colleague to confirm which applies."],
        Unknown: ["warn", "Abstain", "I can't find anything about refund windows in your documents, so I won't guess."],
      };
      const [cls, act, txt] = acts[state];
      fw.className = "fw-out " + cls;
      fw.innerHTML = `<div class="who"><span>Haillo Firewall</span><span class="chip info">${act}</span></div>${esc(txt)}`;
    };
    render();
  }

  /* ------------------------------------------------------------------ */
  /* Recall — learns from each correction, no retraining                  */
  /* ------------------------------------------------------------------ */
  const RC_INVOICES = [
    { sup: "Northwind Supplies", no: "NW-88120", lines: [["Invoice date", "12-10-2026"], ["Delivery date", "09-10-2026"], ["Subtotal", "€ 1,240.00"], ["Total incl. VAT", "€ 1,500.40"]],
      fields: { Date: { cands: ["09-10-2026", "12-10-2026"], right: 1, guess: 0 }, Total: { cands: ["€ 1,240.00", "€ 1,500.40"], right: 1, guess: 1 } } },
    { sup: "Contoso Office", no: "C-5531", lines: [["Date", "14-10-2026"], ["Amount due", "€ 389.95"]],
      fields: { Date: { cands: ["14-10-2026"], right: 0, guess: 0 }, Total: { cands: ["€ 389.95"], right: 0, guess: 0 } } },
    { sup: "Northwind Supplies", no: "NW-88177", lines: [["Invoice date", "19-10-2026"], ["Delivery date", "15-10-2026"], ["Subtotal", "€ 860.00"], ["Total incl. VAT", "€ 1,040.60"]],
      fields: { Date: { cands: ["15-10-2026", "19-10-2026"], right: 1, guess: 0 }, Total: { cands: ["€ 860.00", "€ 1,040.60"], right: 1, guess: 0 } } },
    { sup: "Northwind Supplies", no: "NW-88203", lines: [["Invoice date", "24-10-2026"], ["Delivery date", "21-10-2026"], ["Subtotal", "€ 2,015.00"], ["Total incl. VAT", "€ 2,438.15"]],
      fields: { Date: { cands: ["21-10-2026", "24-10-2026"], right: 1, guess: 0 }, Total: { cands: ["€ 2,015.00", "€ 2,438.15"], right: 1, guess: 0 } } },
  ];

  function mountRecall(el) {
    el.innerHTML = shell("Haillo Recall: an invoice inbox", `<span class="chip" data-count>invoice 1/4</span>`);
    const body = el.querySelector(".demo-body");
    body.innerHTML = `
      <p class="demo-hint">Fix a wrong field once. See what happens on the next invoice from the same supplier.</p>
      <div class="dcols">
        <div class="dpanel"><h6><span>Incoming invoice</span></h6><div data-doc></div></div>
        <div class="dpanel"><h6><span>Extracted</span><span data-st></span></h6><div data-fields></div>
          <div class="drow" style="margin-top:14px;justify-content:space-between"><span class="dim" style="font-size:13px" data-score></span><button class="dbtn primary" data-next>Next invoice →</button></div>
        </div>
      </div>
      <div class="rc-mem" data-mem></div>`;
    const $ = (s) => body.querySelector(s);
    let i = 0, memory = {}, firstTry = 0, total = 0, scored = new Set();
    const render = () => {
      const inv = RC_INVOICES[i];
      el.querySelector("[data-count]").textContent = `invoice ${i + 1}/${RC_INVOICES.length}`;
      $("[data-doc]").innerHTML = `<div class="rc-doc fade-in"><div class="hd"><div><b>${esc(inv.sup)}</b><div style="color:#777;font-size:12px">Invoice ${esc(inv.no)}</div></div><span style="font-weight:700">INVOICE</span></div>${inv.lines.map(([k, v]) => `<div class="ln"><span>${esc(k)}</span><span>${esc(v)}</span></div>`).join("")}</div>`;
      const f = $("[data-fields]"); f.innerHTML = "";
      let wrong = 0;
      Object.entries(inv.fields).forEach(([name, fd]) => {
        const key = inv.sup + "|" + name;
        const learned = memory[key] !== undefined && fd.cands.length > 1;
        const pick = fd.fixed ?? (learned ? fd.right : fd.guess);
        const isWrong = pick !== fd.right;
        if (isWrong) wrong++;
        const row = h(`<div class="rc-field ${isWrong ? "wrong" : ""}"><span class="k">${name === "Date" ? "Invoice date" : "Total"}</span><span class="v">${esc(fd.cands[pick])}</span><span>${isWrong ? `<button class="dbtn" data-fix>Fix</button>` : learned && fd.fixed === undefined ? `<span class="chip info">learned</span>` : fd.fixed !== undefined ? `<span class="chip ok">corrected</span>` : `<span class="chip ok">correct</span>`}</span></div>`);
        if (isWrong) {
          row.querySelector("[data-fix]").addEventListener("click", () => {
            if (row.querySelector(".rc-pick")) return;
            const pk = h(`<div class="rc-pick">${fd.cands.map((c, ci) => `<button class="dbtn" data-c="${ci}">${esc(c)}</button>`).join("")}</div>`);
            pk.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
              fd.fixed = +b.dataset.c;
              if (fd.fixed === fd.right) { memory[key] = fd.right; addMem(inv.sup, name); }
              render();
            }));
            row.appendChild(pk);
          });
        }
        f.appendChild(row);
      });
      if (!scored.has(i)) {
        scored.add(i);
        Object.entries(inv.fields).forEach(([name, fd]) => {
          total++;
          const learned = memory[inv.sup + "|" + name] !== undefined && fd.cands.length > 1;
          if ((learned ? fd.right : fd.guess) === fd.right) firstTry++;
        });
      }
      $("[data-st]").innerHTML = wrong ? `<span class="chip bad">${wrong} to fix</span>` : `<span class="chip ok">all correct</span>`;
      $("[data-score]").textContent = `Right first time: ${firstTry}/${total} fields`;
      $("[data-next]").textContent = i === RC_INVOICES.length - 1 ? "Start over" : "Next invoice →";
    };
    const addMem = (sup, name) => {
      $("[data-mem]").appendChild(h(`<div class="fade-in">Remembered: for <b>${esc(sup)}</b>, “${name === "Date" ? "invoice date" : "total"}” means ${name === "Date" ? "the <i>invoice</i> date, not the delivery date" : "the amount <i>incl.</i> VAT"}. Active immediately. Other suppliers are unchanged.</div>`));
    };
    $("[data-next]").addEventListener("click", () => {
      if (i === RC_INVOICES.length - 1) {
        i = 0; memory = {}; firstTry = 0; total = 0; scored = new Set(); $("[data-mem]").innerHTML = "";
        RC_INVOICES.forEach((inv) => Object.values(inv.fields).forEach((fd) => delete fd.fixed));
      } else i++;
      render();
    });
    render();
  }

  /* ------------------------------------------------------------------ */
  /* Ask — one targeted question instead of a guess                       */
  /* ------------------------------------------------------------------ */
  function mountAsk(el) {
    el.innerHTML = shell("Haillo Ask: a supplier's product page");
    const body = el.querySelector(".demo-body");
    const src = `Product: Field Recorder FR-240
Brand: Northwind Audio
Article no.: NW-FR-240
Price per piece: € 19.95
Price per box (6 pcs): € 119.70
Availability: in stock`;
    body.innerHTML = `
      <p class="demo-hint">Task: <b style="color:var(--text)">“Add this product to our catalogue.”</b> Compare a model that guesses with one that knows what it's unsure about.</p>
      <div class="dcols">
        <div class="dpanel"><h6><span>Source</span></h6><pre class="mono" style="margin:0;white-space:pre-wrap;color:var(--muted);line-height:1.7">${esc(src)}</pre>
          <div class="fw-out bad" style="margin-top:14px"><div class="who"><span>A model that always answers</span></div>Price: <b>€ 119.70</b> · Delivery: <b>2–3 days</b><br><span class="dim" style="font-size:12px">Picked the box price and invented a delivery time. Nobody notices until a customer does.</span></div>
        </div>
        <div class="dpanel"><h6><span>Haillo Ask</span><span data-st></span></h6><div data-fields></div><div data-q></div></div>
      </div>`;
    const $ = (s) => body.querySelector(s);
    const state = { price: null, delivery: null };
    const render = () => {
      const rows = [
        ["Product", "Field Recorder FR-240", "ok", "certain"],
        ["Brand", "Northwind Audio", "ok", "certain"],
        ["Article no.", "NW-FR-240", "ok", "certain"],
        ["Price", state.price ?? "€ 19.95 or € 119.70?", state.price ? "ok" : "warn", state.price ? "confirmed" : "2 candidates"],
        ["Delivery time", state.delivery ?? "not on the page", state.delivery ? "ok" : "bad", state.delivery ? "confirmed" : "missing"],
        ["Stock", "In stock", "ok", "certain"],
      ];
      $("[data-fields]").innerHTML = rows.map(([k, v, c, l]) => `<div class="ask-field"><span class="k">${k}</span><span>${esc(v)}</span><span class="chip ${c}">${l}</span></div>`).join("");
      const q = $("[data-q]");
      if (!state.price) {
        q.innerHTML = `<div class="ask-q fade-in"><p>Which price should go in the catalogue?</p><div class="drow"><button class="dbtn" data-a="€ 19.95 (per piece)">Per piece · € 19.95</button><button class="dbtn" data-a="€ 119.70 (box of 6)">Per box · € 119.70</button></div><div class="dim" style="font-size:12px;margin-top:10px">Asked because this answer changes the result the most. The four certain fields were not asked about.</div></div>`;
        q.querySelectorAll("[data-a]").forEach((b) => b.addEventListener("click", () => { state.price = b.dataset.a; render(); }));
      } else if (!state.delivery) {
        q.innerHTML = `<div class="ask-q fade-in"><p>The delivery time isn't on this page. What should I do?</p><div class="drow"><button class="dbtn" data-a="leave empty — flagged">Leave empty and flag it</button><button class="dbtn" data-a="2 working days (entered by you)">I'll fill it in: 2 days</button></div></div>`;
        q.querySelectorAll("[data-a]").forEach((b) => b.addEventListener("click", () => { state.delivery = b.dataset.a; render(); }));
      } else {
        q.innerHTML = `<div class="fw-out good fade-in"><div class="who"><span>Ready for the catalogue</span><span class="chip ok">0 guesses</span></div>6 fields · 4 read automatically · 2 confirmed by you · every value traceable to its source.</div><div style="margin-top:10px"><button class="dbtn" data-reset>Try again</button></div>`;
        q.querySelector("[data-reset]").addEventListener("click", () => { state.price = state.delivery = null; render(); });
      }
      const open = (!state.price) + (!state.delivery);
      $("[data-st]").innerHTML = open ? `<span class="chip warn">${open} open</span>` : `<span class="chip ok">complete</span>`;
    };
    render();
  }

  /* ------------------------------------------------------------------ */
  /* Sentinel — drift detection with a betting martingale                 */
  /* ------------------------------------------------------------------ */
  function mountSentinel(el) {
    el.innerHTML = shell("Haillo Sentinel: an incoming document stream");
    const body = el.querySelector(".demo-body");
    body.innerHTML = `
      <div class="sn-status"><div class="drow"><button class="dbtn primary" data-shift>Supplier changes template</button><button class="dbtn" data-slow>Slow drift</button><button class="dbtn" data-reset>Reset</button></div><span data-mode></span></div>
      <div class="dcols">
        <div><svg class="sn-chart" viewBox="0 0 400 220" preserveAspectRatio="none" data-chart></svg>
          <div class="kv" style="margin-top:12px"><span class="k">Evidence of change</span><div class="meter"><i data-ev style="background:var(--amber)"></i></div><span class="mono" data-evv></span><span class="k">Auto-approve threshold</span><div class="meter"><i data-th style="background:var(--blue)"></i></div><span class="mono" data-thv></span></div>
        </div>
        <div class="dpanel"><h6><span>Incoming documents</span><span class="mono" data-n></span></h6><div class="sn-feed" data-feed></div></div>
      </div>`;
    const $ = (s) => body.querySelector(s);
    const W = 400, H = 220, N = 80, ALARM = Math.log(100);
    let pts = [], logM = 0, mode = "none", t = 0, n = 0, drift = 0, timer = null, thr = 0.9;
    const reset = () => { pts = []; logM = 0; mode = "none"; drift = 0; n = 0; thr = 0.9; $("[data-feed]").innerHTML = ""; };
    const tick = () => {
      t++; n++;
      if (mode === "shift") drift = 1; else if (mode === "slow") drift = Math.min(1, drift + 0.012); else drift = 0;
      // Conformal p-value: uniform when nothing changed, skewed small under drift
      const u = Math.random();
      const p = drift > 0 ? Math.pow(u, 1 + 4 * drift) : u;
      const bet = 1 + 0.9 * (0.5 - p) * 2; // simple jumper-style bet against exchangeability
      logM = Math.max(0, logM + Math.log(Math.max(0.05, bet)));
      const alarm = logM > ALARM;
      thr = alarm ? Math.min(0.99, thr + 0.01) : Math.max(0.9, thr - 0.004);
      pts.push(Math.min(logM, ALARM * 1.6)); if (pts.length > N) pts.shift();
      const y = (v) => H - 14 - (v / (ALARM * 1.6)) * (H - 30);
      const path = pts.map((v, i) => `${(i / (N - 1)) * W},${y(v)}`).join(" ");
      $("[data-chart]").innerHTML = `
        <line x1="0" x2="${W}" y1="${y(ALARM)}" y2="${y(ALARM)}" stroke="rgba(255,107,107,.6)" stroke-dasharray="5 4" vector-effect="non-scaling-stroke"/>
        <text x="6" y="${y(ALARM) - 6}">Alarm at 100 : 1 evidence</text>
        <polyline points="${path}" fill="none" stroke="${alarm ? "var(--red)" : "var(--accent)"}" stroke-width="2" vector-effect="non-scaling-stroke"/>`;
      const odds = Math.exp(logM);
      $("[data-ev]").style.width = Math.min(100, (logM / (ALARM * 1.6)) * 100) + "%";
      $("[data-evv]").textContent = (odds < 1000 ? odds.toFixed(odds < 10 ? 1 : 0) : ">999") + " : 1";
      $("[data-th]").style.width = thr * 100 + "%"; $("[data-thv]").textContent = thr.toFixed(2);
      $("[data-mode]").innerHTML = alarm ? `<span class="chip bad dot">Review mode: auto-actions paused</span>` : `<span class="chip ok dot">Autopilot</span>`;
      $("[data-n]").textContent = `#${1000 + n}`;
      const conf = Math.max(0.4, 0.97 - drift * 0.35 - Math.random() * 0.06);
      const action = alarm ? (conf > thr ? "auto" : "to review") : (conf > thr ? "auto" : "to review");
      const row = h(`<div class="fade-in"><span class="mono">invoice #${1000 + n}</span><span class="dim mono">${conf.toFixed(2)}</span><span class="chip ${action === "auto" ? "ok" : "warn"}">${action}</span></div>`);
      const feed = $("[data-feed]"); feed.prepend(row); while (feed.children.length > 7) feed.lastChild.remove();
    };
    $("[data-shift]").addEventListener("click", () => { mode = "shift"; });
    $("[data-slow]").addEventListener("click", () => { mode = "slow"; });
    $("[data-reset]").addEventListener("click", reset);
    onVisible(el, () => { if (!timer) timer = setInterval(tick, 260); }, () => { clearInterval(timer); timer = null; });
    reset(); tick();
  }

  /* ------------------------------------------------------------------ */
  /* Gauge — uncertainty across nested embedding scales                   */
  /* ------------------------------------------------------------------ */
  const GG_INPUTS = [
    { tab: "Familiar invoice", bars: [0.92, 0.95, 0.96, 0.97, 0.97, 0.98], amb: 0.12, unf: 0.08, reg: 0, note: "Energy is high and stable at every scale: this looks like what it was trained on." },
    { tab: "Two plausible readings", bars: [0.9, 0.9, 0.88, 0.89, 0.9, 0.9], amb: 0.71, unf: 0.15, reg: 1, note: "The input is familiar, but the answer is genuinely ambiguous. A person should choose." },
    { tab: "Never-seen document", bars: [0.62, 0.48, 0.37, 0.3, 0.27, 0.25], amb: 0.3, unf: 0.86, reg: 2, note: "Energy drains away at finer scales: the model is outside what it knows." },
    { tab: "Manipulated text", bars: [0.95, 0.9, 0.4, 0.82, 0.22, 0.7], amb: 0.25, unf: 0.62, reg: 3, note: "An erratic signal across scales, which is typical of manipulated input." },
  ];
  const GG_REGIMES = [["Act automatically", "Confident and familiar", "var(--green)"], ["Ask a person", "Familiar but ambiguous", "var(--amber)"], ["Abstain", "Outside known territory", "var(--blue)"], ["Flag", "Looks manipulated", "var(--red)"]];

  function mountGauge(el) {
    el.innerHTML = shell("Haillo Gauge: reading uncertainty");
    const body = el.querySelector(".demo-body");
    body.innerHTML = `
      <div style="margin-bottom:16px">${seg(GG_INPUTS.map((g) => g.tab), 0)}</div>
      <div class="dcols">
        <div class="dpanel"><h6><span>Signal per embedding size</span></h6><div class="gg-bars" data-bars></div><p class="dim" style="font-size:13px;margin:12px 0 0" data-note></p></div>
        <div class="dpanel"><h6><span>Readout</span></h6>
          <div class="kv"><span class="k">Ambiguity</span><div class="meter"><i data-amb style="background:var(--amber)"></i></div><span class="mono" data-ambv></span><span class="k">Unfamiliarity</span><div class="meter"><i data-unf style="background:var(--blue)"></i></div><span class="mono" data-unfv></span></div>
          <div class="gg-regimes" data-reg></div>
        </div>
      </div>`;
    const $ = (s) => body.querySelector(s);
    const dims = [128, 256, 384, 512, 640, 768];
    $("[data-bars]").innerHTML = dims.map((d) => `<div class="gg-bar"><i style="height:10%"></i><span>${d}</span></div>`).join("");
    $("[data-reg]").innerHTML = GG_REGIMES.map(([t, s, c]) => `<div class="gg-reg" style="--rc:${c}"><b>${t}</b>${s}</div>`).join("");
    const show = (k) => {
      const g = GG_INPUTS[k];
      body.querySelectorAll(".gg-bar i").forEach((b, i) => { b.style.height = g.bars[i] * 100 + "%"; b.style.background = g.reg === 3 ? "var(--red)" : ""; });
      $("[data-amb]").style.width = g.amb * 100 + "%"; $("[data-ambv]").textContent = g.amb.toFixed(2);
      $("[data-unf]").style.width = g.unf * 100 + "%"; $("[data-unfv]").textContent = g.unf.toFixed(2);
      $("[data-note]").textContent = g.note;
      body.querySelectorAll(".gg-reg").forEach((r, i) => r.classList.toggle("on", i === g.reg));
    };
    bindSeg(body, show);
    setTimeout(() => show(0), 60);
  }

  /* ------------------------------------------------------------------ */
  /* Route — score every tool call in one pass                            */
  /* ------------------------------------------------------------------ */
  const RT_TOOLS = ["create_invoice", "send_reminder", "refund_order", "cancel_order", "update_address", "lookup_order", "track_shipment", "open_ticket",
    "close_ticket", "escalate_ticket", "add_note", "schedule_call", "create_customer", "merge_customers", "export_csv", "render_barchart",
    "render_table", "plain_text", "search_docs", "summarize_doc", "translate_text", "book_meeting", "reset_password", "lock_account",
    "change_plan", "apply_discount", "issue_credit", "check_stock", "reorder_stock", "notify_team", "create_task", "ask_clarification"];
  const RT_REQ = [
    { q: "Where is my package? Order 4471.", top: [["track_shipment", 0.86], ["lookup_order", 0.11], ["open_ticket", 0.02]] },
    { q: "Show revenue per month as a chart.", top: [["render_barchart", 0.81], ["render_table", 0.14], ["export_csv", 0.03]] },
    { q: "I was charged twice, I want my money back.", top: [["refund_order", 0.74], ["issue_credit", 0.17], ["escalate_ticket", 0.06]] },
  ];

  function mountRoute(el) {
    el.innerHTML = shell("Haillo Route: 32 possible actions");
    const body = el.querySelector(".demo-body");
    body.innerHTML = `
      <div class="drow" style="margin-bottom:14px">${seg(RT_REQ.map((r, i) => `Request ${i + 1}`), 0)}<button class="dbtn primary" data-go>Route it</button><button class="dbtn" data-shuffle>Shuffle tool order</button></div>
      <div class="bubble" style="margin:0 0 14px;max-width:100%" data-q></div>
      <div class="dcols">
        <div class="dpanel"><h6><span>Available tools</span><span class="mono">32</span></h6><div class="rt-tools" data-tools></div></div>
        <div class="dpanel"><h6><span>Time to a decision</span></h6>
          <div class="rt-race">
            <div class="rt-lane"><div class="top"><span>One call per tool</span><span class="mono" data-t1>—</span></div><div class="meter"><i data-b1 style="background:var(--dim);width:0"></i></div></div>
            <div class="rt-lane"><div class="top"><span>Haillo Route, one pass</span><span class="mono" data-t2>—</span></div><div class="meter"><i data-b2 style="background:var(--accent);width:0"></i></div></div>
          </div>
          <div class="rt-top3" data-top></div>
        </div>
      </div>`;
    const $ = (s) => body.querySelector(s);
    let req = 0, order = RT_TOOLS.slice(), run = 0;
    const drawTools = () => { $("[data-tools]").innerHTML = order.map((t) => `<div class="rt-tool" data-t="${t}">${t}</div>`).join(""); };
    const prep = () => { run++; $("[data-q]").textContent = "“" + RT_REQ[req].q + "”"; drawTools(); $("[data-t1]").textContent = "—"; $("[data-t2]").textContent = "—"; $("[data-b1]").style.width = "0"; $("[data-b2]").style.width = "0"; $("[data-top]").innerHTML = ""; };
    const go = async () => {
      prep(); const id = run;
      const r = RT_REQ[req];
      // One pass: all branches scored together
      $("[data-b2]").style.transition = "width .25s ease"; $("[data-b2]").style.width = "1.5%";
      body.querySelectorAll(".rt-tool").forEach((t) => t.classList.add("lit"));
      await sleep(260); if (id !== run) return;
      $("[data-t2]").textContent = "68 ms";
      body.querySelector(`.rt-tool[data-t="${r.top[0][0]}"]`).classList.add("win");
      $("[data-top]").innerHTML = r.top.map(([n, p]) => `<div class="fade-in"><span class="mono">${n}</span><div class="meter"><i style="width:${p * 100}%;background:${n === r.top[0][0] ? "var(--green)" : "var(--dim)"}"></i></div><span class="mono">${Math.round(p * 100)}%</span></div>`).join("");
      // Sequential baseline: one tool at a time (time-lapse)
      $("[data-b1]").style.transition = "none";
      const tools = [...body.querySelectorAll(".rt-tool")];
      for (let k = 0; k < tools.length; k++) {
        tools[k].classList.add("scan"); await sleep(70); if (id !== run) return; tools[k].classList.remove("scan");
        $("[data-b1]").style.width = ((k + 1) / tools.length) * 100 + "%";
        $("[data-t1]").textContent = Math.round(((k + 1) / tools.length) * 4508) + " ms";
      }
      $("[data-t1]").textContent = "4,508 ms, 6.5× slower";
    };
    bindSeg(body, (i) => { req = i; prep(); });
    $("[data-go]").addEventListener("click", go);
    $("[data-shuffle]").addEventListener("click", () => { order = order.map((v) => [Math.random(), v]).sort((a, b) => a[0] - b[0]).map((x) => x[1]); prep(); $("[data-top]").innerHTML = `<div class="dim" style="font-size:13px">Order shuffled. Route it again — the choice stays the same, because each tool is scored on its own name, not its position.</div>`; });
    prep();
  }

  /* ------------------------------------------------------------------ */
  function onVisible(el, enter, leave) {
    if (!("IntersectionObserver" in window)) { enter(); return; }
    let started = false;
    new IntersectionObserver((es) => es.forEach((e) => {
      if (e.isIntersecting) { if (!started || leave) enter(); started = true; }
      else if (leave) leave();
    }), { threshold: 0.25 }).observe(el);
  }

  const DEMOS = { canvas: mountCanvas, sight: mountSight, firewall: mountFirewall, recall: mountRecall, ask: mountAsk, sentinel: mountSentinel, gauge: mountGauge, route: mountRoute };
  document.querySelectorAll("[data-demo]").forEach((el) => {
    const fn = DEMOS[el.dataset.demo];
    try { if (fn) fn(el); } catch (err) { console.error("demo " + el.dataset.demo, err); }
  });
})();
