"""Haillo site content. Each product maps to an ACRE adapter (or GenUI).

Numbers quoted here come from internal research tracks; keep LAB_NOTE on every
page that shows them.
"""

LAB_NOTE = (
    "Lab results from Haillo's internal research tracks (October 2026), measured on small test sets. "
    "They are not independent benchmarks, and results on your data will differ. We are happy to measure them with you in a pilot."
)

CONTACT = "mailto:hello@haillo.com"

# Stroke icons, 24x24
ICONS = {
    "canvas": '<rect x="3" y="3" width="8" height="8" rx="2"/><rect x="13" y="3" width="8" height="5" rx="2"/><rect x="13" y="10" width="8" height="11" rx="2"/><rect x="3" y="13" width="8" height="8" rx="2"/>',
    "sight": '<path d="M3 8V5a2 2 0 0 1 2-2h3M16 3h3a2 2 0 0 1 2 2v3M21 16v3a2 2 0 0 1-2 2h-3M8 21H5a2 2 0 0 1-2-2v-3"/><rect x="7" y="8" width="4" height="3" rx=".5"/><rect x="7" y="13" width="10" height="3" rx=".5"/><path d="M11 9.5h3"/>',
    "firewall": '<path d="M12 3l8 3v6c0 4.5-3.4 8.2-8 9-4.6-.8-8-4.5-8-9V6l8-3z"/><path d="M12 8l3.5 3.5L12 15l-3.5-3.5z"/>',
    "recall": '<path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/><circle cx="12" cy="12" r="2.2"/>',
    "ask": '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/><path d="M10.2 9.5a2 2 0 1 1 2.6 1.9c-.5.2-.8.6-.8 1.1v.5"/><circle cx="12" cy="15.6" r=".6" fill="currentColor"/>',
    "sentinel": '<path d="M3 12h4l2.5-6 4 12 2.5-6H21"/>',
    "gauge": '<path d="M4.5 17a8.5 8.5 0 1 1 15 0"/><path d="M12 13l4-4"/><circle cx="12" cy="13" r="1.4"/>',
    "route": '<circle cx="5" cy="12" r="2"/><path d="M7 12h4M11 12c3 0 3-6 6-6h2M11 12h8M11 12c3 0 3 6 6 6h2"/>',
}

