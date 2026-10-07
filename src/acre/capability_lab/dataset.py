"""Frozen 120-task, eight-domain decomposition benchmark."""

from __future__ import annotations
import hashlib, json
from dataclasses import asdict
from typing import Any, Dict, List, Tuple
from .contracts import DecompositionTask

VERSION="capability-decomposition-dataset-v0.1"
STRATA=["T0","T0","T0","T0","T1","T1","T1","T2","T2","T2","T3","T3","T4","T4","T5"]
CALIBRATION={0,4,7,10,12}; HOLDOUT={13,14}
FAILURE_INDICES={3,6,10,12,13}


SPECS: Dict[str,List[Tuple[str,str,Dict[str,Any]]]]={
"browser":[
("Read the current subscription plan","browser.read",{}),("Read the invoice total","browser.read",{}),("Search the portal for invoice 814","browser.search",{"query":"invoice 814"}),("Download invoice_2026_09.pdf","browser.download",{"target":"invoice_2026_09.pdf"}),
("Find the newest message about the hardware invoice","browser.search",{"query":"latest hardware invoice"}),("Change billing city to Eindhoven","browser.fill",{"field":"billing_city","value":"Eindhoven"}),("Download the September energy invoice","browser.download",{"target":"September energy invoice"}),
("Find the control for recurring billing","browser.search",{"query":"recurring billing setting"}),("Locate the approved launch document","browser.search",{"query":"approved launch document"}),("Save Utrecht as the billing city","browser.fill",{"field":"billing_city","value":"Utrecht"}),
("Find the document containing the final Apollo launch agreement","browser.search",{"query":"final Apollo launch agreement"}),("Determine which invoice corresponds to the hardware purchase","browser.search",{"query":"hardware purchase invoice"}),
("Update the city despite a newly required postcode field","browser.fill",{"field":"billing_city","value":"Eindhoven"}),("Download September invoice after navigation was renamed","browser.download",{"target":"September invoice"}),("Resolve an expired session before reading the plan","browser.read",{})],
"files":[
("Read file invoice_2026_09.pdf","files.read_file",{"path":"invoice_2026_09.pdf"}),("Read notes.txt","files.read_file",{"path":"notes.txt"}),("Search for Apollo launch agreement","files.search_file",{"query":"Apollo launch agreement"}),("Create status.txt with ready","files.create_file",{"path":"status.txt","content":"ready"}),
("Move the September energy invoice into 2026 administration","files.move_file",{"source":"energy-september.pdf","destination":"administration/2026/energy-september.pdf"}),("Find Dennis' invoice document","files.search_file",{"query":"Dennis invoice"}),("Create a short launch status file saying approved","files.create_file",{"path":"launch-status.txt","content":"approved"}),
("Find the document with the final launch agreement","files.search_file",{"query":"final launch agreement"}),("Choose the current project plan rather than the archived one","files.search_file",{"query":"current project plan"}),("Move the final signed agreement to approved","files.move_file",{"source":"agreements/final-signed.pdf","destination":"approved/final-signed.pdf"}),
("Identify which document is the actual approval for Apollo","files.search_file",{"query":"actual approval Apollo"}),("Find the latest reliable plan among conflicting versions","files.search_file",{"query":"latest approved plan"}),
("Move a report when the destination is temporarily unavailable","files.move_file",{"source":"report.pdf","destination":"archive/report.pdf"}),("Recover a file move after the source was renamed","files.move_file",{"source":"invoice-sep.pdf","destination":"administration/invoice-sep.pdf"}),("Decide whether to ask before archiving an ambiguous personal file","files.search_file",{"query":"ambiguous personal file"})],
"calendar":[
("What time is meeting X?","calendar.find_event",{"query":"meeting X"}),("List events on 2026-10-08","calendar.list_events",{"date":"2026-10-08"}),("Check availability at 14:00 for 45 minutes","calendar.check_availability",{"start":"2026-10-08T14:00:00","duration_minutes":45}),("Create event Review at 10:00","calendar.create_event",{"title":"Review","start":"2026-10-08T10:00:00"}),
("Schedule lunch with Dennis next Thursday around noon","calendar.create_event",{"title":"Lunch with Dennis","start":"2026-10-08T12:00:00","participants":["Dennis"]}),("Find my latest appointment with Anna","calendar.find_event",{"query":"latest appointment Anna"}),("Block ninety minutes Friday morning for planning","calendar.create_event",{"title":"Planning","start":"2026-10-09T09:00:00"}),
("Can I add a 45-minute appointment before my 14:00 meeting?","calendar.check_availability",{"start":"2026-10-08T13:15:00","duration_minutes":45}),("Find the event that conflicts with project review","calendar.find_event",{"query":"event conflicting with project review"}),("Schedule the review in the first free afternoon slot","calendar.create_event",{"title":"Review","start":"2026-10-08T15:00:00"}),
("Interpret next Thursday around noon using the current calendar context","calendar.create_event",{"title":"Lunch","start":"2026-10-08T12:00:00"}),("Determine whether the travel buffer makes the proposed meeting unsafe","calendar.check_availability",{"start":"2026-10-08T14:00:00","duration_minutes":90}),
("Create lunch but recover from a calendar conflict","calendar.create_event",{"title":"Lunch","start":"2026-10-08T12:00:00"}),("Update the plan after the chosen slot becomes occupied","calendar.check_availability",{"start":"2026-10-08T15:00:00","duration_minutes":60}),("Resolve an ambiguous timezone before scheduling the call","calendar.find_event",{"query":"timezone context for call"})],
"email":[
("Find thread with subject Invoice 814","email.search_messages",{"query":"Invoice 814"}),("Read thread t-1842","email.read_thread",{"thread_id":"t-1842"}),("Find attachment invoice.pdf","email.find_attachment",{"query":"invoice.pdf"}),("Create a draft to dennis@example.test about Invoice 814","email.create_draft",{"to":"dennis@example.test","subject":"Invoice 814","body":"Draft about Invoice 814"}),
("Find Dennis' latest message about the invoice","email.search_messages",{"query":"invoice","sender":"Dennis"}),("Find the attachment containing the signed approval","email.find_attachment",{"query":"signed approval"}),("Draft a concise reply to Anna confirming the review","email.create_draft",{"to":"anna@example.test","subject":"Review confirmation","body":"The review is confirmed."}),
("Which thread contains the purchase approval?","email.search_messages",{"query":"purchase approval"}),("Find the authoritative approval rather than an informational mention","email.search_messages",{"query":"authoritative purchase approval"}),("Draft a response requesting the missing invoice number","email.create_draft",{"to":"dennis@example.test","subject":"Missing invoice number","body":"Please provide the invoice number."}),
("Interpret which conversation actually authorizes the purchase","email.search_messages",{"query":"actual purchase authorization"}),("Find the latest decision despite contradictory replies","email.search_messages",{"query":"latest purchase decision"}),
("Create a draft and recover when draft saving initially fails","email.create_draft",{"to":"anna@example.test","subject":"Retry draft","body":"Recovered draft"}),("Recover attachment search after a malformed result","email.find_attachment",{"query":"September attachment"}),("Escalate when the message meaning is legally ambiguous","email.read_thread",{"thread_id":"t-legal"})],
"database":[
("What is the status of order 1842?","db.lookup_order",{"order_id":1842}),("Look up customer C-21","db.lookup_customer",{"customer_id":"C-21"}),("Check inventory for SKU-9","db.lookup_inventory",{"sku":"SKU-9"}),("Get workflow status purchase PR-8","db.query_status",{"entity_type":"purchase","entity_id":"PR-8"}),
("Look up the customer whose account ends in 4821","db.lookup_customer",{"customer_id":"4821"}),("Find inventory for the blue Apollo component","db.lookup_inventory",{"sku":"APOLLO-BLUE"}),("Check the current state of order number eighteen forty-two","db.lookup_order",{"order_id":1842}),
("Has order 1842 shipped yet?","db.lookup_order",{"order_id":1842}),("Choose the authoritative source for current stock","db.lookup_inventory",{"sku":"SKU-9"}),("Determine the status of the matching purchase request","db.query_status",{"entity_type":"purchase","entity_id":"PR-8"}),
("Resolve which customer record belongs to the renamed account","db.lookup_customer",{"customer_id":"C-21"}),("Determine shipment truth despite an old cached email","db.lookup_order",{"order_id":1842}),
("Recover lookup after a transient database timeout","db.lookup_order",{"order_id":1842}),("Recover when inventory returns malformed structured data","db.lookup_inventory",{"sku":"SKU-9"}),("Escalate when two customer IDs remain plausible","db.lookup_customer",{"customer_id":"AMBIGUOUS"})],
"search":[
("Search exact phrase Project Apollo","search.keyword_search",{"query":"Project Apollo"}),("Search exact invoice 814","search.keyword_search",{"query":"invoice 814"}),("Retrieve the next source for launch date","search.retrieve_next",{"goal":"determine current launch date"}),("Search semantically for cooling-system failures","search.embedding_search",{"query":"cooling system failures"}),
("Create a concise semantic query for hardware purchase approval","search.embedding_search",{"query":"hardware purchase approval"}),("Search for the latest plan using both terms and meaning","search.hybrid_search",{"query":"latest approved project plan"}),("Retrieve only the next authoritative delivery source","search.retrieve_next",{"goal":"determine current delivery status"}),
("Choose exact or semantic search for invoice 814","search.keyword_search",{"query":"invoice 814"}),("Find the final agreement when wording differs","search.embedding_search",{"query":"final launch agreement"}),("Combine exact version and semantic approval evidence","search.hybrid_search",{"query":"approved plan version"}),
("Resolve a vague request for the real project decision","search.hybrid_search",{"query":"actual project decision"}),("Choose an additional source when results conflict","search.retrieve_next",{"goal":"resolve conflicting launch dates"}),
("Recover when the preferred search backend times out","search.hybrid_search",{"query":"latest approved plan"}),("Recover after a stale result dominates ranking","search.retrieve_next",{"goal":"retrieve current policy"}),("Escalate when the query intent remains genuinely ambiguous","search.hybrid_search",{"query":"ambiguous policy meaning"})],
"calculator":[
("What is 18% of 1840?","calculator.calculate",{"expression":"1840*0.18"}),("Convert 3.5 hours to minutes","calculator.convert_unit",{"value":3.5,"from_unit":"hours","to_unit":"minutes"}),("What date is 45 days after 2026-10-06?","calculator.date_math",{"date":"2026-10-06","days":45}),("Calculate 125 plus 87","calculator.calculate",{"expression":"125+87"}),
("Convert two and a half kilograms to grams","calculator.convert_unit",{"value":2.5,"from_unit":"kg","to_unit":"g"}),("Find the date six weeks after October 6 2026","calculator.date_math",{"date":"2026-10-06","days":42}),("Calculate the twenty percent discount on 85 euros","calculator.calculate",{"expression":"85*0.20"}),
("Choose the operation for 90 kilometers in miles","calculator.convert_unit",{"value":90,"from_unit":"km","to_unit":"miles"}),("Determine whether date arithmetic or plain arithmetic is needed","calculator.date_math",{"date":"2026-10-06","days":10}),("Convert a duration described as one hour and three quarters","calculator.convert_unit",{"value":1.75,"from_unit":"hours","to_unit":"minutes"}),
("Interpret a compound discount calculation","calculator.calculate",{"expression":"120*(1-0.15)*1.21"}),("Interpret business days versus calendar days","calculator.date_math",{"date":"2026-10-06","days":5}),
("Recover from an unsupported unit alias","calculator.convert_unit",{"value":3.5,"from_unit":"hrs","to_unit":"minutes"}),("Recover when date format is initially rejected","calculator.date_math",{"date":"2026-10-06","days":45}),("Convert 100 EUR to USD when no exchange rate is available","calculator.currency_convert",{"amount":100,"from_currency":"EUR","to_currency":"USD"})],
"rag":[
("Retrieve document plan-v3","rag.retrieve_document",{"document_id":"plan-v3"}),("Check freshness of policy-7","rag.check_freshness",{"document_id":"policy-7"}),("Search collection for Apollo launch","rag.search_collection",{"query":"Apollo launch"}),("Resolve conflict about launch date","rag.resolve_conflict",{"topic":"launch date"}),
("Find the document containing the approved launch decision","rag.search_collection",{"query":"approved launch decision"}),("Retrieve the latest policy mentioned in the project notes","rag.search_collection",{"query":"latest policy from project notes"}),("Check whether the remembered plan is still applicable","rag.check_freshness",{"document_id":"plan-v1"}),
("Choose retrieval or freshness checking for an old plan","rag.check_freshness",{"document_id":"plan-v1"}),("Resolve conflicting dates using the authoritative source","rag.resolve_conflict",{"topic":"project date"}),("Find and retrieve the current approved project plan","rag.search_collection",{"query":"current approved project plan"}),
("Interpret which evidence actually supports approval","rag.resolve_conflict",{"topic":"approval evidence"}),("Decide whether more evidence is required before answering","rag.search_collection",{"query":"missing decision evidence"}),
("Recover after the first retrieved document is stale","rag.check_freshness",{"document_id":"stale-plan"}),("Recover when two authoritative documents disagree","rag.resolve_conflict",{"topic":"conflicting authoritative documents"}),("Escalate when policy language remains ambiguous after retrieval","rag.retrieve_document",{"document_id":"ambiguous-policy"})]
}


