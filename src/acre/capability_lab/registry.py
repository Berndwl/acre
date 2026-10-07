"""Generic capability registry; capability definitions never contain model rules."""

from __future__ import annotations
from threading import RLock
from typing import Dict, Iterable, List, Optional
from .contracts import Capability


def _cap(id_: str,domain: str,description: str,args: Dict[str,dict],authority: List[str],side: str="READ_ONLY",post: Optional[List[str]]=None) -> Capability:
    return Capability(id_,domain,description,id_.split(".")[-1].upper(),args,{"type":"object"},authority,side,[],post or [],0,"LOW",{"version":"1"})


BUILTINS=[
_cap("browser.read","browser","Read structured browser state",{},["page_state"]),
_cap("browser.search","browser","Search a page or portal",{"query":{"type":"string","required":True}},["browser_result"]),
_cap("browser.fill","browser","Fill a browser form",{"field":{"type":"string","required":True},"value":{"type":"string","required":True}},["form_value"],"SIDE_EFFECT",["value_saved"]),
_cap("browser.download","browser","Download a named document",{"target":{"type":"string","required":True}},["download_state"],"SIDE_EFFECT",["file_available"]),
_cap("files.read_file","files","Read a known local sandbox file",{"path":{"type":"string","required":True}},["file_content"]),
_cap("files.search_file","files","Search controlled local files",{"query":{"type":"string","required":True}},["file_match"]),
_cap("files.create_file","files","Create a file in the sandbox",{"path":{"type":"string","required":True},"content":{"type":"string","required":True}},["file_state"],"SIDE_EFFECT",["file_exists"]),
_cap("files.move_file","files","Move a sandbox file",{"source":{"type":"string","required":True},"destination":{"type":"string","required":True}},["file_location"],"SIDE_EFFECT",["destination_exists"]),
_cap("calendar.list_events","calendar","List local fixture events",{"date":{"type":"string","required":False}},["calendar_events"]),
_cap("calendar.find_event","calendar","Find an event",{"query":{"type":"string","required":True}},["event"]),
_cap("calendar.check_availability","calendar","Check calendar availability",{"start":{"type":"string","required":True},"duration_minutes":{"type":"integer","required":True}},["availability"]),
_cap("calendar.create_event","calendar","Create a local fixture event",{"title":{"type":"string","required":True},"start":{"type":"string","required":True},"participants":{"type":"array","required":False}},["event"],"SIDE_EFFECT",["event_exists"]),
_cap("email.search_messages","email","Search local fixture messages",{"query":{"type":"string","required":True},"sender":{"type":"string","required":False}},["message_matches"]),
_cap("email.read_thread","email","Read a local email thread",{"thread_id":{"type":"string","required":True}},["thread_content"]),
_cap("email.find_attachment","email","Find an attachment",{"query":{"type":"string","required":True}},["attachment"]),
_cap("email.create_draft","email","Create a local unsent draft",{"to":{"type":"string","required":True},"subject":{"type":"string","required":True},"body":{"type":"string","required":True}},["draft"],"SIDE_EFFECT",["draft_exists"]),
_cap("db.lookup_customer","database","Retrieve authoritative customer information",{"customer_id":{"type":"string","required":True}},["customer"]),
_cap("db.lookup_order","database","Retrieve authoritative order status",{"order_id":{"type":"integer","required":True}},["order_status"]),
_cap("db.lookup_inventory","database","Retrieve authoritative inventory",{"sku":{"type":"string","required":True}},["inventory"]),
_cap("db.query_status","database","Retrieve structured workflow status",{"entity_type":{"type":"string","required":True},"entity_id":{"type":"string","required":True}},["status"]),
_cap("search.keyword_search","search","Exact keyword search",{"query":{"type":"string","required":True}},["search_results"]),
_cap("search.embedding_search","search","Semantic embedding search",{"query":{"type":"string","required":True}},["semantic_results"]),
_cap("search.hybrid_search","search","Combined keyword and semantic search",{"query":{"type":"string","required":True}},["search_results"]),
_cap("search.retrieve_next","search","Retrieve the next decision-relevant source",{"goal":{"type":"string","required":True}},["evidence"]),
_cap("calculator.calculate","calculator","Deterministic arithmetic",{"expression":{"type":"string","required":True}},["numeric_result"]),
_cap("calculator.convert_unit","calculator","Deterministic unit conversion",{"value":{"type":"number","required":True},"from_unit":{"type":"string","required":True},"to_unit":{"type":"string","required":True}},["converted_value"]),
_cap("calculator.date_math","calculator","Deterministic date arithmetic",{"date":{"type":"string","required":True},"days":{"type":"integer","required":True}},["date_result"]),
_cap("rag.search_collection","rag","Search a controlled knowledge collection",{"query":{"type":"string","required":True}},["documents"]),
_cap("rag.retrieve_document","rag","Retrieve a named knowledge document",{"document_id":{"type":"string","required":True}},["document"]),
_cap("rag.check_freshness","rag","Check evidence freshness",{"document_id":{"type":"string","required":True}},["freshness"]),
_cap("rag.resolve_conflict","rag","Find authority to resolve conflicting evidence",{"topic":{"type":"string","required":True}},["resolved_evidence"]),
]


class CapabilityRegistry:
    version="capability-registry-v0.1"
    def __init__(self,capabilities: Iterable[Capability]=BUILTINS): self._lock=RLock(); self._items={x.id:x for x in capabilities}
    def register(self,capability: Capability) -> Capability:
        with self._lock: self._items[capability.id]=capability
        return capability
    def get(self,id_: str) -> Optional[Capability]: return self._items.get(id_)
    def list(self,domain: Optional[str]=None) -> List[Capability]: return [x for x in self._items.values() if domain is None or x.domain==domain]
    def snapshot(self) -> List[dict]: return [x.to_dict() for x in sorted(self._items.values(),key=lambda x:x.id)]


CAPABILITY_REGISTRY=CapabilityRegistry()
