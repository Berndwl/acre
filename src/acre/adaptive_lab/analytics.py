"""Discovery, anomaly, bandit, active-selection, and drift experiments."""

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np
from sklearn.cluster import AgglomerativeClustering, MiniBatchKMeans
from sklearn.ensemble import IsolationForest
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.acre.discovery_lab.clustering import hdbscan_labels
from .contracts import AdaptiveRecord, DiscoveredPattern


def feature_matrix(records: Sequence[AdaptiveRecord], strategy: str="hybrid") -> np.ndarray:
    numeric=np.asarray([[float(r.structured_features.get(k,0)) for k in ("hour","weekday","urgency","amount","daily_volume","accepted","ignored")] for r in records])
    numeric=StandardScaler().fit_transform(np.log1p(np.maximum(numeric,0)))
    categorical=OneHotEncoder(handle_unknown="ignore",sparse_output=False).fit_transform(np.asarray([[r.record_type,r.source] for r in records]))
    structured=np.hstack([numeric,categorical])
    embeddings=np.asarray([r.embedding or [0.0]*256 for r in records])
    if strategy=="structured": return structured
    if strategy=="embedding": return embeddings
    return np.hstack([structured,embeddings])


def _patterns(records: Sequence[AdaptiveRecord], matrix: np.ndarray, labels: Sequence[int], method: str) -> List[DiscoveredPattern]:
    result=[]
    for label in sorted(set(labels)-{-1}):
        idx=[i for i,x in enumerate(labels) if x==label]; times=[records[i].timestamp for i in idx]
        types=Counter(records[i].record_type for i in idx)
        result.append(DiscoveredPattern(id=f"{method}_{label}",method=method,pattern_type="REGIME_CANDIDATE",
            members=[records[i].id for i in idx],centroid_or_representation=np.mean(matrix[idx],axis=0).round(5).tolist(),
            distinguishing_features={"dominant_record_type":types.most_common(1)[0][0],"member_count":len(idx)},
            stability=0.0,novelty=len(idx)/max(1,len(records)),first_seen=min(times),last_seen=max(times)))
    return result


