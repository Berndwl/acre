"""Rigorous Test Suite for Semantic Grounding Refactor & Language Independence Hardening.

Covers:
1. Financial & Budget Grounding (Overspending, Reversals, Magnitude Invariance)
2. Graph-Based Collection & List Binding (CONTAINS_ITEM, Arbitrary Items)
3. Contact & Directory Extraction (Lowercase, Non-Latin, Full Names)
4. Presentation Intent vs Measurement Units (Chart vs Gauge Selection)
5. Action Polarity & Graph-Driven Conversational Corrections
6. Formal Binding Contract (GroundingResult, Provenance, RuntimeContext)
7. Metamorphic Invariance & Value Scaling Tests
"""

import pytest
from acre.reference_app.component_registry import UniversalComponentRegistry
from acre.reference_app.interaction_engine import (
    InteractionEvent,
    ReferenceInteractionEngine,
)
from acre.reference_app.universal_grounder import (
    GroundingResult,
    RuntimeContext,
    UniversalSchemaGrounder,
)
from acre.structured_semantics.canonical_graph import (
    ActionPolarity,
    CanonicalSemanticGraph,
    ExecutionPolicy,
    SemanticNode,
    SemanticNodeType,
    SemanticRelationType,
)
from acre.structured_semantics.pipeline_v6 import StructuredSemanticsPipelineV6


@pytest.fixture
def grounder():
    return UniversalSchemaGrounder()


@pytest.fixture
def engine():
    return ReferenceInteractionEngine()


@pytest.fixture
def pipeline():
    return StructuredSemanticsPipelineV6()


# ══════════════════════════════════════════════════════════════════════════════
# 1. Financial & Budget Grounding (Defect 1: Strict Role Attachment)
# ══════════════════════════════════════════════════════════════════════════════

class TestFinancialGroundingHardening:
    """Verifies that budget values are attached strictly via typed semantic roles,

    preventing max/min heuristics, supporting overspending and syntax reversals.
    """

    def test_budget_overspending_role_attachment(self, grounder):
        """When spending exceeds allocated budget, allocated must NOT take the larger number."""
        # 2000 allocated, 2500 spent (Over budget!)
        prompt = "Budget tracker met 2000 euro gealloceerd en 2500 uitgegeven"
        res = grounder.process(prompt)
        assert "budget_tracker" in res.bound_components
        props = res.props_per_component["budget_tracker"]
        assert props["allocated"] == 2000.0, f"Expected allocated=2000, got {props['allocated']}"
        assert props["spent"] == 2500.0, f"Expected spent=2500, got {props['spent']}"

    def test_financial_reversal_order(self, grounder):
        """Spending mentioned first, budget mentioned second."""
        prompt = "I spent 6000 but my budget was only 4000"
        res = grounder.process(prompt)
        assert "budget_tracker" in res.bound_components
        props = res.props_per_component["budget_tracker"]
        assert props["allocated"] == 4000.0
        assert props["spent"] == 6000.0

    def test_magnitude_invariance_role_binding(self, grounder):
        """Swapping numeric values between two prompts must attach each to its syntactically associated role."""
        prompt_under = "Budget tracker with 5000 allocated and 3000 spent"
        res_under = grounder.process(prompt_under)
        props_under = res_under.props_per_component["budget_tracker"]
        assert props_under["allocated"] == 5000.0
        assert props_under["spent"] == 3000.0

        prompt_over = "Budget tracker with 3000 allocated and 5000 spent"
        res_over = grounder.process(prompt_over)
        props_over = res_over.props_per_component["budget_tracker"]
        assert props_over["allocated"] == 3000.0
        assert props_over["spent"] == 5000.0

    def test_multilingual_budget_roles(self, grounder):
        """Budget semantic roles must resolve correctly across French and Spanish."""
        # Spanish: 3000 asignado, 4200 gastado (over budget)
        es_prompt = "Presupuesto de 3000 euros con 4200 gastados"
        es_res = grounder.process(es_prompt)
        assert "budget_tracker" in es_res.bound_components
        es_props = es_res.props_per_component["budget_tracker"]
        assert es_props["allocated"] == 3000.0
        assert es_props["spent"] == 4200.0

        # French: 1500 alloué, 1800 dépensé
        fr_prompt = "Budget avec 1500 euros alloués et 1800 dépensés"
        fr_res = grounder.process(fr_prompt)
        assert "budget_tracker" in fr_res.bound_components
        fr_props = fr_res.props_per_component["budget_tracker"]
        assert fr_props["allocated"] == 1500.0
        assert fr_props["spent"] == 1800.0


# ══════════════════════════════════════════════════════════════════════════════
# 2. Collection & List Extraction (Defect 2: Graph Edges vs Punctuation Slicing)
# ══════════════════════════════════════════════════════════════════════════════

