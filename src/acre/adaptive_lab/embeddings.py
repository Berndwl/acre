"""Provider-neutral local embeddings and filtered cosine vector search."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Protocol, Sequence

import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer

from .contracts import AdaptiveRecord
from .data import AdaptiveRecordStore


class EmbeddingProvider(Protocol):
    model_id: str; dimensions: int; normalization: str; device: str; version: str
    def embed(self, inputs: Sequence[str]) -> List[List[float]]: ...


class LocalHashEmbeddingProvider:
    model_id="sklearn-hashing-word-bigram"; normalization="l2"; device="cpu"; version="1"
    def __init__(self, dimensions: int = 256):
        self.dimensions=dimensions
        self._vectorizer=HashingVectorizer(n_features=dimensions, alternate_sign=False, norm="l2", ngram_range=(1,2))
    def embed(self, inputs: Sequence[str]) -> List[List[float]]:
        return self._vectorizer.transform(list(inputs)).toarray().astype(float).tolist()
    def manifest(self) -> Dict[str, Any]:
        return {k:getattr(self,k) for k in ("model_id","dimensions","normalization","device","version")}


class LocalVectorStore:
    def __init__(self, records: AdaptiveRecordStore, provider: EmbeddingProvider):
        self.records, self.provider = records, provider
    def upsert(self, records: List[AdaptiveRecord]) -> int:
        missing=[r for r in records if r.embedding is None]
        vectors=self.provider.embed([r.content for r in missing]) if missing else []
        for record, vector in zip(missing, vectors): record.embedding=vector
        return self.records.upsert(records)
    def delete(self, record_id: str) -> bool: return self.records.delete(record_id)
    def search(self, query: str, top_k: int=10, namespace: Optional[str]=None,
               filters: Optional[Dict[str, Any]]=None, source: Optional[str]=None,
               start: Optional[str]=None, end: Optional[str]=None) -> List[Dict[str, Any]]:
        q=np.asarray(self.provider.embed([query])[0]); rows=self.records.list(namespace,source,start,end); filters=filters or {}
        rows=[r for r in rows if all(r.metadata.get(k)==v or r.structured_features.get(k)==v for k,v in filters.items())]
        scored=[]
        for row in rows:
            if row.embedding is None: continue
            v=np.asarray(row.embedding); denom=float(np.linalg.norm(q)*np.linalg.norm(v)); score=float(q@v/denom) if denom else 0.0
            scored.append({"id":row.id,"similarity":score,"content":row.content,"timestamp":row.timestamp,
                           "source":row.source,"metadata":row.metadata,"provenance":"RETRIEVED_EVIDENCE"})
        return sorted(scored,key=lambda x:(-x["similarity"],x["id"]))[:max(1,top_k)]
