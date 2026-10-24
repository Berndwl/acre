"""The model selects a template; only checked source values become data prose."""
from typing import Literal

from .contracts import Contract
from .live_presentations import intent, project


class NarrativeChoice(Contract):
    style: Literal['overview', 'extrema', 'metrics']


SYSTEM = 'Kies alleen een uitlegvariant. overview=kort overzicht; extrema=hoogste en laagste groep; metrics=jaartotalen of gemiddelden. Geef uitsluitend JSON met style. Geen eigen feiten of cijfers.'
FORMAT = {'type': 'json_schema', 'json_schema': {'name': 'source_narrative', 'strict': True, 'schema': NarrativeChoice.model_json_schema()}}


def render(style, source, decisions=None):
    # Reuse the same verified aggregations as the renderer, never model numbers.
    mode = 'metrics' if style == 'metrics' else 'summary'
    ui, _ = project(intent(mode, source), source, 'Brongebonden toelichting', {}, decisions)
    content = ui['spec']['blocks'][0]['content']
    if style == 'extrema':
        return content['text']
    if style == 'metrics':
        return '; '.join(f"{item['label']}: {item['value']}" for item in content['items']) + f". Eenheid: {source['binding']['unit']}."
    return f"De gecontroleerde UCI-bron voor {source['year']} bevat {len(source['rows'])} groepen. De gevraagde weergave is beschikbaar."
