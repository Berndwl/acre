"""Several verified data shapes from the frozen UCI snapshot; no generated values."""
from copy import deepcopy
import hashlib
import json
import re

from .contracts import DataPlan, DataBinding, Measure
from .datasets import execute, FIELDS
from .ui_experiments import neutralize


PROFILES = {
    'monthly': {'title': 'Fietsverhuur per maand', 'measures': [('cnt', 'sum')], 'group': 'dteday', 'grain': 'month'},
    'users': {'title': 'Incidentele en geregistreerde gebruikers', 'measures': [('casual', 'sum'), ('registered', 'sum')], 'group': 'dteday', 'grain': 'month'},
    'seasons': {'title': 'Fietsverhuur per seizoencode', 'measures': [('cnt', 'sum')], 'group': 'season', 'grain': 'category'},
    'temperature': {'title': 'Gemiddelde genormaliseerde temperatuur', 'measures': [('temp', 'mean')], 'group': 'dteday', 'grain': 'month'},
    'workdays': {'title': 'Gemiddelde verhuur op werk- en vrije dagen', 'measures': [('cnt', 'mean')], 'group': 'workingday', 'grain': 'category'},
}


def source_hash(value):
    return hashlib.sha256(json.dumps({k: v for k, v in value.items() if k != 'source_id'}, sort_keys=True).encode()).hexdigest()


def plan_for(year, profile):
    if year not in (2011, 2012) or profile not in PROFILES:
        raise ValueError('Onbekend jaar of bronprofiel.')
    config = PROFILES[profile]
    return DataPlan(dataset_id='bike-sharing', measures=[Measure(column=c, aggregate=a) for c, a in config['measures']],
        group_by=config['group'], time_grain=config['grain'], filters=[
            {'column': 'dteday', 'operator': 'gte', 'value': f'{year}-01-01'},
            {'column': 'dteday', 'operator': 'lte', 'value': f'{year}-12-31'}])


def read_source(year, profile='monthly'):
    plan = plan_for(year, profile)
    result, binding = execute(plan)
    config = PROFILES[profile]
    value = {'available': True, 'profile': profile, 'year': year, 'title': config['title'],
        'columns': [{'name': 'label', 'label': 'Periode' if plan.group_by == 'dteday' else 'Groep', 'type': 'temporal' if plan.group_by == 'dteday' else 'category'},
                    *[{'name': m.column, 'label': FIELDS[m.column]['label'], 'type': 'number', 'aggregate': m.aggregate} for m in plan.measures]],
        'rows': result['rows'], 'binding': binding.model_dump(), 'provenance': 'SERVER_DATASET_EXECUTOR'}
    value['source_id'] = source_hash(value)
    return value


def verify_source(source):
    if not source['available']:
        raise ValueError('Een dataweergave vereist een geverifieerde bron.')
    # Older saved monthly trials remain readable and can be continued.
    binding = DataBinding.model_validate(source['binding'])
    result, current = execute(binding.plan)
    if current != binding or result['rows'] != source['rows'] or source_hash(source) != source['source_id']:
        raise ValueError('Bronwaarden, versie of hash zijn gewijzigd.')
    if source.get('profile'):
        expected = read_source(source['year'], source['profile'])
        if expected != source:
            raise ValueError('Bronmetadata passen niet bij het geregistreerde profiel.')
    return binding


def requested_profile(prompt):
    value = prompt.lower()
    for pattern, profile in [(r'temperatuur|temperature', 'temperature'), (r'werkdag|werkdagen|vrije dagen|working.?day', 'workdays'),
                             (r'seizoencode|per seizoen|per season|by season', 'seasons'),
                             (r'casual|registered|geregistreerde|incidentele|gebruikerstyp', 'users')]:
        if re.search(pattern, value):
            return profile
    return None


def usable_source(prompt, source):
    if not source or not source['available'] or re.search(r'\b(omzet|revenue|winst|kosten|bevolking|profit|sales)\b', prompt.lower()):
        return neutralize()
    years = re.findall(r'\b20\d{2}\b', prompt)
    source_year = source.get('year') or int(source['binding']['plan']['filters'][0]['value'][:4])
    if years and any(int(year) != source_year for year in years):
        return neutralize()
    profile = requested_profile(prompt)
    if profile and profile != source.get('profile', 'monthly'):
        return neutralize()
    return deepcopy(source)