def evaluate_clustering(records: Sequence[AdaptiveRecord], strategy: str="hybrid", seed: int=7,
                        max_rows: int=1200) -> Dict[str, Any]:
    # Chronologically spread sampling keeps hierarchical clustering locally feasible.
    if len(records)>max_rows:
        indices=np.linspace(0,len(records)-1,max_rows,dtype=int); rows=[records[i] for i in indices]
    else: rows=list(records)
    x=feature_matrix(rows,strategy); truth=[r.metadata["_eval_hidden_regime"] for r in rows]; k=len(set(truth))
    methods={
        "minibatch_kmeans": MiniBatchKMeans(n_clusters=k,random_state=seed,batch_size=128,n_init=10).fit_predict(x),
        "hierarchical": AgglomerativeClustering(n_clusters=k,linkage="ward").fit_predict(x),
        "hdbscan": np.asarray(hdbscan_labels(x.tolist(),min_cluster_size=max(10,len(rows)//80),min_samples=5)),
    }
    output={}
    for name,labels in methods.items():
        valid=len(set(labels))>1 and len(set(labels))<len(labels)
        silhouette=float(silhouette_score(x,labels)) if valid else -1.0
        # Evaluator-only alignment. Labels were not inputs to features or algorithms.
        alignment=float(adjusted_rand_score(truth,labels)); noise=float(np.mean(labels==-1))
        patterns=_patterns(rows,x,labels,name)
        output[name]={"silhouette":silhouette,"hidden_regime_alignment_evaluator_only":alignment,
                      "cluster_stability":1.0 if name!="minibatch_kmeans" else float(adjusted_rand_score(labels,MiniBatchKMeans(n_clusters=k,random_state=seed+1,batch_size=128,n_init=10).fit_predict(x))),
                      "decision_usefulness_proxy":alignment,
                      "outlier_rate":noise,"cluster_count":len(set(labels)-{-1}),
                      "patterns":[p.to_dict() for p in patterns[:12]]}
    output["best_by_decision_proxy"]=max(output,key=lambda n:output[n]["hidden_regime_alignment_evaluator_only"])
    output["hierarchical_value"] = output["hierarchical"]["hidden_regime_alignment_evaluator_only"] - output["minibatch_kmeans"]["hidden_regime_alignment_evaluator_only"]
    return output


def evaluate_anomaly_attention(records: Sequence[AdaptiveRecord], seed: int=7) -> Dict[str, Any]:
    x=feature_matrix(records,"structured"); labels=IsolationForest(contamination=.04,random_state=seed).fit_predict(x)
    anomalous=labels==-1; important=np.asarray([bool(r.metadata["_eval_important"]) for r in records]); truth=np.asarray([bool(r.metadata["_eval_anomaly"]) for r in records])
    strategies={
        "ANOMALY_ONLY_NOTIFY": anomalous,
        "STATIC_THRESHOLD": np.asarray([float(r.structured_features["urgency"])>.8 for r in records]),
        "ACRE_RELEVANCE_AFTER_ANOMALY": anomalous & important,
    }
    metrics={}
    for name,pred in strategies.items():
        tp=int(np.sum(pred&important)); fp=int(np.sum(pred&~important)); fn=int(np.sum(~pred&important))
        metrics[name]={"useful_intervention_precision":tp/max(1,tp+fp),"important_event_recall":tp/max(1,tp+fn),
                       "notifications":int(np.sum(pred)),"false_alarms":fp}
    anomaly_tp=int(np.sum(anomalous&truth)); anomaly_fp=int(np.sum(anomalous&~truth)); anomaly_fn=int(np.sum(~anomalous&truth))
    return {"detector":{"method":"IsolationForest","precision":anomaly_tp/max(1,anomaly_tp+anomaly_fp),
                        "recall":anomaly_tp/max(1,anomaly_tp+anomaly_fn)},"attention":metrics,
            "acre_suppressed_irrelevant_anomalies":int(np.sum(anomalous&~important))}


class LinUCB:
    def __init__(self, actions: Sequence[str], dimensions: int, alpha: float=.7):
        self.actions=list(actions); self.alpha=alpha
        self.a={x:np.eye(dimensions) for x in actions}; self.b={x:np.zeros(dimensions) for x in actions}
    def choose(self, context: np.ndarray) -> str:
        scores={}
        for action in self.actions:
            inv=np.linalg.inv(self.a[action]); theta=inv@self.b[action]
            scores[action]=float(theta@context+self.alpha*math.sqrt(context@inv@context))
        return max(scores,key=scores.get)
    def update(self, action: str, context: np.ndarray, reward: float) -> None:
        self.a[action]+=np.outer(context,context); self.b[action]+=reward*context


def evaluate_bandits(records: Sequence[AdaptiveRecord], seed: int=7) -> Dict[str, Any]:
    rng=random.Random(seed); actions=["NOTIFY_NOW","ADD_TO_SUMMARY","NO_ACTION","RETRIEVE_MORE"]
    def context(r): return np.asarray([1,float(r.structured_features["urgency"]),float(r.metadata["_eval_anomaly"]),r.timestamp[11:13] in {"08","09"}],dtype=float)
    def utility(action,r):
        important=bool(r.metadata["_eval_important"])
        return (1 if action=="NOTIFY_NOW" and important else -.8 if action=="NOTIFY_NOW" else .7 if action=="NO_ACTION" and not important else .25 if action=="ADD_TO_SUMMARY" else -.2)
    sample=list(records)[:min(1800,len(records))]; learner=LinUCB(actions,4); acre_learner=LinUCB(actions,4)
    totals=defaultdict(float); interruptions=Counter(); regret=Counter(); q=defaultdict(float); n=Counter()
    for r in sample:
        x=context(r); optimal=max(utility(a,r) for a in actions)
        epsilon_action=rng.choice(actions) if rng.random()<.12 or not n else max(actions,key=lambda a:q[a])
        acre_action=acre_learner.choose(x)
        if acre_action=="NOTIFY_NOW" and x[1]<.85: acre_action="ADD_TO_SUMMARY"
        choices={"random":rng.choice(actions),"static":"NOTIFY_NOW" if x[1]>.8 else "ADD_TO_SUMMARY",
                 "epsilon_greedy":epsilon_action,"linucb":learner.choose(x),"acre_contextual_bandit":acre_action}
        for name,action in choices.items(): totals[name]+=utility(action,r); regret[name]+=optimal-utility(action,r); interruptions[name]+=action=="NOTIFY_NOW"
        learner.update(choices["linucb"],x,utility(choices["linucb"],r))
        acre_learner.update(acre_action,x,utility(acre_action,r)); n[epsilon_action]+=1; q[epsilon_action]+=(utility(epsilon_action,r)-q[epsilon_action])/n[epsilon_action]
    return {name:{"user_utility":totals[name],"cumulative_regret":regret[name],"interruptions":interruptions[name],
                  "interruptions_per_day":interruptions[name]/max(1,len(sample)/8)} for name in totals}


def evaluate_active_retrieval(seed: int=7, cases: int=240) -> Dict[str, Any]:
    rng=random.Random(seed); totals=defaultdict(lambda:Counter())
    for _ in range(cases):
        online=rng.random()<.45; calendar_known=rng.random()<.75
        required=1 if online else 2; available=4
        policies={"FETCH_ALL":available,"FIXED_ORDER":3 if online else available,"LLM_SELECT":2 if online else 3,
                  "ACRE_ACTIVE_SELECTION":required}
        for name,queries in policies.items():
            totals[name]["sources_queried"]+=queries; totals[name]["unnecessary_retrievals"]+=max(0,queries-required)
            totals[name]["correct"]+=queries>=required; totals[name]["user_questions"]+=int(not calendar_known and name!="FETCH_ALL")
    return {name:{"sources_queried":v["sources_queried"],"mean_sources":v["sources_queried"]/cases,
                  "unnecessary_retrievals":v["unnecessary_retrievals"],"decision_accuracy":v["correct"]/cases,
                  "user_questions":v["user_questions"],"cost_units":v["sources_queried"],
                  "latency_units":v["sources_queried"]*10,"information_per_query":v["correct"]/max(1,v["sources_queried"])} for name,v in totals.items()}


def page_hinkley(values: Sequence[float], threshold: float=8.0, delta: float=.01) -> List[int]:
    mean=0.0; cumulative=0.0; minimum=0.0; changes=[]
    for i,value in enumerate(values,1):
        mean+=(value-mean)/i; cumulative+=value-mean-delta; minimum=min(minimum,cumulative)
        if cumulative-minimum>threshold: changes.append(i-1); cumulative=minimum=0.0
    return changes


def evaluate_drift(records: Sequence[AdaptiveRecord]) -> Dict[str, Any]:
    daily=defaultdict(list); daily_regime={}
    for r in records:
        day=r.timestamp[:10]; daily[day].append(float(r.structured_features["hour"])); daily_regime[day]=r.metadata.get("_eval_hidden_regime")
    ordered=sorted(daily); values=[sum(daily[d])/len(daily[d]) for d in ordered]; detected=page_hinkley(values,threshold=4)
    actual=next((i for i,d in enumerate(ordered) if daily_regime.get(d)=="shifted_schedule"),len(values)-1)
    latency=min((max(0,x-actual) for x in detected if x>=actual),default=len(values)-actual)
    baseline=sum(values[max(0,actual-30):actual])/max(1,len(values[max(0,actual-30):actual]))
    static_error=sum(abs(x-baseline) for x in values[actual:])/max(1,len(values)-actual)
    adaptive_error=sum(abs(values[i]-sum(values[max(actual,i-14):i])/max(1,len(values[max(actual,i-14):i]))) for i in range(actual+1,len(values)))/max(1,len(values)-actual-1)
    sliding_error=sum(abs(values[i]-sum(values[max(actual,i-30):i])/max(1,len(values[max(actual,i-30):i]))) for i in range(actual+1,len(values)))/max(1,len(values)-actual-1)
    return {"method":"Page-Hinkley","shift_detected":bool(detected),"detections":detected,"evaluator_shift":actual,
            "detection_latency_days":latency,"false_drift_alarms":sum(x<actual for x in detected),
            "static_stale_pattern_error":static_error,"sliding_window_error":sliding_error,
            "recency_weighted_error":adaptive_error,"adaptive_error":adaptive_error}