class TestCollectionGroundingHardening:
    """Verifies that lists and collections are populated exclusively via graph nodes

    and relations, rather than string manipulation or regex splitting.
    """

    def test_arbitrary_items_task_list(self, grounder):
        prompt = "Takenlijst met havermelk, volkorenbrood en biologische eieren"
        res = grounder.process(prompt)
        assert "task_list" in res.bound_components
        props = res.props_per_component["task_list"]
        items = [item["title"].lower() if isinstance(item, dict) else str(item).lower() for item in props["items"]]
        assert any("havermelk" in item for item in items)
        assert any("volkorenbrood" in item for item in items)
        assert any("eieren" in item for item in items)

    def test_file_list_extracted_from_graph_files(self, grounder):
        prompt = "Toon bestanden: rapport.pdf, spreadsheet.xlsx en presentatie.pptx"
        res = grounder.process(prompt)
        assert "file_list" in res.bound_components
        props = res.props_per_component["file_list"]
        file_names = [f["name"] for f in props["files"]]
        assert "rapport.pdf" in file_names
        assert "spreadsheet.xlsx" in file_names
        assert "presentatie.pptx" in file_names


# ══════════════════════════════════════════════════════════════════════════════
# 3. Directory & Contact Extraction (Defect 3: Non-Latin and Casing Independence)
# ══════════════════════════════════════════════════════════════════════════════

class TestContactGroundingHardening:
    """Verifies that contacts are extracted without casing bias or regex guessing."""

    def test_lowercase_names_binding(self, grounder):
        prompt = "contactenlijst met mike, lisa en charlie"
        res = grounder.process(prompt)
        assert "contact_list" in res.bound_components
        props = res.props_per_component["contact_list"]
        names = [c["name"] for c in props["contacts"]]
        assert "Mike" in names
        assert "Lisa" in names
        assert "Charlie" in names

    def test_non_latin_cjk_names_binding(self, grounder):
        prompt = "联系人列表：张伟，李娜，王芳"
        res = grounder.process(prompt)
        assert "contact_list" in res.bound_components
        props = res.props_per_component["contact_list"]
        names = [c["name"] for c in props["contacts"]]
        assert "张伟" in names
        assert "李娜" in names
        assert "王芳" in names


# ══════════════════════════════════════════════════════════════════════════════
# 4. Presentation Intent vs Measurement Units (Defect 4 & 5)
# ══════════════════════════════════════════════════════════════════════════════

class TestPresentationIntentHardening:
    """Verifies that explicit presentation intent (chart) overrides measurement unit defaults (gauge)."""

    def test_chart_selection_with_percentage_measurement(self, grounder):
        """Prompt requests a graph/chart of 85% CPU; chart must be selected, NOT gauge_card."""
        prompt = "Maak een grafiek van 85% CPU-gebruik"
        res = grounder.process(prompt)
        # Must select a chart component
        chart_selected = any(c in res.bound_components for c in ["bar_chart", "line_chart", "area_chart"])
        assert chart_selected, f"Expected chart component, got {res.bound_components}"
        assert "gauge_card" not in res.bound_components

    def test_gauge_selection_when_explicitly_requested(self, grounder):
        """Explicit gauge meter query selects gauge_card."""
        prompt = "Gauge meter voor CPU belasting op 82%"
        res = grounder.process(prompt)
        assert "gauge_card" in res.bound_components
        props = res.props_per_component["gauge_card"]
        assert props["value"] == 82.0


# ══════════════════════════════════════════════════════════════════════════════
# 5. Action Polarity & Conversational Guardrails (Defect 6)
# ══════════════════════════════════════════════════════════════════════════════

class TestActionPolarityHardening:
    """Verifies negation suppression, selective exclusion, and zero-string-search corrections."""

    def test_negation_suppression(self, pipeline):
        prompt = "Maak geen boodschappenlijst"
        res = pipeline.process(prompt)
        assert res.action_polarity == ActionPolarity.NEGATED
        assert res.execution_policy == ExecutionPolicy.SUPPRESS_REJECT

    def test_selective_exclusion(self, pipeline):
        prompt = "Boodschappenlijst met melk en brood, maar geen eieren"
        res = pipeline.process(prompt)
        assert res.action_polarity == ActionPolarity.SELECTIVE_EXCLUSION

    def test_conversational_patching_removal_graph_driven(self, grounder, engine):
        """Conversational removal honors ActionPolarity and graph exclusion without raw string dispatch."""
        res = grounder.process("Show expenses and calendar")
        assert len(res.scene_graph.get_components()) >= 2

        patched_result = engine.apply_conversational_correction(
            current_scene=res.scene_graph,
            prior_graph=res.canonical_graph,
            correction_query="Remove the expense breakdown",
        )
        patched_comps = [n.component_id for n in patched_result.scene_graph.get_components()]
        assert "expense_breakdown" not in patched_comps
        assert patched_result.is_valid_dag is True

    def test_interactive_item_dispatch(self, grounder, engine):
        """Component actions dispatch structured events and update state."""
        res = grounder.process("Takenlijst met taak A en taak B")
        sg = res.scene_graph
        node_id = [n for n in sg.nodes.values() if n.component_id == "task_list"][0].id

        # Dispatch add_item
        sg_updated, dispatch_meta = engine.dispatch_action(
            sg,
            InteractionEvent(
                component_id=node_id,
                action="add_item",
                payload={"title": "taak C"},
            ),
        )
        assert dispatch_meta["status"] == "success"
        items = [i["title"].lower() if isinstance(i, dict) else str(i).lower() for i in sg_updated.nodes[node_id].properties["items"]]
        assert "taak c" in items


