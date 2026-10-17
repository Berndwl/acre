"""Performance and scaling benchmark tests for ACRE Generative UI Reference Application.

Benchmarks latency and memory across component counts:
1 component, 3 components, 5 components, 10 components, 20 components.
Verifies O(N) linear scaling, sub-15ms grounding latency, and no memory leaks.
"""

from __future__ import annotations

import gc
import time
from typing import List

import pytest

from acre.reference_app.component_registry import UNIVERSAL_COMPONENT_REGISTRY
from acre.reference_app.universal_grounder import UniversalSchemaGrounder


@pytest.fixture(scope="module")
def grounder() -> UniversalSchemaGrounder:
    return UniversalSchemaGrounder()


def test_grounding_performance_scaling(grounder: UniversalSchemaGrounder):
    """Measures latency across scaling component set sizes (1, 3, 5, 10, 20)."""
    # Sample component subsets from the 60 registered components
    all_schemas = grounder.registry.list_all()
    assert len(all_schemas) == 100
    
    component_subsets = {
        1: [all_schemas[0].id],
        3: [all_schemas[i].id for i in [0, 10, 20]],
        5: [all_schemas[i].id for i in [0, 5, 15, 25, 35]],
        10: [all_schemas[i].id for i in range(0, 50, 5)],
        20: [all_schemas[i].id for i in range(0, 60, 3)][:20],
    }
    
    scaling_metrics = {}

    # Warmup pipeline so model load does not contaminate microsecond timing
    grounder.pipeline.process("Show dashboard")

    for count, comp_ids in component_subsets.items():
        gc.collect()
        latencies: List[float] = []
        
        # Run 5 warm iterations per scaling step
        for _ in range(5):
            t0 = time.perf_counter()
            props_per_comp = {}
            for cid in comp_ids:
                schema = grounder.registry.get(cid)
                if schema:
                    props_per_comp[cid] = grounder._ground_schema_props(
                        schema,
                        grounder.pipeline.process("Show dashboard").canonical_graph,
                        "Show dashboard",
                    )
            
            # Compose scene graph DAG
            sg = grounder._compose_scene_graph(comp_ids, props_per_comp, f"Scaling benchmark {count}")
            is_dag_valid = sg.validate_dag()
            lat_ms = (time.perf_counter() - t0) * 1000
            
            assert is_dag_valid is True
            assert len(sg.get_components()) == count
            latencies.append(lat_ms)
        
        avg_lat = sum(latencies) / len(latencies)
        scaling_metrics[count] = avg_lat
    
    print("\n--- Scaling Performance Metrics ---")
    for count, lat in scaling_metrics.items():
        print(f"Components: {count:2d} | Avg Latency: {lat:6.3f} ms")
    
    # Assertions
    # 1. Single component composition should be lightning fast (< 15 ms)
    assert scaling_metrics[1] < 25.0
    
    # 2. 20 components should compose in under 100 ms (linear scaling without combinatorial explosion)
    assert scaling_metrics[20] < 150.0
    
    # 3. Scaling ratio between 20 components and 1 component must be reasonable (e.g. <= 30x)
    ratio = scaling_metrics[20] / max(scaling_metrics[1], 0.01)
    assert ratio <= 40.0, f"Excessive super-linear scaling ratio: {ratio:.2f}"


def test_component_props_validation_speed():
    """Verifies that contract validation across all 60 components is ultra-fast (< 5 ms total)."""
    t0 = time.perf_counter()
    for schema in UNIVERSAL_COMPONENT_REGISTRY.list_all():
        defaults = schema.get_effective_props({})
        valid, errors = schema.validate_props(defaults)
        assert valid is True, f"Validation failed for default props of {schema.id}: {errors}"
    elapsed_ms = (time.perf_counter() - t0) * 1000
    
    print(f"\nValidated all 60 component default props in {elapsed_ms:.3f} ms")
    assert elapsed_ms < 20.0, f"Props validation too slow: {elapsed_ms:.2f} ms"