PRODUCTS = [
    {
        "slug": "sight",
        "name": "Sight",
        "tier": "flagship",
        "adapter": "Visual adapter · H5 text + geometry",
        "kicker": "Web & document agents",
        "tagline": "Web agents that read structure, not pixels.",
        "summary": "Self-healing scrapers and browser agents. Sight reads text plus position, so a redesign doesn't break your automation.",
        "title": "Scrapers and browser agents that survive redesigns.",
        "lead": "Sight reads a page the way a person does: which label sits next to which field. No brittle CSS selectors, no expensive screenshots. Sites change; your automations keep working.",
        "problem": [
            "CSS selectors break with every redesign",
            "Screenshot-based agents cost cents per step and seconds per action",
            "In our own tests, adding pixel crops made results worse, not better",
            "Failures are silent: you notice when the data is already wrong",
        ],
        "solution": [
            "Pairs labels and fields by distance and alignment",
            "Scores elements in under 0.1 ms each on an ordinary CPU",
            "No GPU, no vision model, no bill per screenshot",
            "Flags low-confidence matches instead of returning garbage",
        ],
        "steps": [
            ("Capture", "Collect text and bounding boxes from the DOM, a PDF or OCR. That's all the input Sight needs."),
            ("Relate", "Build a map of the layout: what is above, beside or aligned with what. Class names and IDs don't matter."),
            ("Extract & act", "Map elements to your schema with a calibrated confidence score, then fill, click or extract."),
        ],
        "uses": [
            ("Price & product monitoring", "Track competitors' prices and stock across hundreds of shops, without fixing selectors every week."),
            ("Form-filling agents", "Let agents complete portals and supplier forms reliably, even after the portal changes."),
            ("Listings & leads", "Pull structured data from real-estate, job or marketplace listings with very different layouts."),
            ("Documents & PDFs", "The same idea works on invoices and forms: text plus position, not pixels."),
        ],
        "stats": [("+35 pp", "accuracy on redesigned pages vs. DOM rules (31% → 67%)"), ("<0.1 ms", "scoring per element on CPU, excluding page load"), ("0", "screenshots or vision calls needed")],
        "code": '''from haillo import Sight

schema = {"name": "text", "email": "email", "postal_code": "postal_code"}

page = Sight.open("https://shop.example.com/checkout")
result = page.extract(schema)

result["email"].value       # 'noor@example.org'
result["email"].confidence  # 0.97, below your threshold it asks instead''',
        "faq": [
            ("How is this different from Playwright or Selenium selectors?", "Selectors point at a specific element in the HTML structure. When the structure changes, they point at nothing. Sight finds the element by what it says and where it sits relative to its label, which survives most redesigns."),
            ("Do you use screenshots at all?", "No. In our experiments, adding pixel crops lowered reliability. Text and geometry did the work at a fraction of the cost."),
            ("Does it get around logins or bot protection?", "No. Sight works on pages you are allowed to access, and it does not bypass CAPTCHAs or other protections."),
            ("Does it work on PDFs and scanned documents?", "Yes, as long as there is text with positions. That can come from the PDF itself or from an OCR step."),
        ],
    },
    {
        "slug": "firewall",
        "name": "Firewall",
        "tier": "flagship",
        "adapter": "Reconciliation adapter · Belnap four-valued logic",
        "kicker": "Trustworthy answers",
        "tagline": "Knows when your sources disagree.",
        "summary": "A hallucination firewall for RAG. It tells 'we don't know' apart from 'our documents contradict each other' and responds to each differently.",
        "title": "A hallucination firewall for answers that have to be right.",
        "lead": "Most AI systems squash all evidence into one score. When two documents contradict each other, the evidence cancels out, and the model fills the gap with a confident guess. Firewall keeps evidence for and against apart, so it knows the difference.",
        "problem": [
            "Contradicting sources cancel out to “no information”",
            "The model then answers from memory, confidently",
            "Nobody can show why an answer was safe or unsafe",
            "Compliance can't sign off on a black box",
        ],
        "solution": [
            "Four outcomes: supported, refuted, unknown or conflict",
            "Without evidence it says so instead of guessing",
            "Every decision traces back to passages and scores",
            "Conflicts are shown with both sources, so a reviewer can decide",
        ],
        "steps": [
            ("Retrieve", "Keep your existing search or RAG pipeline. Firewall sits between retrieval and the answer."),
            ("Weigh", "Each passage is scored separately for and against the claim. Irrelevant passages don't dilute the result."),
            ("Decide", "Answer, correct the question's premise, expose the conflict, or abstain, with the evidence attached."),
        ],
        "uses": [
            ("Policy & HR assistants", "Old and new versions of a policy side by side? Firewall flags it instead of picking one at random."),
            ("Contract review", "Find clauses that clash across a contract, its appendices and the general terms."),
            ("Invoice & expense audits", "Check claims against agreements and price lists, and surface real contradictions."),
            ("Regulated customer service", "Banks, insurers and governments: only answer what the documents support."),
        ],
        "stats": [("4", "answer states instead of a single score"), ("74K", "parameters in the decision head, small enough for a CPU")],
        "code": '''from haillo import Firewall

verdict = Firewall.check(
    claim="Customers get a full refund within 30 days",
    passages=search("refund policy"),
)

verdict.state     # 'CONFLICT'
verdict.action    # 'expose_conflict'
verdict.evidence  # [(+) Terms 2025, (-) Policy update March 2026]''',
        "faq": [
            ("Does this replace our RAG stack?", "No. It plugs in after retrieval and before generation, so you keep your search, vector database and language model."),
            ("What is Belnap logic?", "A four-valued logic designed in 1977 for computers that must reason over inconsistent information. Besides true and false it has 'neither' (no information) and 'both' (conflicting information). Firewall puts that idea to work for AI answers."),
            ("Does it slow answers down?", "Barely. The decision head is small (about 74,000 parameters) and runs on a CPU next to your existing pipeline."),
            ("Can it explain a decision to an auditor?", "Yes. Every outcome lists which passages counted for and against, and how strongly."),
        ],
    },
    {
        "slug": "recall",
        "name": "Recall",
        "tier": "flagship",
        "adapter": "Memory adapter · H2 gated null-space memory",
        "kicker": "Learning from corrections",
        "tagline": "Correct it once. It remembers.",
        "summary": "Every correction a user makes takes effect on the next document, without retraining and without forgetting anything else.",
        "title": "AI that learns from every correction, instantly.",
        "lead": "When a user fixes a mistake today, most AI makes the same mistake tomorrow. Recall stores each correction as a small memory that works right away, only for that supplier or customer. There's no retraining, and nothing it already knew gets lost.",
        "problem": [
            "The same mistake on the same supplier, every month",
            "Retraining takes weeks and needs ML engineers",
            "Retrained models can forget earlier customers",
            "One sloppy correction can poison the model",
        ],
        "solution": [
            "Corrections apply to the very next document",
            "No retraining: each correction is stored, scoped per supplier or customer",
            "Updates are kept apart from existing knowledge by construction",
            "A gate rejects suspicious or contradictory corrections",
        ],
        "steps": [
            ("Correct", "A user fixes a field in the screen they already use. There's no separate labelling tool."),
            ("Store", "The correction becomes a compact memory, scoped to the right supplier, customer or tenant."),
            ("Apply", "Matching documents use it immediately. Everything else behaves exactly as before."),
        ],
        "uses": [
            ("Invoices & receipts", "Every supplier has its quirks. Teach each one once and stop fixing it every month."),
            ("Contract data entry", "Clause and party fields that people correct once stay correct."),
            ("Support triage", "Re-routed tickets teach the router where similar tickets belong."),
            ("Product data", "Supplier-specific field mappings for your catalogue, learned from your team's fixes."),
        ],
        "stats": [("33% → 67%", "documents fully correct after a handful of corrections"), ("49% → 82%", "exact field match"), ("0", "retraining runs needed")],
        "code": '''from haillo import Recall

memory = Recall(tenant="acme")

fields = memory.extract(invoice)            # uses everything learned so far
memory.correct(invoice, field="invoice_date", value="12-10-2026",
               scope={"supplier": "Northwind"})

memory.extract(next_invoice)["invoice_date"]  # right the first time''',
        "faq": [
            ("How fast does a correction take effect?", "Immediately. The next matching document already uses it."),
            ("What if someone enters a wrong correction?", "Each correction passes a statistical gate first. Corrections that contradict a lot of earlier evidence are held back for review instead of being applied blindly."),
            ("Do we need to retrain our model?", "No. Recall sits on top of your existing (frozen) model and adds memory alongside it."),
            ("Is customer A's data used for customer B?", "No. Memories are scoped per tenant, and within a tenant per supplier or customer if you want."),
        ],
    },
    {
        "slug": "canvas",
        "name": "Canvas",
        "tier": "flagship",
        "adapter": "GenUI runtime · component registry",
        "kicker": "Generative UI",
        "tagline": "Your files become working apps.",
        "summary": "Turn a photo of a form, a spreadsheet or one sentence into a working app with real fields, real actions and your own data.",
        "title": "Turn what you already have into a working app.",
        "lead": "Snap a paper form, drop in a spreadsheet or describe what you need. Canvas builds an app with real fields, buttons that actually do something and your own data, running on your own hardware. Want a change? Just ask.",
        "problem": [
            "Internal tools take developers and weeks",
            "Prompt-to-app tools invent buttons that do nothing",
            "Your data ends up in someone else's cloud",
            "Every small change becomes another ticket",
        ],
        "solution": [
            "From photo, spreadsheet or sentence to app in minutes",
            "Every button is wired to a real action, or clearly marked as not yet",
            "Runs locally, so your data stays on your machines",
            "Ask for changes in plain words and see them right away",
        ],
        "steps": [
            ("Understand", "Read the input: text, layout, column types. If something important is missing, Canvas asks."),
            ("Compose", "Pick from about 100 tested components and bind each one to your real fields and data."),
            ("Verify", "Render the app, check every action and data binding, and repair problems before you see it."),
        ],
        "uses": [
            ("Field service", "Work orders with photos, signatures and status, on a phone or tablet."),
            ("Inspections & checklists", "From a paper checklist to a mobile inspection app with required fields."),
            ("Customer & contract overviews", "From a spreadsheet to a dashboard with deadlines, filters and detail pages."),
            ("Internal registers", "Equipment loans, assets, leave or visitors, with reminders that actually fire."),
        ],
        "stats": [("~100", "tested UI components to compose from"), ("0", "cloud calls needed: it runs on your own hardware")],
        "code": '''from haillo import Canvas

app = Canvas.from_files(
    ["work_order.jpg", "customers.xlsx"],
    intent="Track work orders for my technicians",
)

app.preview()                                  # open the generated app
app.change("Add a signature before completing")
app.publish(local=True)                        # runs on your own server''',
        "faq": [
            ("Do I need a developer?", "No. Canvas is built for the people who do the work. Developers can still extend it with their own components and connectors."),
            ("What if it isn't sure what I mean?", "It asks a short, specific question in the app instead of inventing behaviour. A button without a known action is shown as not yet connected."),
            ("Where does my data go?", "Nowhere. Canvas can run entirely on your own machine or server."),
            ("Can I change the app later?", "Yes, as often as you like. Describe the change; Canvas updates the app and checks it again."),
        ],
    },
    {
        "slug": "ask",
        "name": "Ask",
        "tier": "core",
        "adapter": "Clarification adapter · active sensing planner",
        "kicker": "Active clarification",
        "tagline": "Asks one good question instead of guessing.",
        "summary": "When information is missing or ambiguous, Ask picks the single most useful question. It never fills in what it can't support.",
        "title": "When it isn't sure, it asks the right question.",
        "lead": "Ask works out which open field matters most and picks the cheapest way to settle it: look again, zoom in, or ask a person. Anything it can't support is left open instead of filled in.",
        "problem": [
            "Models fill missing fields with plausible guesses",
            "Or they ask about everything, and people stop answering",
            "Two candidates (price per piece or per box) and one is picked silently",
            "No record of what was certain and what was assumed",
        ],
        "solution": [
            "Only outputs fields it can back up; the rest are marked open",
            "Keeps to a question budget, and tries re-reading or zooming in before asking",
            "Asks about the choice that changes the result most",
            "Every field is labelled certain, confirmed or open",
        ],
        "steps": [
            ("Map", "Every field gets a status: certain, ambiguous, missing or conflicting."),
            ("Choose", "Weigh what each action would reveal against what it costs: look again, crop an image, or ask a person."),
            ("Emit", "Return a record of certified fields, plus a clear list of what's still open."),
        ],
        "uses": [
            ("Catalogue & PIM import", "Supplier data with unclear units or prices, resolved with one click instead of a form."),
            ("Onboarding & KYC", "Ask only for the documents or facts that are actually missing."),
            ("Order intake from email", "Turn messy emails into orders and confirm only the ambiguous lines."),
            ("Agent approvals", "Agents that pause for a human exactly when a decision is uncertain."),
        ],
        "stats": [("3", "ways to resolve a gap: look again, zoom in, or ask"), ("1", "targeted question instead of a full form"), ("0", "silent guesses in the output")],
        "code": '''from haillo import Ask

plan = Ask.plan(source=page, schema=PRODUCT_SCHEMA, budget=2)

plan.next_action      # ask_human: "Which price: per piece or per box?"
plan.answer("per piece")

record = plan.emit()  # certified fields + open fields, never guesses''',
        "faq": [
            ("Won't this annoy users with questions?", "The opposite. Ask keeps to a budget and only asks when the answer really changes the outcome. Most fields are never asked about."),
            ("Can it resolve things without asking a person?", "Often, yes. It first tries cheaper steps like expanding a page section or zooming into an image region."),
            ("What happens if nobody answers?", "The field stays marked as open in the output. It is never silently filled in."),
        ],
    },
    {
        "slug": "sentinel",
        "name": "Sentinel",
        "tier": "core",
        "adapter": "Drift adapter · conformal test martingale",
        "kicker": "Drift detection",
        "tagline": "Notices when the world changes.",
        "summary": "Detects when incoming documents or pages change, and tightens automation automatically until things are stable again.",
        "title": "Know the moment your inputs change, before your output goes wrong.",
        "lead": "Suppliers change invoice templates. Websites restyle. Customers start asking new things. Sentinel watches the stream, builds up evidence that something changed, and tightens automation until things settle down.",
        "problem": [
            "Accuracy drops silently after a template change",
            "You hear about it from an unhappy customer",
            "Fixed confidence thresholds are wrong after a change",
            "Monitoring dashboards need someone watching them",
        ],
        "solution": [
            "Sound statistical alarm with a known false-alarm rate",
            "Automatically routes more items to review during a change",
            "Raises thresholds during a change and relaxes them once things are stable",
            "Runs unattended: microseconds per document, constant memory",
        ],
        "steps": [
            ("Watch", "Compare each incoming item to what is normal. No labels are needed."),
            ("Gather evidence", "A statistical betting game whose winnings only grow when the change is real, so random noise doesn't trigger alarms."),
            ("Adapt", "Raise thresholds, route to review, notify the team, then relax when things are stable."),
        ],
        "uses": [
            ("Invoice pipelines", "Catch supplier template changes on the first few documents, not the hundredth."),
            ("Scraping fleets", "Know which sites changed overnight before bad data flows downstream."),
            ("AI in production", "Monitor any model's inputs and confidence without needing labelled data."),
            ("Anomaly pre-screening", "An early warning for unusual batches in finance or operations."),
        ],
        "stats": [("<200 µs", "per document check"), ("O(1)", "memory, however long the history"), ("No labels", "needed to detect a change")],
        "code": '''from haillo import Sentinel

watch = Sentinel(alarm_odds=100)   # alarm at 100:1 evidence of change

for doc in stream:
    state = watch.observe(doc.embedding, doc.confidence)
    if state.alarm:
        route_to_review(doc)       # auto-actions paused''',
        "faq": [
            ("How does it avoid false alarms?", "The alarm uses a test martingale: a statistical bet against “nothing changed”. Under normal conditions it rarely builds up winnings, which bounds the false-alarm rate."),
            ("Do I need labelled data?", "No. Sentinel works on the embeddings and confidence scores you already have."),
            ("What happens after an alarm?", "You choose: pause auto-actions, raise thresholds, notify someone, or all three. When the stream is stable again, Sentinel relaxes."),
        ],
    },
    {
        "slug": "gauge",
        "name": "Gauge",
        "tier": "core",
        "adapter": "Matryoshka adapter · subspace energy spectrum",
        "kicker": "Uncertainty estimation",
        "tagline": "Knows what it doesn't know.",
        "summary": "Separates 'ambiguous' from 'never seen this before', and spots manipulated input, from the embedding you already compute.",
        "title": "Tell “ambiguous” apart from “never seen this before”.",
        "lead": "A single confidence score hides why a model is unsure. Gauge reads the signal across nested embedding sizes and separates ambiguity from unfamiliarity. It also spots manipulated input, at almost no extra cost.",
        "problem": [
            "Confidence scores are overconfident on unfamiliar input",
            "“Unsure” doesn't tell you whether to ask a person or reject",
            "Manipulated text slips through unnoticed",
            "Separate out-of-distribution models add cost and latency",
        ],
        "solution": [
            "Splits uncertainty into ambiguity and unfamiliarity",
            "Four calibrated outcomes: act, ask, abstain or flag",
            "Flags manipulated input by its erratic signal across scales",
            "Reuses the embedding you already have: under 0.5 ms on CPU",
        ],
        "steps": [
            ("Embed once", "Use Matryoshka embeddings, where 128 to 768 dimensions are nested inside one vector."),
            ("Measure", "Read the signal energy at each size, compared against what your normal data looks like."),
            ("Decide", "Calibrated thresholds pick the outcome: act, ask a person, abstain or flag."),
        ],
        "uses": [
            ("Gatekeeping automation", "Only let documents through automatically when the model is on familiar ground."),
            ("Routing to people", "Send ambiguous cases to a person and reject the truly unknown ones."),
            ("Input hygiene", "Spot garbage, wrong document types and manipulated text before they reach your LLM."),
            ("Dataset QA", "Find the odd ones out in a training or evaluation set."),
        ],
        "stats": [("<0.5 ms", "per item on CPU"), ("6", "nested scales read from one embedding"), ("4", "clear outcomes")],
        "code": '''from haillo import Gauge

gauge = Gauge.calibrate(normal_embeddings, coverage=0.95)

reading = gauge.read(embedding)
reading.ambiguity       # 0.71
reading.unfamiliarity   # 0.15
reading.regime          # 'ask_human'  (act | ask_human | abstain | flag)''',
        "faq": [
            ("What is a Matryoshka embedding?", "An embedding where the first 128 numbers form a valid smaller embedding, the first 256 a slightly richer one, and so on, like nesting dolls. Gauge compares those levels to see how stable the meaning is."),
            ("Does it need a separate model?", "No. It reuses the embedding you already compute, so it adds well under a millisecond."),
            ("Can it detect prompt injection?", "It flags input whose signal looks erratic across scales, which is typical of manipulated text. Treat it as one layer of defence, not the only one."),
        ],
    },
    {
        "slug": "route",
        "name": "Route",
        "tier": "core",
        "adapter": "Zero-decode adapter · tree-masked evaluation",
        "kicker": "Fast tool selection",
        "tagline": "Picks the right tool in one pass.",
        "summary": "Score dozens of possible actions in one pass of a local model, calibrated so tool names and JSON formatting don't skew the choice.",
        "title": "Choose between dozens of actions in a single step.",
        "lead": "Agents waste seconds writing out tool calls one token at a time. Route scores all candidate actions together in one pass of a local model, calibrated so long names or JSON boilerplate don't skew the choice.",
        "problem": [
            "Generating tool calls token by token is slow",
            "Scoring each option separately multiplies the cost",
            "Long tool names get penalised unfairly",
            "Changing the order of options changes the answer",
        ],
        "solution": [
            "All candidates scored in a single model pass",
            "Shared parts computed once, on a local model (Gemma via llama.cpp)",
            "Calibrated, so boilerplate and token splits cancel out",
            "Same answer whatever order the tools are listed in",
        ],
        "steps": [
            ("Compile", "Merge the candidate actions into a prefix tree so shared parts are computed only once."),
            ("Score", "Evaluate every branch in one pass, using a tree-shaped attention mask."),
            ("Calibrate", "Subtract the score each option gets without a question, so only real relevance remains."),
        ],
        "uses": [
            ("Agent tool dispatch", "Pick the right API call out of dozens in milliseconds."),
            ("Intent routing", "Send chat or support messages to the right flow, with honest probabilities."),
            ("Generative UI", "Choose the best component or chart for an answer. Canvas uses this."),
            ("Workflow decisions", "Fast, structured yes/no/which-one decisions inside automations."),
        ],
        "stats": [("6.5×", "faster than one call per tool (32 tools: 68 ms vs 4.5 s)"), ("90%", "accuracy, vs 10% for naive scoring"), ("100%", "same choice when the tool order is shuffled")],
        "code": '''from haillo import Route

router = Route(model="gemma-4-e4b", tools=TOOLS)   # 32 tool calls

choice = router.pick("Where is my package? Order 4471.")
choice.tool          # 'track_shipment'
choice.probability   # 0.86
choice.ranked[:3]    # track_shipment, lookup_order, open_ticket''',
        "faq": [
            ("Do I need a big GPU?", "No. The measurements were done with a small Gemma 4 model running locally through llama.cpp."),
            ("Why does the order of options usually matter?", "When a model picks a letter (A, B, C…) it has a bias towards certain positions. Route scores every option by its own content, so the order no longer matters."),
            ("Can it say “none of these”?", "Yes. Add a fallback option such as ask_clarification or plain_text, and the calibrated scores show when nothing fits well."),
        ],
    },
]

BY_SLUG = {p["slug"]: p for p in PRODUCTS}

# Homepage results table: (product, measurement, before, with Haillo)
RESULTS = [
    ("Sight", "Fields found on redesigned web pages, compared with DOM rules", "31%", "67%"),
    ("Recall", "Invoices fully correct after a handful of user corrections", "33%", "67%"),
    ("Route", "Time to pick one of 32 tool calls, compared with one call per tool", "4,508 ms", "68 ms"),
    ("Route", "Correct tool chosen, compared with naive scoring", "10%", "90%"),
]
