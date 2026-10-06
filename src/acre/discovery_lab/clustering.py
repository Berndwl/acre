"""Small dependency-free clustering layer used by the frozen transfer test.

The algorithms are intentionally compact and deterministic.  The density
method is an HDBSCAN-style mutual-reachability hierarchy with a fixed minimum
cluster size; it is identified in manifests so it is never confused with the
third-party ``hdbscan`` implementation.
"""

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from typing import Dict, Iterable, List, Sequence, Tuple


Vector = Sequence[float]


def distance(a: Vector, b: Vector) -> float:
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def standardize(rows: List[List[float]]) -> List[List[float]]:
    if not rows:
        return []
    means = [sum(col) / len(rows) for col in zip(*rows)]
    stds = []
    for j, mean in enumerate(means):
        variance = sum((row[j] - mean) ** 2 for row in rows) / max(1, len(rows) - 1)
        stds.append(math.sqrt(variance) or 1.0)
    return [[(x - means[j]) / stds[j] for j, x in enumerate(row)] for row in rows]


def kmeans(rows: List[List[float]], k: int, seed: int, iterations: int = 60) -> List[int]:
    if not rows:
        return []
    rng = random.Random(seed)
    k = max(1, min(k, len(rows)))
    centers = [list(rows[i]) for i in rng.sample(range(len(rows)), k)]
    labels = [0] * len(rows)
    for _ in range(iterations):
        updated = [min(range(k), key=lambda c: distance(row, centers[c])) for row in rows]
        if updated == labels and _:
            break
        labels = updated
        for c in range(k):
            members = [row for row, label in zip(rows, labels) if label == c]
            if members:
                centers[c] = [sum(col) / len(members) for col in zip(*members)]
    return labels


def agglomerative(rows: List[List[float]], k: int) -> List[int]:
    if not rows:
        return []
    clusters: List[List[int]] = [[i] for i in range(len(rows))]
    while len(clusters) > max(1, k):
        best: Tuple[float, int, int] | None = None
        for i in range(len(clusters)):
            for j in range(i + 1, len(clusters)):
                # Average linkage is less brittle than single linkage here.
                d = sum(distance(rows[a], rows[b]) for a in clusters[i] for b in clusters[j]) / (len(clusters[i]) * len(clusters[j]))
                if best is None or d < best[0]:
                    best = (d, i, j)
        assert best is not None
        _, i, j = best
        clusters[i].extend(clusters.pop(j))
    labels = [-1] * len(rows)
    for label, members in enumerate(clusters):
        for index in members:
            labels[index] = label
    return labels


def hdbscan_style(rows: List[List[float]], min_cluster_size: int = 6, min_samples: int = 4) -> List[int]:
    """Cluster a mutual-reachability MST and mark small components as noise.

    This is a transparent HDBSCAN-style baseline, not a drop-in reimplementation
    of the external package.  The cut is selected from the largest normalized
    gap in MST weights, making the density threshold data-derived.
    """
    n = len(rows)
    if n == 0:
        return []
    if n < min_cluster_size:
        return [-1] * n
    pair = [[distance(rows[i], rows[j]) for j in range(n)] for i in range(n)]
    cores = [sorted(pair[i][j] for j in range(n) if j != i)[min(min_samples - 1, n - 2)] for i in range(n)]
    in_tree = {0}
    edges: List[Tuple[float, int, int]] = []
    while len(in_tree) < n:
        edge = min((max(cores[i], cores[j], pair[i][j]), i, j) for i in in_tree for j in range(n) if j not in in_tree)
        edges.append(edge)
        in_tree.add(edge[2])
    weights = sorted(w for w, _, _ in edges)
    gaps = [(weights[i + 1] - weights[i]) / max(weights[i], 1e-9) for i in range(len(weights) - 1)]
    cut = weights[gaps.index(max(gaps))] if gaps else weights[0]
    graph: Dict[int, List[int]] = defaultdict(list)
    for weight, a, b in edges:
        if weight <= cut:
            graph[a].append(b)
            graph[b].append(a)
    labels = [-1] * n
    label = 0
    for start in range(n):
        if labels[start] != -1:
            continue
        stack, component, seen = [start], [], {start}
        while stack:
            node = stack.pop(); component.append(node)
            for nxt in graph[node]:
                if nxt not in seen:
                    seen.add(nxt); stack.append(nxt)
        if len(component) >= min_cluster_size:
            for node in component:
                labels[node] = label
            label += 1
    return labels


def hdbscan_labels(rows: List[List[float]], min_cluster_size: int = 6, min_samples: int = 4) -> List[int]:
    """Use the established HDBSCAN implementation when installed.

    The transparent fallback keeps the dependency-free dashboard usable but is
    returned under a distinct method name by callers and cannot satisfy the
    external-HDBSCAN completion gate.
    """
    try:
        import hdbscan
        import numpy as np
        return [int(x) for x in hdbscan.HDBSCAN(min_cluster_size=min_cluster_size, min_samples=min_samples, prediction_data=False).fit_predict(np.asarray(rows, dtype=float))]
    except ImportError:
        return hdbscan_style(rows, min_cluster_size, min_samples)


def adjusted_rand_index(truth: Sequence[str], labels: Sequence[int]) -> float:
    """Adjusted Rand Index without importing evaluator labels into discovery."""
    n = len(truth)
    if n < 2:
        return 0.0
    table: Dict[Tuple[str, int], int] = Counter(zip(truth, labels))
    a = Counter(truth); b = Counter(labels)
    choose2 = lambda x: x * (x - 1) / 2
    index = sum(choose2(v) for v in table.values())
    expected = sum(choose2(v) for v in a.values()) * sum(choose2(v) for v in b.values()) / choose2(n)
    maximum = (sum(choose2(v) for v in a.values()) + sum(choose2(v) for v in b.values())) / 2
    return 0.0 if maximum == expected else (index - expected) / (maximum - expected)


def outlier_f1(truth: Sequence[str], labels: Sequence[int]) -> float:
    actual = [x == "rare_outlier" for x in truth]
    predicted = [x == -1 for x in labels]
    tp = sum(a and p for a, p in zip(actual, predicted))
    fp = sum((not a) and p for a, p in zip(actual, predicted))
    fn = sum(a and (not p) for a, p in zip(actual, predicted))
    return 0.0 if 2 * tp + fp + fn == 0 else 2 * tp / (2 * tp + fp + fn)


def relabel_stability(first: Sequence[int], second: Sequence[int]) -> float:
    # ARI is invariant to cluster identifier permutation.
    return adjusted_rand_index([str(x) for x in first], second)
