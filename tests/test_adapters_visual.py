"""Tests for ACRE Adapters: Visual Perception & Schema Extractor."""

import pytest
from src.acre.adapters.visual import (
    AnisotropicSpectralState,
    BoundingBox,
    BoxGabrielSpectralEngine,
    BoxGabrielTopology,
    VisualElement,
    UniversalPrimitiveType,
    TargetFieldContract,
    VisualPolicyAction,
    VisualExtractionDecision,
    VisualExtractionReport,
    UniversalTypeParser,
    SpatialLayoutEngine,
    VisualSchemaExtractor,
    REAL_ESTATE_SCHEMA,
)
from src.acre.core.statuses import EpistemicStatus


def test_bounding_box_geometry():
    box_a = BoundingBox(x=10, y=20, width=100, height=50)
    box_b = BoundingBox(x=50, y=40, width=80, height=60)
    box_c = BoundingBox(x=500, y=500, width=50, height=50)

    assert box_a.area == 5000.0
    assert box_a.center_x == 60.0
    assert box_a.center_y == 45.0
    assert box_a.intersects(box_b) is True
    assert box_a.intersects(box_c) is False
    assert box_a.euclidean_distance(box_c) > 400.0


def test_universal_primitive_types():
    parser = UniversalTypeParser

    # Currency
    assert parser.evaluate_type_compatibility("€ 1.250,- per maand", UniversalPrimitiveType.CURRENCY) == 1.0
    assert parser.evaluate_type_compatibility("500 euro", UniversalPrimitiveType.CURRENCY) == 1.0
    assert parser.evaluate_type_compatibility("$150,000", UniversalPrimitiveType.CURRENCY) == 1.0
    # Negative cases
    assert parser.evaluate_type_compatibility("Te huur", UniversalPrimitiveType.CURRENCY) == 0.0
    assert parser.evaluate_type_compatibility("Vrijstaand woonhuis", UniversalPrimitiveType.CURRENCY) == 0.0

    # Area
    assert parser.evaluate_type_compatibility("85 m²", UniversalPrimitiveType.AREA) == 1.0
    assert parser.evaluate_type_compatibility("120 m2 woonoppervlakte", UniversalPrimitiveType.AREA) == 1.0
    assert parser.evaluate_type_compatibility("aan de IJssel", UniversalPrimitiveType.AREA) == 0.0

    # Rating code
    assert parser.evaluate_type_compatibility("Energielabel A+++", UniversalPrimitiveType.RATING_CODE) == 1.0
    assert parser.evaluate_type_compatibility("B", UniversalPrimitiveType.RATING_CODE) == 1.0
    assert parser.evaluate_type_compatibility("Prachtig uitzicht", UniversalPrimitiveType.RATING_CODE) == 0.0

    # Year
    assert parser.evaluate_type_compatibility("Bouwjaar 1930", UniversalPrimitiveType.YEAR) == 1.0
    assert parser.evaluate_type_compatibility("2021", UniversalPrimitiveType.YEAR) == 1.0
    assert parser.evaluate_type_compatibility("Geen jaartal", UniversalPrimitiveType.YEAR) == 0.0

    # Address
    assert parser.evaluate_type_compatibility("Papenstraat 26 7411 ND Deventer", UniversalPrimitiveType.ADDRESS) == 1.0
    assert parser.evaluate_type_compatibility("Keizersgracht 100", UniversalPrimitiveType.ADDRESS) == 1.0


def test_spatial_proximity():
    engine = SpatialLayoutEngine()
    label_box = BoundingBox(x=100, y=100, width=80, height=20)
    value_box_right = BoundingBox(x=190, y=100, width=60, height=20)
    value_box_far = BoundingBox(x=800, y=800, width=60, height=20)

    score_near = engine.compute_proximity_score(label_box, value_box_right)
    score_far = engine.compute_proximity_score(label_box, value_box_far)

    assert score_near > 0.6
    assert score_far < 0.1
    assert score_near > score_far


def test_visual_schema_extractor_card_extraction():
    # Simulate a realistic visual real estate card (e.g. similar to Ijsselwonen or Funda)
    elements = [
        VisualElement(
            id="el_0",
            tag="h2",
            text="Papenstraat 26 7411 ND Deventer",
            bbox=BoundingBox(x=100, y=50, width=350, height=30),
        ),
        VisualElement(
            id="el_1",
            tag="span",
            text="Te huur",
            bbox=BoundingBox(x=100, y=90, width=60, height=20),
        ),
        VisualElement(
            id="el_2",
            tag="span",
            text="€ 125,-",
            bbox=BoundingBox(x=170, y=90, width=70, height=20),
        ),
        VisualElement(
            id="el_3",
            tag="span",
            text="50 m²",
            bbox=BoundingBox(x=250, y=90, width=60, height=20),
        ),
        VisualElement(
            id="el_4",
            tag="p",
            text="Prachtig studio appartement in het hart van Deventer aan de IJssel.",
            bbox=BoundingBox(x=100, y=130, width=400, height=50),
        ),
    ]

    extractor = VisualSchemaExtractor(use_spatial=True, use_embeddings=False)
    report = extractor.extract(elements, schema=REAL_ESTATE_SCHEMA, document_uri="https://example.com/listing")

    assert report.total_elements == 5
    fields = report.fields

    # Vraagprijs MUST NOT be "Te huur"! It must be "€ 125,-"
    assert "€ 125" in fields["vraagprijs"].value
    assert fields["vraagprijs"].policy_action in [VisualPolicyAction.EXECUTE, VisualPolicyAction.CLARIFY]

    # Woonoppervlakte MUST be "50 m²", NOT "aan de IJssel"
    assert "50" in fields["woonoppervlakte"].value
    assert "m²" in fields["woonoppervlakte"].value or "m2" in fields["woonoppervlakte"].value

    # Adres MUST be the full address
    assert "Papenstraat 26 7411 ND Deventer" in fields["adres"].value
    assert fields["adres"].policy_action == VisualPolicyAction.EXECUTE

    # Energielabel was NOT on this card -> Must ESCALATE without hallucination!
    assert fields["energielabel"].policy_action == VisualPolicyAction.ESCALATE
    assert fields["energielabel"].epistemic_status == EpistemicStatus.UNRESOLVED
    assert "Niet aangetroffen" in fields["energielabel"].value

    # Report serialization
    report_dict = report.to_dict()
    assert report_dict["document_uri"] == "https://example.com/listing"
    assert report_dict["summary"]["total_fields"] == len(REAL_ESTATE_SCHEMA)
    assert report_dict["summary"]["escalate"] >= 1


