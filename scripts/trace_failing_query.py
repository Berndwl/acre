import json
from acre.structured_semantics.pipeline_v6 import StructuredSemanticsPipelineV6
from acre.reference_app.universal_grounder import UNIVERSAL_GROUNDER

pipeline = StructuredSemanticsPipelineV6()

def trace(q):
    print(f"\n{'='*70}\nTRACE QUERY: {q}\n{'='*70}")
    res = pipeline.process(q)
    print(f"Action Polarity: {res.action_polarity}")
    print(f"Execution Policy: {res.execution_policy}")
    print(f"Intents: {res.intents}")
    print(f"Components: {res.components}")
    print("\nNODES in Canonical Graph:")
    for nid, node in res.canonical_graph.nodes.items():
        print(f"  [{node.node_type.value}] {nid}: value={repr(node.value)}, raw_text={repr(node.raw_text)}, attributes={node.attributes}, prov={node.provenance}")
    print("\nEDGES in Canonical Graph:")
    for edge in res.canonical_graph.edges:
        print(f"  {edge.source} --({edge.relation.value})--> {edge.target} ({edge.attributes})")

    # Grounder
    g_res = UNIVERSAL_GROUNDER.process(q)
    print("\nGROUNDER RESULT:")
    print(f"Bound Components: {g_res.bound_components}")
    for cid, props in g_res.props_per_component.items():
        print(f"  Component '{cid}':")
        print(f"    Props: {json.dumps(props, indent=6)}")
        if cid in g_res.grounding_results:
            print(f"    Provenance: {g_res.grounding_results[cid].field_provenance}")

trace("Show my tasks for today, which are household tasks like cleaning, cooking")
trace("Create a task list for today with cleaning and cooking.")