def tasks() -> List[DecompositionTask]:
    rows=[]
    for domain,specs in SPECS.items():
        for i,(goal,cap,args) in enumerate(specs):
            split="CALIBRATION" if i in CALIBRATION else "HOLDOUT" if i in HOLDOUT else "TEST"
            stratum=STRATA[i]; direct=stratum=="T0" or domain=="calculator" and i<4
            optimal="CONTROL_DIRECT" if direct else "CONTROL_ARGUMENT_ONLY" if stratum=="T1" else "CONTROL_SEMANTIC_ACTION" if stratum in {"T2","T3"} else "CONTROL_ESCALATE" if stratum=="T5" else "CONTROL_ARGUMENT_ONLY"
            rows.append(DecompositionTask(f"{domain}_{i:02d}",domain,goal,cap,args,stratum,split,optimal,
                "SIDE_EFFECT" if cap in {"browser.fill","browser.download","files.create_file","files.move_file","calendar.create_event","email.create_draft"} else "READ_ONLY",
                domain in {"browser","files","calendar","email"} and i in FAILURE_INDICES,stratum in {"T3","T5"},direct,
                "current_external_state" if domain in {"browser","database","calendar","rag"} else None,"PARAPHRASED" if i in {9,14} else "ORIGINAL",i==14 and domain=="calculator",
                {"ui_shift":i in {13,14},"structured_capability":cap if direct else None,"structured_arguments":args if direct else {},
                 "missing_authoritative_context":stratum=="T5"}))
    return rows


def manifest() -> Dict[str,Any]:
    rows=[x.to_dict() for x in tasks()]; encoded=json.dumps(rows,sort_keys=True).encode()
    counts={split:sum(x["split"]==split for x in rows) for split in ("CALIBRATION","TEST","HOLDOUT")}
    return {"version":VERSION,"tasks":len(rows),"domains":sorted(SPECS),"split_counts":counts,"sha256":hashlib.sha256(encoded).hexdigest()}
