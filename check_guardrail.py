import sys
sys.stdout.reconfigure(encoding="utf-8")
from acre.universal_semantic.pipeline_v5 import UniversalSemanticPipelineV5

pipeline = UniversalSemanticPipelineV5()
pipeline.warm_up()

for label, q in [
    ("NL-06 Negation", "Ik wil absoluut geen agenda of afspraken zien"),
    ("NL-07 Correction", "Nee, 13:30 is de herinneringstijd, niet het starttijdstip van de afspraak"),
    ("NL-01 Normal", "Verjaardag Mike vrijdag om 13:30"),
]:
    res = pipeline.guardrail.evaluate(q)
    print(f"{label:16s} -> is_neg={res.is_negated}, is_cor={res.is_correction}, rec={res.recommended_action}")
