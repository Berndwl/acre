"""Bounded stream observer. Abstention is explicit, never a calibrated probability."""
import re

from pydantic import Field
from typing import Literal

from .contracts import Contract
from .chat_policy import followup_question
from .live_presentations import intent, select_gemma, View
from .live_sources import usable_source


class ReadBike(Contract):
    year: Literal[2011, 2012]
    profile: Literal['monthly', 'users', 'seasons', 'temperature', 'workdays'] = 'monthly'


class ReadBikeWithView(ReadBike):
    view: View


class PresentData(Contract):
    view: View


class AskData(Contract):
    question: str = Field(min_length=8, max_length=240)


def tool(name, description, schema):
    return {'type': 'function', 'function': {'name': name, 'description': description, 'parameters': schema.model_json_schema()}}


def tools_for(route):
    tools = [tool('get_bike_rentals', 'Lees UCI-data in 2011 of 2012. profile: monthly=maandverhuur, users=casual+registered per maand, seasons=verhuur per seizoencode, temperature=gemiddelde genormaliseerde temperatuur per maand, workdays=gemiddelde verhuur per werkdagtype. Niet voor omzet.', ReadBikeWithView if route == 'explicit' else ReadBike),
             tool('request_data', 'Stel één korte vraag als de benodigde bron of het gewenste jaar ontbreekt.', AskData)]
    if route == 'explicit':
        tools.append(tool('present_data', 'Kies een presentatie van aanwezige brondata. view: chart=staaf, line=lijn, table=tabel, both=grafiek+tabel, metrics=kerncijfers, summary=samenvattingskaart, dashboard=kerncijfers+grafiek+tabel, text=geen UI.', PresentData))
    return tools


def text_preference(prompt):
    value = prompt.lower()
    if re.search(r'\b(alleen tekst|uitsluitend tekst|geen ui|no ui|text only)\b', value):
        return True
    negative = r'\b(?:geen|zonder|no)\s+(?:grafiek|chart|tabel|table|dashboard|lijngrafiek|kerncijfers)\b'
    positive = re.sub(negative, '', value)
    wants_view = bool(re.search(r'\b(grafiek|chart|tabel|table|trend|patroon|dashboard|lijngrafiek|kerncijfers|samenvattingskaart|kpi)\b', positive))
    return bool((re.search(negative, value) and not wants_view)
                or (re.search(r'\b(bedankt|dank je|thanks|thank you)\b', value) and not wants_view)
                or (re.match(r'\s*(wat is|what is|leg .*uit wat)\b', value) and not wants_view))


def observe_rules(prompt, source, output='', question=None):
    """Latest request wins. Output can propose a view, never supply chart values."""
    if text_preference(prompt):
        return intent('text'), 'latest_request_text_or_acknowledgement'
    if question:
        proposal = intent('clarify')
        proposal.question = question
        return proposal, 'complete_model_question'
    if not source['available']:
        extracted = followup_question(output)
        if extracted:
            proposal = intent('clarify')
            proposal.question = extracted
            return proposal, 'complete_output_question'
        return None, 'no_verified_source_or_complete_question'
    text = re.sub(r'\b(?:geen|zonder|no)\s+(?:grafiek|chart|tabel|table|dashboard|lijngrafiek|kerncijfers)\b', '', prompt.lower())
    if re.search(r'dashboard|overzichtspaneel', text):
        return intent('dashboard', source), 'latest_request_dashboard'
    if re.search(r'samenvattingskaart|summary card|samenvatting|summar[yi]', text):
        return intent('summary', source), 'latest_request_summary'
    if re.search(r'kerncijfers|kpi|metrics|getalkaarten|totalen|jaartotaal', text):
        return intent('metrics', source), 'latest_request_metrics'
    chart = bool(re.search(r'grafiek|chart|graph|trend|seizoenspatroon|ontwikkeling|verloop|lijnen|curves|tijdreeks', text))
    table = bool(re.search(r'tabel|table|exact|precie[sz]|doorzoek|opzoeken', text))
    if chart or table:
        line = bool(re.search(r'lijngrafiek|line chart|lijnen|curves|tijdreeks|line graph', text))
        return intent('both' if chart and table else 'line' if line else 'chart' if chart else 'table', source), 'latest_request_view'
    # A positive, complete output fragment can decide an otherwise open request.
    # Merely mentioning a component, or denying one, does not trigger this rule.
    positive = re.search(r'(?:hier (?:is|staat|zie)|hieronder (?:staat|zie)|ik toon|ik geef|ik presenteer)[^.!?\n]{0,45}\b(lijngrafiek|grafiek|tabel|dashboard|kerncijfers|samenvattingskaart)\b', output.lower())
    if positive and not re.search(r'\b(geen|niet|zonder)\b', positive.group()):
        mode = {'grafiek': 'chart', 'lijngrafiek': 'line', 'tabel': 'table', 'dashboard': 'dashboard', 'kerncijfers': 'metrics', 'samenvattingskaart': 'summary'}[positive.group(1)]
        return intent(mode, source), 'positive_output_presentation'
    return None, 'ambiguous_request_and_output'


def observe(prompt, history, source, output='', question=None, *, backend='rules', manager=None):
    rules, reason = observe_rules(prompt, source, output, question)
    # Explicit refusals, acknowledgements, complete questions and source eligibility
    # precede the experimental embedding selector in both routes.
    if backend == 'rules' or text_preference(prompt) or question or not source['available']:
        return rules, {'backend': 'rules', 'reason': reason, 'certainty': 'rule' if rules else 'abstain', 'calibrated': False}
    context = [*history, *([{'role': 'assistant', 'content': output[-1200:]}] if output else [])]
    proposal, details = select_gemma({'prompt': prompt, 'history': context, 'neutral': source}, manager)
    gap = details['rankings'][0]['score'] - details['rankings'][1]['score']
    details.update(backend='gemma', reason='uncalibrated_cosine_margin', margin=round(gap, 6), margin_threshold=0.05,
                   certainty='heuristic_margin' if gap >= 0.05 else 'abstain', calibrated=False)
    return (proposal if gap >= 0.05 else None), details
