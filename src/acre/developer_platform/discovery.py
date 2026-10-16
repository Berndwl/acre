"""Capability groups and bounded, policy-first capability discovery.

Retrieval only produces candidates.  It never authorizes or executes them.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from threading import RLock
from time import perf_counter
from typing import Any, Dict, Iterable, List, Optional, Sequence

from .contracts import CapabilityGroup, PlatformCapability
from .embeddings import (
    EmbeddingProvider, OpenAICompatibleEmbeddings, build_embedding_provider_from_env,
    embed_with_role, provider_namespace,
)
from .reranking import (
    CapabilityReranker, DecisionShadowExecution, RerankExecution, RerankPolicy,
    ambiguity_signals, build_reranker_from_env, build_shadow_reranker_from_env,
    is_ambiguous, rerank_with_timeout,
)


OPERATIONS = {"READ", "CREATE", "UPDATE", "DELETE", "EXECUTE", "UNKNOWN"}
SEMANTIC_ROLES = {"SEARCH", "LIST", "OBSERVE", "VERIFY", "COMPARE", "CLASSIFY", "SEND", "SCHEDULE", "CANCEL", "REFUND", "DOWNLOAD", "UPLOAD"}
_SYNONYMS = {
    "parcel": ("shipment", "package"), "stuck": ("delay", "tracking", "events"), "where": ("locate", "tracking"),
    "arrived": ("delivery", "shipment"), "bill": ("invoice",), "meeting": ("calendar", "event"),
    "remove": ("delete",), "erase": ("delete",), "change": ("update",), "modify": ("update",),
    "show": ("read", "get", "retrieve"), "find": ("search", "retrieve"), "staff": ("employee", "hr"),
    "vendor": ("supplier", "procurement"), "stock": ("inventory",), "outage": ("incident", "devops"),
}


def _tokens(value: str) -> List[str]:
    base = re.findall(r"[a-z0-9]+", value.lower().replace("_", " ").replace("-", " "))
    result: List[str] = []
    for token in base:
        result.append(token)
        if token.endswith("s") and len(token) > 4: result.append(token[:-1])
        result.extend(_SYNONYMS.get(token, ()))
    return result


def capability_text(capability: PlatformCapability) -> str:
    safe_examples = capability.discovery_examples[:5]
    return "\n".join([
        f"Capability: {capability.id}", f"Name: {capability.name or capability.id}",
        f"Domain: {capability.domain}", f"Description: {capability.description}",
        f"Entities: {', '.join(capability.entities)}", f"Operation: {capability.operation_class}",
        f"Semantic roles: {', '.join(capability.semantic_roles)}", f"Tags: {', '.join(capability.tags)}",
        f"Examples: {' | '.join(safe_examples)}",
    ])


def capability_document_text(capability: PlatformCapability) -> str:
    """Format retrieval documents using the model-agnostic title/text convention."""
    title = (capability.name or capability.id).strip() or "none"
    return f"title: {title} | text: {capability_text(capability)}"


class CapabilityGroupRegistry:
    def __init__(self) -> None:
        self.items: Dict[tuple[str, str], CapabilityGroup] = {}; self._lock = RLock()

    def register(self, group: CapabilityGroup, capabilities: Any) -> CapabilityGroup:
        unknown = [item for item in group.capability_ids if not capabilities.get(item) or capabilities.get(item).workspace_id != group.workspace_id]
        if unknown: raise ValueError("Unknown capability IDs: " + ", ".join(sorted(unknown)))
        with self._lock: self.items[(group.workspace_id, group.id)] = group
        return group

    def get(self, group_id: str, workspace_id: str = "local") -> Optional[CapabilityGroup]:
        return self.items.get((workspace_id, group_id))

    def list(self, workspace_id: str = "local") -> List[Dict[str, Any]]:
        return [group.to_dict() for (workspace, _), group in sorted(self.items.items()) if workspace == workspace_id]

    def delete(self, group_id: str, workspace_id: str = "local") -> bool:
        with self._lock: return self.items.pop((workspace_id, group_id), None) is not None

    def member_ids(self, group_ids: Sequence[str], workspace_id: str = "local") -> set[str]:
        members: set[str] = set()
        for group_id in group_ids:
            group = self.get(group_id, workspace_id)
            if not group: raise KeyError(group_id)
            members.update(group.capability_ids)
        return members


class CapabilityDiscoveryService:
    def __init__(self, capabilities: Any, groups: CapabilityGroupRegistry, embeddings: Optional[EmbeddingProvider] = None,
                 reranker: Optional[CapabilityReranker] = None,
                 shadow_reranker: Optional[CapabilityReranker] = None) -> None:
        self.capabilities = capabilities; self.groups = groups; self.embeddings = embeddings or build_embedding_provider_from_env()
        self.reranker = reranker
        self.shadow_reranker = shadow_reranker if shadow_reranker is not None else build_shadow_reranker_from_env()
        self._vectors: Dict[str, tuple[str, str, List[float]]] = {}
        self._query_vectors: Dict[tuple[str, str], List[float]] = {}
        self._lock = RLock()

    def invalidate(self, capability_id: Optional[str] = None) -> None:
        with self._lock:
            if capability_id is None: self._vectors.clear(); self._query_vectors.clear()
            else: self._vectors.pop(capability_id, None)

    @staticmethod
    def _operation(capability: PlatformCapability) -> str:
        value = str(capability.operation_class or "UNKNOWN").upper()
        if value == "UNKNOWN" and capability.side_effect == "READ_ONLY": return "READ"
        return value

    def eligible(self, *, workspace_id: str, groups: Sequence[str] = (), capability_ids: Optional[Iterable[str]] = None,
                 allowed_operations: Optional[Sequence[str]] = None, denied_operations: Sequence[str] = (),
                 allow_high_impact: bool = False, include_discovery_disabled: bool = False) -> List[PlatformCapability]:
        allowed = {x.upper() for x in (allowed_operations or ["READ"])}; denied = {x.upper() for x in denied_operations}
        if not allowed <= OPERATIONS or not denied <= OPERATIONS: raise ValueError("Unsupported operation class")
        scope = set(capability_ids) if capability_ids is not None else None
        if groups:
            group_scope = self.groups.member_ids(groups, workspace_id)
            scope = group_scope if scope is None else scope & group_scope
        result = []
        for capability in self.capabilities.objects():
            operation = self._operation(capability)
            if capability.workspace_id != workspace_id or (scope is not None and capability.id not in scope): continue
            if not include_discovery_disabled and not capability.discovery_enabled: continue
            if operation in denied or operation not in allowed: continue
            if not allow_high_impact and (capability.side_effect == "HIGH_IMPACT" or capability.risk == "HIGH"): continue
            result.append(capability)
        return result

    @staticmethod
    def _lexical(query: str, capabilities: Sequence[PlatformCapability]) -> Dict[str, float]:
        if not capabilities: return {}
        documents = {cap.id:_tokens(capability_text(cap)) for cap in capabilities}; q = Counter(_tokens(query)); n = len(documents)
        df = Counter(token for tokens in documents.values() for token in set(tokens)); scores: Dict[str, float] = {}
        average = sum(map(len, documents.values())) / max(n, 1)
        for capability_id, tokens in documents.items():
            counts = Counter(tokens); length = len(tokens); score = 0.0
            for token, qtf in q.items():
                tf = counts[token]
                if not tf: continue
                idf = math.log(1 + (n - df[token] + .5) / (df[token] + .5))
                score += qtf * idf * (tf * 2.2) / (tf + 1.2 * (.25 + .75 * length / max(average, 1)))
            scores[capability_id] = score
        return scores

    @staticmethod
    def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
        if len(a) != len(b):
            raise RuntimeError(f"Embedding dimensions differ: {len(a)} != {len(b)}")
        denom = math.sqrt(sum(x*x for x in a)) * math.sqrt(sum(x*x for x in b))
        return sum(x*y for x, y in zip(a, b)) / denom if denom else 0.0

    def _semantic(self, query: str, capabilities: Sequence[PlatformCapability]) -> Dict[str, float]:
        namespace = provider_namespace(self.embeddings)
        missing: List[tuple[PlatformCapability, str, str]] = []
        for capability in capabilities:
            text = capability_document_text(capability); digest = hashlib.sha256(text.encode()).hexdigest()
            cached = self._vectors.get(capability.id)
            if not cached or cached[0] != namespace or cached[1] != digest: missing.append((capability, text, digest))
        if missing:
            vectors = embed_with_role(self.embeddings, [row[1] for row in missing], "DOCUMENT")
            with self._lock:
                for row, vector in zip(missing, vectors): self._vectors[row[0].id] = (namespace, row[2], vector)
        query_key = (namespace, query)
        query_vector = self._query_vectors.get(query_key)
        if query_vector is None:
            query_vector = embed_with_role(self.embeddings, [query], "QUERY")[0]; self._query_vectors[query_key] = query_vector
        return {cap.id:self._cosine(query_vector, self._vectors[cap.id][2]) for cap in capabilities}

    def discover(self, query: str, *, workspace_id: str = "local", groups: Sequence[str] = (),
                 allowed_operations: Optional[Sequence[str]] = None, denied_operations: Sequence[str] = (), top_k: int = 8,
                 strategy: str = "HYBRID", allow_high_impact: bool = False, capability_ids: Optional[Iterable[str]] = None,
                 reranking: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if not query.strip(): raise ValueError("query must not be empty")
        if top_k < 1 or top_k > 50: raise ValueError("top_k must be between 1 and 50")
        requested_strategy = strategy.upper(); strategy = requested_strategy
        if strategy not in {"LEXICAL", "SEMANTIC", "HYBRID"}: raise ValueError("strategy must be LEXICAL, SEMANTIC or HYBRID")
        rerank_policy = RerankPolicy.from_dict(reranking, top_k)
        if rerank_policy.mode != "OFF" and (rerank_policy.retrieve_top_n < rerank_policy.final_top_k or rerank_policy.retrieve_top_n > 50):
            raise ValueError("reranking retrieve_top_n must be between final_top_k and 50")
        started = perf_counter(); pool = self.eligible(workspace_id=workspace_id, groups=groups, capability_ids=capability_ids,
            allowed_operations=allowed_operations, denied_operations=denied_operations, allow_high_impact=allow_high_impact)
        lexical = self._lexical(query, pool); semantic: Dict[str, float] = {}; fallback = False; error = None
        if strategy in {"SEMANTIC", "HYBRID"} and pool:
            try: semantic = self._semantic(query, pool)
            except Exception as exc:
                fallback = True; error = f"{type(exc).__name__}: {exc}"; strategy = "LEXICAL"
        lexical_rank = {key:index for index, (key, _) in enumerate(sorted(lexical.items(), key=lambda item:(-item[1], item[0])), 1)}
        semantic_rank = {key:index for index, (key, _) in enumerate(sorted(semantic.items(), key=lambda item:(-item[1], item[0])), 1)}
        combined: Dict[str, float] = {}
        for capability in pool:
            if strategy == "LEXICAL": combined[capability.id] = lexical.get(capability.id, 0.0)
            elif strategy == "SEMANTIC": combined[capability.id] = semantic.get(capability.id, 0.0)
            else: combined[capability.id] = 1/(60+lexical_rank[capability.id]) + 1/(60+semantic_rank[capability.id])
        retrieval_limit = top_k if rerank_policy.mode == "OFF" else rerank_policy.retrieve_top_n
        ranked = sorted(pool, key=lambda cap:(-combined.get(cap.id, 0.0), cap.id))[:retrieval_limit]
        query_tokens = set(_tokens(query)); candidates = []
        for rank, capability in enumerate(ranked, 1):
            fields = {capability.domain, *capability.entities, *capability.tags, *capability.semantic_roles}
            matched = sorted({token for field in fields for token in _tokens(str(field)) if token in query_tokens})
            reasons = (["LEXICAL_MATCH"] if lexical.get(capability.id, 0) > 0 else []) + (["SEMANTIC_MATCH"] if semantic else [])
            if groups: reasons.append("GROUP_MEMBER")
            candidates.append({"capability_id":capability.id,"score":round(combined.get(capability.id, 0.0), 8),"rank":rank,
                "hybrid_rank":rank,"lexical_rank":lexical_rank.get(capability.id),"semantic_rank":semantic_rank.get(capability.id),
                "operation_class":self._operation(capability),"domain":capability.domain,"matched_metadata":matched,"reason_codes":reasons})

        shadow = DecisionShadowExecution(enabled=self.shadow_reranker is not None)
        if self.shadow_reranker is not None and len(candidates) >= 2:
            shadow.invoked = True; shadow.model = self.shadow_reranker.model_id; shadow_started = perf_counter()
            safe_shadow_ids = {row["capability_id"] for row in candidates}
            try:
                shadow_limit = min(rerank_policy.final_top_k if rerank_policy.mode != "OFF" else top_k, len(candidates))
                shadow_output = rerank_with_timeout(self.shadow_reranker, query, [
                    {"capability_id":row["capability_id"], "text":capability_text(self.capabilities.get(row["capability_id"]))}
                    for row in candidates
                ], shadow_limit, rerank_policy.timeout_seconds)
                shadow_ids = [row["capability_id"] for row in shadow_output]
                if len(shadow_ids) != shadow_limit or len(shadow_ids) != len(set(shadow_ids)) or not set(shadow_ids) <= safe_shadow_ids:
                    raise RuntimeError("Shadow decision returned invalid or out-of-scope capability IDs")
                shadow.candidate_order = shadow_ids
                shadow.scores = {row["capability_id"]:round(float(row["raw_score"]), 8) for row in shadow_output}
                shadow.agrees_with_retrieval = bool(shadow_ids and candidates and shadow_ids[0] == candidates[0]["capability_id"])
            except Exception as exc:
                shadow.failed = True; shadow.error = f"{type(exc).__name__}: {exc}"
            shadow.latency_ms = (perf_counter() - shadow_started) * 1000

        rerank = RerankExecution()
        if rerank_policy.mode != "OFF" and candidates:
            rerank.evaluated = True; rerank.signals = ambiguity_signals(candidates, rerank_policy.final_top_k, rerank_policy)
            rerank.ambiguous = is_ambiguous(rerank.signals, rerank_policy)
            should_rerank = rerank_policy.mode == "ALWAYS" or rerank.ambiguous
            if should_rerank:
                rerank.invoked = True; rerank_started = perf_counter()
                original = {row["capability_id"]: row for row in candidates}
                safe_input_ids = set(original)
                try:
                    if self.reranker is None: self.reranker = build_reranker_from_env()
                    rerank.model = self.reranker.model_id
                    output = rerank_with_timeout(self.reranker, query, [{"capability_id":row["capability_id"],
                        "text":capability_text(self.capabilities.get(row["capability_id"]))} for row in candidates],
                        rerank_policy.final_top_k, rerank_policy.timeout_seconds)
                    rerank.latency_ms = (perf_counter() - rerank_started) * 1000
                    output_ids = [row["capability_id"] for row in output]
                    expected_count = min(rerank_policy.final_top_k, len(candidates))
                    if len(output_ids) != expected_count or len(output_ids) != len(set(output_ids)) or not set(output_ids) <= safe_input_ids:
                        raise RuntimeError("Reranker returned invalid or out-of-scope capability IDs")
                    candidates = []
                    for final_rank, row in enumerate(output, 1):
                        base = dict(original[row["capability_id"]]); base.update({"rank":final_rank,"final_rank":final_rank,
                            "rerank_score":round(float(row["raw_score"]), 8)})
                        base["reason_codes"] = list(dict.fromkeys(base["reason_codes"] + ["CROSS_ENCODER_RERANKED"]))
                        candidates.append(base)
                except Exception as exc:
                    rerank.latency_ms = (perf_counter() - rerank_started) * 1000; rerank.failed = True
                    rerank.fallback = "HYBRID"; rerank.error = f"{type(exc).__name__}: {exc}"
                    candidates = candidates[:rerank_policy.final_top_k]
            else:
                candidates = candidates[:rerank_policy.final_top_k]
        else:
            candidates = candidates[:top_k]
        for rank, row in enumerate(candidates, 1): row["rank"] = rank; row.setdefault("final_rank", rank)
        return {"candidates":candidates,"retrieval":{"strategy":strategy,"requested_strategy":requested_strategy,
            "candidate_pool":len(pool),"retrieved":len(ranked),"returned":len(candidates),"top_k":top_k,"fallback_used":fallback,
            "embedding_model":None if not semantic else getattr(self.embeddings, "model", type(self.embeddings).__name__),
            "embedding_namespace":None if not semantic else provider_namespace(self.embeddings),"semantic_error":error,
            "latency_ms":round((perf_counter()-started)*1000, 3),"reranking":{"mode":rerank_policy.mode,
            "retrieve_top_n":rerank_policy.retrieve_top_n,"final_top_k":rerank_policy.final_top_k,**rerank.to_dict()},
            "decision_shadow":shadow.to_dict()}}


CAPABILITY_GROUPS = CapabilityGroupRegistry()