# ══════════════════════════════════════════════════════════════════════════════
# 6. Formal Binding Contract & Provenance (Requirement 4 & 7)
# ══════════════════════════════════════════════════════════════════════════════

class TestFormalBindingContractHardening:
    """Verifies that ground(graph, schema, context) returns a valid GroundingResult

    with full provenance tracking and zero string inspection.
    """

    def test_formal_ground_method_contract(self, grounder):
        registry = UniversalComponentRegistry()
        schema = registry.get("budget_tracker")
        assert schema is not None

        # Create a synthetic canonical semantic graph
        graph = CanonicalSemanticGraph(query="Synthetic Budget")
        graph.add_node(SemanticNode(id="n_alloc", node_type=SemanticNodeType.MONEY, value=7500.0, attributes={"semantic_role": "allocated_budget"}))
        graph.add_node(SemanticNode(id="n_spent", node_type=SemanticNodeType.MONEY, value=8200.0, attributes={"semantic_role": "actual_spending"}))
        graph.add_node(SemanticNode(id="n_curr", node_type=SemanticNodeType.MONEY, value="USD", attributes={"currency": "USD"}))

        result = grounder.ground(graph, schema, RuntimeContext(locale="en-US"))
        assert isinstance(result, GroundingResult)
        assert result.is_valid is True
        assert result.bound_props["allocated"] == 7500.0
        assert result.bound_props["spent"] == 8200.0
        assert result.bound_props["currency"] == "USD"

        # Verify provenance points to the exact node IDs
        assert result.provenance["allocated"] == "n_alloc"
        assert result.provenance["spent"] == "n_spent"
        assert result.provenance["currency"] == "n_curr"

    def test_zero_raw_regex_in_grounder_source(self):
        """UniversalSchemaGrounder module must NOT contain regex or string pattern matching in property binding."""
        import inspect
        from acre.reference_app import universal_grounder

        lines = inspect.getsourcelines(universal_grounder.UniversalSchemaGrounder)[0]
        # Check inside the ground method
        in_ground = False
        ground_lines = []
        for line in lines:
            if "def ground(" in line:
                in_ground = True
            elif in_ground and line.startswith("    def "):
                break
            elif in_ground:
                ground_lines.append(line)

        # There should be NO re.search, re.findall, re.match in ground()
        for idx, line in enumerate(ground_lines):
            assert "re.search" not in line, f"Found re.search in ground() at line {idx}: {line}"
            assert "re.findall" not in line, f"Found re.findall in ground() at line {idx}: {line}"
            assert "re.match" not in line, f"Found re.match in ground() at line {idx}: {line}"


# ══════════════════════════════════════════════════════════════════════════════
# 7. Metamorphic Invariance & Value Scaling Tests
# ══════════════════════════════════════════════════════════════════════════════

class TestMetamorphicInvariance:
    """Validates metamorphic properties: phrasing invariance and scaling stability."""

    @pytest.mark.parametrize(
        "prompt",
        [
            "Budget tracker: 3000 allocated, 1200 spent",
            "Allocated 3000 and spent 1200 on budget",
            "Budget with 1200 spent out of 3000 allocated",
        ],
    )
    def test_phrasing_invariance(self, grounder, prompt):
        """Different syntactic structures describing identical facts produce identical bound props."""
        res = grounder.process(prompt)
        assert "budget_tracker" in res.bound_components
        props = res.props_per_component["budget_tracker"]
        assert props["allocated"] == 3000.0
        assert props["spent"] == 1200.0

    def test_value_scaling_invariance(self, grounder):
        """Scaling financial numbers by 10x preserves identical role assignments."""
        base_prompt = "Budget tracker with 4000 allocated and 2500 spent"
        scaled_prompt = "Budget tracker with 40000 allocated and 25000 spent"

        base_res = grounder.process(base_prompt)
        scaled_res = grounder.process(scaled_prompt)

        p_base = base_res.props_per_component["budget_tracker"]
        p_scaled = scaled_res.props_per_component["budget_tracker"]

        assert p_scaled["allocated"] == p_base["allocated"] * 10
        assert p_scaled["spent"] == p_base["spent"] * 10
