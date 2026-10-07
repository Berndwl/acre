"""Shared ACRE-AIL service graph; API and experiments use the same objects."""

from __future__ import annotations

from collections import Counter
from typing import Any, Dict, List, Optional

import numpy as np

from src.acre.public_api.contracts import Candidate, CandidateType, DecisionContext, EvidenceFact, PublicStatus
from src.acre.public_api.engine import PUBLIC_DECISION_ENGINE
from .analytics import evaluate_anomaly_attention, evaluate_clustering, feature_matrix
from .contracts import AdaptiveRecord
from .data import AdaptiveRecordStore
from .embeddings import LocalHashEmbeddingProvider, LocalVectorStore
from .retrieval import RetrievalService


class AdaptiveIntelligenceService:
    def __init__(self) -> None:
        self.records=AdaptiveRecordStore(); self.embedding_provider=LocalHashEmbeddingProvider()
        self.vectors=LocalVectorStore(self.records,self.embedding_provider); self.retrieval=RetrievalService(self.records,self.vectors)
        self.feedback: List[Dict[str,Any]]=[]
    def embeddings(self, inputs: List[str]) -> Dict[str,Any]:
        return {"embeddings":self.embedding_provider.embed(inputs),"model":self.embedding_provider.manifest()}
    def upsert(self, records: List[AdaptiveRecord]) -> Dict[str,Any]:
        return {"stored":self.vectors.upsert(records),"namespaces":self.records.namespaces()}
    def anomaly(self, record: AdaptiveRecord, context: Optional[str]=None) -> Dict[str,Any]:
        history=self.records.list(record.namespace)
        if len(history)<12: score=.5
        else:
            amounts=np.asarray([float(x.structured_features.get("amount",0)) for x in history]); value=float(record.structured_features.get("amount",0))
            score=float(min(1,abs(value-np.median(amounts))/(np.std(amounts)+1e-6)/4))
        anomalous=score>.7; relevance=float(record.structured_features.get("urgency",0))>.7
        options=[Candidate(id="ignore",type=CandidateType.NO_ACTION),Candidate(id="verify",type=CandidateType.OBSERVE,metadata={"decision_impact":1 if anomalous and relevance else 0})]
        decision=PUBLIC_DECISION_ENGINE.decide(DecisionContext(goal="Attend only to goal-relevant anomalies",options=options))
        return {"anomalous":anomalous,"score":score,"reason":"Deviation is measured against local historical features.",
                "acre":{"attention_required":decision.selected=="verify","status":"UNVERIFIED_RELEVANCE","decision_id":decision.decision_id}}
    def clusters(self, collection: Optional[str], method: str="minibatch_kmeans", strategy: str="hybrid") -> Dict[str,Any]:
        rows=self.records.list(collection)
        if len(rows) < 3:
            return {"method":method,"clusters":[],"outliers":0,"stability":0.0,
                    "metadata":{"semantic_labels_assigned":False,"status":"INSUFFICIENT_DATA"}}
        report=evaluate_clustering(rows,strategy,max_rows=800)
        selected=report.get(method) or report["minibatch_kmeans"]
        return {"method":method,"clusters":selected["patterns"],"outliers":selected["outlier_rate"],
                "stability":selected["silhouette"],"metadata":{"semantic_labels_assigned":False}}
    def feedback_event(self, payload: Dict[str,Any]) -> Dict[str,Any]:
        self.feedback.append(dict(payload)); return {"accepted":True,"feedback_count":len(self.feedback),
            "truth_updated":False,"reason":"Feedback updates the learning signal, not verified ACRE state."}


ADAPTIVE_LAB=AdaptiveIntelligenceService()
