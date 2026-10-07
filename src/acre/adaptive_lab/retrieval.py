"""Keyword, vector, hybrid, and ACRE-aware retrieval."""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .data import AdaptiveRecordStore
from .embeddings import LocalVectorStore


def _tokens(text: str) -> List[str]: return re.findall(r"[a-z0-9]+",text.lower())


class RetrievalService:
    def __init__(self, records: AdaptiveRecordStore, vectors: LocalVectorStore): self.records,self.vectors=records,vectors
    def keyword(self, query: str, top_k: int=10, namespace: Optional[str]=None,
                filters: Optional[Dict[str,Any]]=None) -> List[Dict[str,Any]]:
        q=Counter(_tokens(query)); results=[]; filters=filters or {}
        for row in self.records.list(namespace):
            if not all(row.metadata.get(k)==v or row.structured_features.get(k)==v for k,v in filters.items()): continue
            d=Counter(_tokens(row.content)); score=sum(min(n,d[t]) for t,n in q.items())/max(1,sum(q.values()))
            if score: results.append({"id":row.id,"score":score,"content":row.content,"timestamp":row.timestamp,
                                      "source":row.source,"metadata":row.metadata,"provenance":"RETRIEVED_EVIDENCE"})
        return sorted(results,key=lambda x:(-x["score"],x["id"]))[:top_k]
    def search(self, query: str, top_k: int=10, namespace: Optional[str]=None,
               filters: Optional[Dict[str,Any]]=None, method: str="hybrid") -> List[Dict[str,Any]]:
        if method=="keyword": return self.keyword(query,top_k,namespace,filters)
        vector=self.vectors.search(query,top_k*2,namespace,filters)
        if method=="embedding": return vector[:top_k]
        keyword=self.keyword(query,top_k*2,namespace,filters); scores={}
        payload={}
        for rank,item in enumerate(vector): scores[item["id"]]=scores.get(item["id"],0)+1/(60+rank); payload[item["id"]]=item
        for rank,item in enumerate(keyword): scores[item["id"]]=scores.get(item["id"],0)+1/(60+rank); payload[item["id"]]=item
        return [{**payload[k],"hybrid_score":v} for k,v in sorted(scores.items(),key=lambda x:(-x[1],x[0]))[:top_k]]
    def acre_decide(self, goal: str, query: str, collection: Optional[str]=None, top_k: int=5) -> Dict[str,Any]:
        evidence=self.search(query,top_k,collection,method="hybrid")
        if not evidence: return {"answerable":False,"status":"NOT_ENOUGH_EVIDENCE","legacy_status":"INSUFFICIENT_EVIDENCE","evidence":[],"next":{"action":"RETRIEVE","query":query+" authoritative source"}}
        values=[x["metadata"].get("assertion") for x in evidence if x["metadata"].get("assertion") is not None]
        conflict=len(set(map(str,values)))>1
        stale=[x for x in evidence if x["metadata"].get("stale")]
        if conflict: return {"answerable":False,"status":"CONFLICT","evidence":evidence,"next":{"action":"RETRIEVE","source":"approved_docs","query":"latest approved "+query}}
        if stale and len(stale)==len(evidence): return {"answerable":False,"status":"STALE_ONLY","legacy_status":"STALE","evidence":evidence,"next":{"action":"RETRIEVE","source":"current_authoritative_source","query":"current "+query}}
        return {"answerable":True,"status":"ANSWERABLE","legacy_status":"RETRIEVED_EVIDENCE","evidence":evidence,"next":{"action":"STOP"},
                "reason":"Relevant evidence was found; factual verification remains separate."}


def evaluate_retrieval(service: RetrievalService) -> Dict[str,Any]:
    queries=[("apollo planning","apollo"),("budget invoice","budget"),("travel meeting","travel")]
    metrics={}
    for method in ("keyword","embedding","hybrid"):
        hits=0
        for query,topic in queries:
            rows=service.search(query,5,method=method); hits+=any(r["metadata"].get("topic")==topic for r in rows)
        metrics[method]={"query_success":hits/len(queries),"mean_documents":5}
    ordinary_docs=5*len(queries); acre_docs=0
    for query,_ in queries: acre_docs+=len(service.acre_decide("Answer current fact",query,top_k=3)["evidence"])
    metrics["acre_rag"]={"retrieval_operations":len(queries),"documents":acre_docs,"ordinary_top_k_documents":ordinary_docs,
                         "document_reduction":1-acre_docs/max(1,ordinary_docs)}
    return metrics