def test_box_gabriel_table_diagonal_elimination():
    """Verifies that Box-Aware Gabriel filtering eliminates 2x2 diagonal cross-edges."""
    elements = [
        # Row 0: Header Excl. BTW + Bedrag € 100,00
        VisualElement("v0", "td", "Totaal Excl. BTW", BoundingBox(x=100, y=500, width=150, height=25)),
        VisualElement("v1", "td", "Totaal Incl. BTW", BoundingBox(x=100, y=540, width=150, height=25)),
        VisualElement("v2", "th", "Bedrag", BoundingBox(x=300, y=400, width=80, height=25)),
        VisualElement("v3", "td", "€ 100,00", BoundingBox(x=300, y=500, width=80, height=25)),
        VisualElement("v4", "td", "€ 121,00", BoundingBox(x=300, y=540, width=80, height=25)),
    ]

    engine = BoxGabrielSpectralEngine()
    topo = engine.build_topology(elements)

    # Orthogonal row edges (0, 3) and (1, 4) and column edges (0, 1), (2, 3), (3, 4) must survive
    assert (0, 3) in topo.gabriel_edges
    assert (1, 4) in topo.gabriel_edges
    assert (0, 1) in topo.gabriel_edges
    assert (3, 4) in topo.gabriel_edges

    # Diagonal cross-edges (0, 4) and (1, 3) MUST be eliminated by pi/2 Gabriel circle rule!
    assert (0, 4) not in topo.gabriel_edges
    assert (1, 3) not in topo.gabriel_edges


def test_anisotropic_spectral_diffusion_solves_permutation_blindness():
    """Verifies that decoupled horizontal/vertical Bessel-Chebyshev diffusion resolves table permutation blindness."""
    import numpy as np

    elements = [
        VisualElement("v0", "td", "Totaal Excl. BTW", BoundingBox(x=100, y=500, width=150, height=25)),
        VisualElement("v1", "td", "Totaal Incl. BTW", BoundingBox(x=100, y=540, width=150, height=25)),
        VisualElement("v2", "th", "Bedrag", BoundingBox(x=300, y=400, width=80, height=25)),
        VisualElement("v3", "td", "€ 100,00", BoundingBox(x=300, y=500, width=80, height=25)),
        VisualElement("v4", "td", "€ 121,00", BoundingBox(x=300, y=540, width=80, height=25)),
    ]

    # Orthogonal synthetic 256d basis vectors for [Excl, Incl, Bedrag, Val]
    X_0 = np.zeros((5, 256), dtype=np.float32)
    X_0[0, 0] = 1.0  # Excl. BTW
    X_0[1, 1] = 1.0  # Incl. BTW
    X_0[2, 2] = 1.0  # Bedrag
    X_0[3, 3] = 1.0  # € 100,00 (generic currency signal)
    X_0[4, 3] = 1.0  # € 121,00 (generic currency signal)

    engine = BoxGabrielSpectralEngine(diffusion_time_x=1.0, diffusion_time_y=1.0, chebyshev_order=3)
    state = engine.diffuse(elements, X_0, use_source_gating=True)

    q_excl = X_0[0]
    q_incl = X_0[1]
    q_col = X_0[2]

    # Cell v3 (€ 100,00 on Row 0) must resonate strongly with q_excl, while v4 (€ 121,00 on Row 1) resonates with q_incl
    score_v3_excl = engine.score_cell_resonance(state, 3, row_query_vec=q_excl, col_query_vec=q_col)
    score_v4_excl = engine.score_cell_resonance(state, 4, row_query_vec=q_excl, col_query_vec=q_col)

    score_v3_incl = engine.score_cell_resonance(state, 3, row_query_vec=q_incl, col_query_vec=q_col)
    score_v4_incl = engine.score_cell_resonance(state, 4, row_query_vec=q_incl, col_query_vec=q_col)

    assert score_v3_excl > score_v4_excl + 0.15
    assert score_v4_incl > score_v3_incl + 0.15

    # Now permute the vertical coordinates of v3 and v4 (swap rows) -> equivariance check!
    elements_swapped = [
        elements[0],
        elements[1],
        elements[2],
        VisualElement("v3", "td", "€ 100,00", BoundingBox(x=300, y=540, width=80, height=25)),
        VisualElement("v4", "td", "€ 121,00", BoundingBox(x=300, y=500, width=80, height=25)),
    ]
    state_swapped = engine.diffuse(elements_swapped, X_0, use_source_gating=True)
    score_v3_excl_swapped = engine.score_cell_resonance(state_swapped, 3, row_query_vec=q_excl, col_query_vec=q_col)
    score_v4_excl_swapped = engine.score_cell_resonance(state_swapped, 4, row_query_vec=q_excl, col_query_vec=q_col)

    assert score_v4_excl_swapped > score_v3_excl_swapped + 0.15
    assert abs(score_v4_excl_swapped - score_v3_excl) < 1e-5

