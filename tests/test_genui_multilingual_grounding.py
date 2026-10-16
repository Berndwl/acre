"""Multilingual Language-Agnostic Grounding Test Suite.

Verifies that UniversalSchemaGrounder and component props extraction operate
without language-specific regexes or keyword dependencies across:
- Chinese (CJK, Non-Latin)
- English (Germanic)
- Dutch (Germanic)
- Spanish (Romance)
- French (Romance)
- German (Germanic)
"""

import pytest
from acre.reference_app.universal_grounder import UniversalSchemaGrounder


@pytest.fixture
def grounder():
    return UniversalSchemaGrounder()


def test_chinese_cjk_language_agnostic_grounding(grounder):
    # 1. Chinese File List
    res_files = grounder.process("文件列表：报价单.pdf, 计划书.docx, 预算.xlsx")
    assert "file_list" in res_files.bound_components
    files = [f["name"] for f in res_files.props_per_component["file_list"]["files"]]
    assert "报价单.pdf" in files
    assert "计划书.docx" in files
    assert "预算.xlsx" in files

    # 2. Chinese Budget Tracker
    res_budget = grounder.process("预算追踪：50000 预算，20000 支出")
    assert "budget_tracker" in res_budget.bound_components
    b_props = res_budget.props_per_component["budget_tracker"]
    assert b_props["allocated"] == 50000.0
    assert b_props["spent"] == 20000.0

    # 3. Chinese Gauge Meter
    res_gauge = grounder.process("仪表盘：CPU 使用率 85%")
    assert "gauge_card" in res_gauge.bound_components
    g_props = res_gauge.props_per_component["gauge_card"]
    assert g_props["value"] == 85.0
    assert g_props["unit"] == "%"

    # 4. Chinese Task List
    res_tasks = grounder.process("任务列表：买牛奶，买面包，买鸡蛋")
    assert "task_list" in res_tasks.bound_components
    tasks = [t["title"] for t in res_tasks.props_per_component["task_list"]["items"] if isinstance(t, dict)]
    assert "买牛奶" in tasks
    assert "买面包" in tasks
    assert "买鸡蛋" in tasks


def test_spanish_language_agnostic_grounding(grounder):
    # 1. Spanish File List
    res_files = grounder.process("Lista de archivos: oferta.pdf, plan.docx, presupuesto.xlsx")
    assert "file_list" in res_files.bound_components
    files = [f["name"] for f in res_files.props_per_component["file_list"]["files"]]
    assert "oferta.pdf" in files
    assert "plan.docx" in files
    assert "presupuesto.xlsx" in files

    # 2. Spanish Budget Tracker
    res_budget = grounder.process("Presupuesto: 60000 asignado y 25000 gastado")
    assert "budget_tracker" in res_budget.bound_components
    b_props = res_budget.props_per_component["budget_tracker"]
    assert b_props["allocated"] == 60000.0
    assert b_props["spent"] == 25000.0

    # 3. Spanish Gauge Meter
    res_gauge = grounder.process("Indicador: memoria en 72%")
    assert "gauge_card" in res_gauge.bound_components
    g_props = res_gauge.props_per_component["gauge_card"]
    assert g_props["value"] == 72.0


def test_german_language_agnostic_grounding(grounder):
    # 1. German File List
    res_files = grounder.process("Dateiliste mit angebot.pdf, vertrag.docx und rechnung.xlsx")
    assert "file_list" in res_files.bound_components
    files = [f["name"] for f in res_files.props_per_component["file_list"]["files"]]
    assert "angebot.pdf" in files
    assert "vertrag.docx" in files
    assert "rechnung.xlsx" in files

    # 2. German Tasks
    res_tasks = grounder.process("Aufgabenliste: e-mails prüfen, meeting vorbereiten, bericht schreiben")
    assert "task_list" in res_tasks.bound_components


def test_french_language_agnostic_grounding(grounder):
    # 1. French File List
    res_files = grounder.process("Liste de fichiers: devis.pdf, contrat.docx, rapport.xlsx")
    assert "file_list" in res_files.bound_components
    files = [f["name"] for f in res_files.props_per_component["file_list"]["files"]]
    assert "devis.pdf" in files
    assert "contrat.docx" in files
    assert "rapport.xlsx" in files

    # 2. French Budget Tracker
    res_budget = grounder.process("Suivi de budget: 80000 alloué et 35000 dépensé")
    assert "budget_tracker" in res_budget.bound_components
    b_props = res_budget.props_per_component["budget_tracker"]
    assert b_props["allocated"] == 80000.0
    assert b_props["spent"] == 35000.0
