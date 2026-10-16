# ACRE Generative UI Implementation Readiness & Integration Guide

**Target Audience:** Software Engineers, UI Architects, and Systems Integrators  
**Version:** 7.0-GA Freeze  
**Minimum Requirements:** Python 3.10+, PyTorch 2.0+ (CPU or CUDA 12+)  
**Recommended Workstation:** 8+ Core CPU, 16 GB RAM, Optional NVIDIA RTX GPU (4+ GB VRAM)  

---

## 1. Quickstart: 5-Minute End-to-End Integration

Below is a complete, standalone Python implementation demonstrating how to process arbitrary natural-language requests into typed, renderable UI scene graphs and handle multi-turn conversational corrections.

```python
"""Minimal runnable example for ACRE Generative UI integration."""

from acre.structured_semantics.canonical_graph import ActionPolarity, ExecutionPolicy
from acre.structured_semantics.pipeline_v6 import StructuredSemanticsPipelineV6

def run_acre_genui_demo():
    # 1. Initialize the frozen structured semantic pipeline
    pipeline = StructuredSemanticsPipelineV6()

    # 2. Turn 1: Initial natural-language request (English)
    user_prompt_1 = "Schedule a meeting with David on Friday at 15:30 and remind me 15m before"
    print(f"\n--- Turn 1 Input: '{user_prompt_1}' ---")
    
    result_1 = pipeline.process(user_prompt_1)
    
    print(f"Bound Components: {result_1.components}")
    print(f"Props Extracted:  {result_1.props_per_component}")
    print(f"Action Polarity:  {result_1.action_polarity.value}")
    print(f"Execution Policy: {result_1.execution_policy.value}")
    print(f"DAG Valid:        {result_1.scene_graph.validate_dag()}")
    print(f"Total Latency:    {result_1.total_latency_ms:.2f} ms")

    # 3. Turn 2: Conversational correction (reassign attendee & update reminder offset)
    user_prompt_2 = "Actually change attendee from David to Sarah and remind me 30 minutes before"
    print(f"\n--- Turn 2 Input (Correction): '{user_prompt_2}' ---")
    
    result_2 = pipeline.process(
        user_prompt_2,
        prior_graph=result_1.canonical_graph,  # Pass previous state to preserve unaffected slots
    )
    
    print(f"Bound Components: {result_2.components}")
    print(f"Props Extracted:  {result_2.props_per_component}")
    print(f"Action Polarity:  {result_2.action_polarity.value}")
    print(f"Preserved Slots:  Time={result_2.props_per_component.get('calendar_event_card', {}).get('time')}")
    print(f"Updated Slots:    Person={result_2.props_per_component.get('calendar_event_card', {}).get('person')}, Offset={result_2.props_per_component.get('reminder_card', {}).get('offset')}")
    print(f"DAG Valid:        {result_2.scene_graph.validate_dag()}")
    print(f"Total Latency:    {result_2.total_latency_ms:.2f} ms")

if __name__ == "__main__":
    run_acre_genui_demo()
```

---

## 2. Registering Custom UI Components (Zero-Parser Extensibility)

To introduce a new domain card (e.g. an IoT Smart Light or EV Charging Card) without altering pipeline code or retraining embeddings:

```python
from acre.final_validation.unseen_components_phase7 import ZeroParserSchemaGrounder
from acre.intent_aware_ui.component_catalog import ActionMode, ComponentPropContract, ComponentSchema

# Define declarative schema
EV_CHARGING_SCHEMA = ComponentSchema(
    id="ev_charging_card",
    title="Electric Vehicle Charging Session",
    category="automotive_iot",
    semantic_description="Controls and monitors electric vehicle charging, target charge percentage, and departure schedule.",
    supported_intents=["charge_ev", "charge_car", "opladen", "recharge", "充電"],
    supported_actions=[ActionMode.VIEW, ActionMode.PREVIEW, ActionMode.COMMIT],
    props={
        "target_soc_percent": ComponentPropContract(name="target_soc_percent", expected_type="int", required=True),
        "departure_time": ComponentPropContract(name="departure_time", expected_type="str", required=False),
        "vehicle_id": ComponentPropContract(name="vehicle_id", expected_type="str", required=False),
    },
)

# Register with grounder
grounder = ZeroParserSchemaGrounder(schemas={"ev_charging_card": EV_CHARGING_SCHEMA})
```

---

## 3. Frontend Integration: Rendering SceneGraph in Web Applications

The generated `SceneGraph` can be serialized to JSON and consumed directly by frontend component registries (React, Vue, or Web Components):

```typescript
// TypeScript React Consumer Example
interface SceneNode {
  id: string;
  node_type: 'COMPONENT' | 'CONTAINER';
  component_id: string;
  data: Record<string, any>;
  properties: Record<string, any>;
}

interface SceneGraphPayload {
  graph_id: string;
  nodes: Record<string, SceneNode>;
  edges: Array<{ source_id: string; target_id: string; edge_type: string }>;
}

export function ACRESceneRenderer({ sceneGraph }: { sceneGraph: SceneGraphPayload }) {
  const componentNodes = Object.values(sceneGraph.nodes).filter(
    (n) => n.node_type === 'COMPONENT'
  );

  return (
    <div className="acre-scene-container grid gap-4 p-4">
      {componentNodes.map((node) => {
        const Component = COMPONENT_REGISTRY[node.component_id] || FallbackCard;
        return <Component key={node.id} {...node.properties} />;
      })}
    </div>
  );
}
```

---

## 4. Production Deployment Checklist

1. **Hardware Allocation:**
   - For ultra-low resource environments (embedded, microservices): Run CPU-native fast-path (0.3 ms latency, 0 MB VRAM).
   - For high-concurrency enterprise clusters: Enable EmbeddingGemma 2 GPU inference with batching.
2. **Session Context Management:**
   - Store serialized `CanonicalSemanticGraph.to_dict()` in Redis or session memory with a 15-minute TTL.
   - Supply `prior_graph` on subsequent requests to provide non-destructive conversational corrections.
3. **Safety & Policy Enforcement:**
   - Inspect `result.execution_policy` before executing database commits or external API triggers.
   - For `ExecutionPolicy.PREVIEW_DRAFT`, render the UI in draft state with an explicit user confirmation button.
   - For `ExecutionPolicy.SUPPRESS_REJECT`, suppress external side effects and display the cancellation notice.
