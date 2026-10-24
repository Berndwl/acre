"""Bounded composition, instance targeting and typed data plans, separate from ML scoring."""
from __future__ import annotations

from copy import deepcopy
from calendar import monthrange
import re
import time

from .catalog import CATALOG, DEMOS
from .contracts import Block, DataFilter, DataPlan, GenerateRequest, Measure, Region, Relation, UISpec
from .datasets import FIELDS, PlanningError, materialize
from .grounding import extract_content

UI_NOUN = r"(?:grafiek(?:en)?|charts?|tabellen|tabel|tables?|kerncijfers|metrics?|takenlijst|tasks?|formulier(?:en)?|forms?|instellingen|settings|prijzen|pricing|samenvatting)"


def segment(prompt: str):
    """Do not discard later requirements or split ordinary field conjunctions."""
    if "\n" in prompt and "|" in prompt:
        return [prompt]
    parts = re.split(rf"[;\n]|\s+(?:en|and|plus)\s+(?=(?:(?:een|a|an|de|the)\s+)?{UI_NOUN}\b)", prompt, flags=re.I)
    clauses = [part.strip() for part in parts if part.strip() and not part.strip().endswith(":")]
    if len(clauses) > 32:
        raise PlanningError("Deze vraag bevat meer dan 32 onderdelen. Verdeel hem over meerdere stappen.")
    return clauses or [prompt]


def operation(prompt):
    if re.search(r"\b(verwijder|remove|delete|haal weg)\b|\b(?:zonder|without)\s+(?:een |de |the )?" + UI_NOUN, prompt, re.I):
        return "remove"
    if re.search(r"\b(voeg|add|ook|also)\b", prompt, re.I):
        return "add"
    if re.search(r"\b(pas|wijzig|update|change|verander|hernoem|rename|filter)\b", prompt, re.I):
        return "update"
    return "create"


def target_blocks(previous, component, prompt):
    candidates = [block for block in previous.blocks if component is None or block.content.component == component]
    if quoted := re.search(r'["“]([^"”]+)["”]', prompt):
        named = [block for block in candidates if block.id == quoted.group(1) or block.title.casefold() == quoted.group(1).casefold()]
        if named:
            return named
    if re.search(r"\b(alle|all)\b", prompt, re.I):
        return candidates
    ordinals = {"eerste": 1, "first": 1, "tweede": 2, "second": 2, "derde": 3, "third": 3}
    match = re.search(r"\b(eerste|first|tweede|second|derde|third|[1-9]e)\b", prompt, re.I)
    if match:
        word = match.group(1).lower()
        index = ordinals[word] if word in ordinals else int(word.rstrip("e"))
        if not 1 <= index <= len(candidates):
            raise PlanningError("Dat onderdeel bestaat niet in de huidige interface.")
        return [candidates[index - 1]]
    if len(candidates) > 1:
        raise PlanningError("Welk onderdeel bedoel je? Noem de titel of bijvoorbeeld ‘de tweede grafiek’.")
    return candidates


def data_plan(prompt, component, dataset_id, prior=None, forced_measure=None):
    lower = prompt.casefold()
    if re.search(r"\b(?:(?:vorig|vorige|dit|deze|afgelopen|last|this)\s+(?:jaar|maand|week|year|month)|recent|vandaag|today)\b", lower):
        raise PlanningError("Deze bron bevat historische data. Noem een expliciet jaar of datumbereik in 2011–2012.")
    if re.search(r"\b(omzet|revenue|marge|margin|profit|klanten|customers|euro)\b", lower):
        raise PlanningError("De fietsverhuurdata bevat aantallen verhuur, geen omzet, marge of klantgegevens. Kies een beschikbare meetwaarde.")
    measures = [key for key, info in FIELDS.items() if info["type"] == "measure" and any(re.search(r"\b" + re.escape(alias) + r"\b", lower) for alias in [key, *info["aliases"]])]
    if forced_measure:
        measures = [forced_measure]
    elif component == "BarChart" and len(measures) > 1:
        raise PlanningError("Kies één meetwaarde per grafiek, of vraag om een vergelijking met twee grafieken.")
    if not measures:
        if re.search(r"\b(?:van|of|voor|for)\s+(?!deze\b|de\b|the\b)(?!\d)(?!per\b|by\b)\w+", lower):
            raise PlanningError("Die meetwaarde kan ik niet aan het dataschema koppelen. Kies verhuur, geregistreerde of incidentele gebruikers, temperatuur of luchtvochtigheid.")
        measures = [m.column for m in prior.measures] if prior else ["cnt"]
    average = bool(re.search(r"\b(gemiddeld\w*|average|mean)\b", lower))
    requested_aggregate = "max" if re.search(r"\b(maximum|maximale|hoogste|max)\b", lower) else "min" if re.search(r"\b(minimum|minimale|laagste|min)\b", lower) else "mean" if average else "sum" if re.search(r"\b(totaal|total|som|sum)\b", lower) else None
    prior_aggregates = {measure.column:measure.aggregate for measure in prior.measures} if prior else {}
    aggregate = lambda key: requested_aggregate or prior_aggregates.get(key) or ("mean" if key in {"temp", "hum"} else "sum")
    group_by = None if component == "Metrics" else "dteday"
    grain = prior.time_grain if prior else "month"
    if re.search(r"\b(per dag|per day|daily)\b", lower):
        grain = "day"
    if re.search(r"\b(per jaar|per year|yearly)\b", lower):
        grain = "year"
    if re.search(r"\b(per maand|per month|monthly)\b", lower):
        grain = "month"
    for key, info in FIELDS.items():
        if info["type"] == "category" and re.search(r"\b(?:per|by)\s+(?:" + "|".join(map(re.escape, [key, *info["aliases"]])) + r")\b", lower):
            group_by, grain = key, "category"
    filters = [condition.model_copy() for condition in prior.filters] if prior else []
    dates = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", prompt)
    years = re.findall(r"\b(?:19|20)\d{2}\b", prompt)
    months = {"januari":1,"january":1,"februari":2,"february":2,"maart":3,"march":3,"april":4,"mei":5,"may":5,"juni":6,"june":6,"juli":7,"july":7,"augustus":8,"august":8,"september":9,"oktober":10,"october":10,"november":11,"december":12}
    named_months = [number for name, number in months.items() if re.search(r"\b" + name + r"\b", lower)]
    if named_months and not dates:
        if len(set(years)) != 1 or len(set(named_months)) != 1:
            raise PlanningError("Noem één maand met een jaar of gebruik twee ISO-datums voor het bereik.")
        year, month = int(years[0]), named_months[0]
        dates = [f"{year:04d}-{month:02d}-01", f"{year:04d}-{month:02d}-{monthrange(year,month)[1]:02d}"]
    if dates or years:
        filters = [f for f in filters if f.column != "dteday"]
        start, end = (min(dates), max(dates)) if dates else (min(years) + "-01-01", max(years) + "-12-31")
        filters += [DataFilter(column="dteday", operator="gte", value=start), DataFilter(column="dteday", operator="lte", value=end)]
    if re.search(r"\b(zonder|exclusief|exclude|excluding|without)\b", lower):
        if re.search(r"\b(feestdagen|feestdag|holidays?)\b", lower):
            filters = [f for f in filters if f.column != "holiday"] + [DataFilter(column="holiday", operator="ne", value=1)]
        else:
            raise PlanningError("Ik kan dit uitsluitingsfilter niet aan een veld koppelen. Beschikbare filters zijn datum, werkdag en feestdag.")
    if re.search(r"\b(alleen werkdagen|only working days)\b", lower):
        filters = [f for f in filters if f.column != "workingday"] + [DataFilter(column="workingday", operator="eq", value=1)]
    return DataPlan(dataset_id=dataset_id, measures=[Measure(column=key, aggregate=aggregate(key)) for key in measures], group_by=group_by, time_grain=grain, filters=filters, limit=24 if component == "BarChart" else 100)


def compose(blocks, layout):
    if len(blocks) > 32:
        raise PlanningError("De interface heeft maximaal 32 onderdelen; verwijder eerst een onderdeel.")
    if len(blocks) <= 4:
        regions = [Region(id="root", layout=layout, block_ids=[block.id for block in blocks])]
    else:
        sections = [Region(id=f"section-{i // 4 + 1}", layout=layout, block_ids=[block.id for block in blocks[i:i + 4]]) for i in range(0, len(blocks), 4)]
        regions = [Region(id="root", children=[region.id for region in sections]), *sections]
    bound = [block for block in blocks if block.binding]
    relations = [Relation(source=bound[0].id, target=block.id, kind="shares_dataset") for block in bound[1:] if block.binding.plan.dataset_id == bound[0].binding.plan.dataset_id] if bound else []
    return UISpec(layout=layout, blocks=blocks, regions=regions, relations=relations)


class Planner:
    def __init__(self, engine):
        self.engine = engine

    def generate(self, request: GenerateRequest):
        started = time.perf_counter()
        previous = request.previous.model_copy(deep=True) if request.previous else UISpec()
        diagnostics = {"mode": request.retrieval, "model": None, "cache_hit": False, "fallback": None, "retrieval_ms": 0.0, "candidates": [], "inference": request.inference}
        try:
            clauses = segment(request.prompt)
            actions = {operation(clause) for clause in clauses} - {"create"}
            if len(actions) > 1:
                raise PlanningError("Voer toevoegen, wijzigen en verwijderen elk in een aparte stap uit.")
            rankings, stats = self.engine.retrieve(clauses, request.retrieval if request.inference == "retrieval" else "lexical")
            diagnostics.update(stats)
            slots = []
            unmatched = []
            backend_decisions = []
            for clause, ranked in zip(clauses, rankings):
                cid = None
                if request.inference != "retrieval":
                    from .backends import BACKENDS
                    decision = BACKENDS.choose(request.inference, clause, self.engine.provider)
                    backend_decisions.append(decision)
                    cid = decision["selected"] if decision["accepted"] else None
                else:
                    best, second = ranked[:2]
                    gap = (best["semantic"] or 0) - (second["semantic"] or 0)
                    if best["lexical"] > 0 or ((best["semantic"] or 0) >= .60 and gap >= .04):
                        cid = best["component"]
                # Explicit UI nouns are constraint evidence, not an extra model prediction.
                affirmative = re.sub(rf"\b(?:geen|no|not)\s+(?:(?:een|a|the)\s+)?{UI_NOUN}\b", "", clause, flags=re.I)
                if re.search(r"\b(grafiek(?:en)?|charts?)\b", affirmative, re.I):
                    cid = "BarChart"
                elif re.search(r"\b(tabel|tabellen|tables?)\b", affirmative, re.I):
                    cid = "DataTable"
                elif affirmative != clause:
                    raise PlanningError("Noem ook welke weergave je wél wilt gebruiken.")
                if cid:
                    slots.append((cid, clause))
                else:
                    unmatched.append(clause)
            if request.inference != "retrieval":
                diagnostics["decisions"] = backend_decisions
                if request.inference == "gliner":
                    diagnostics["extraction"] = {"authoritative": False, "spans": BACKENDS.extract(request.prompt)}
            if re.search(r"\bdashboard\b", request.prompt, re.I):
                for cid in ["Metrics", "BarChart"]:
                    if cid not in [slot[0] for slot in slots]:
                        slots.append((cid, request.prompt))
            # Field conjunctions can otherwise accidentally request the same form twice.
            slots = list(dict.fromkeys(slots))
            action = operation(request.prompt)
            layout_intent = bool(re.search(r"\b(grid|naast elkaar|kolommen|columns|onder elkaar|stack)\b", request.prompt, re.I))
            inferred_targets = None
            if not slots and action in {"update", "remove"} and previous.blocks:
                targets = target_blocks(previous, None, request.prompt)
                inferred_targets = targets
                slots = list(dict.fromkeys((block.content.component, request.prompt) for block in targets))
            if unmatched and slots and inferred_targets is None:
                raise PlanningError("Ik kan dit onderdeel nog niet betrouwbaar plannen: " + unmatched[0][:160])
            layout = "grid" if re.search(r"\b(grid|naast elkaar|kolommen|columns)\b", request.prompt, re.I) else "stack" if layout_intent else previous.layout
            if not slots and not (layout_intent and previous.blocks):
                raise PlanningError("Ik kan deze vraag nog niet betrouwbaar aan een UI koppelen. Beschrijf een gewenste weergave of interactie.")
            blocks = previous.blocks[:] if action != "create" or layout_intent else []
            dataset_id = request.dataset_id
            if not dataset_id and action != "create":
                dataset_id = next((block.binding.plan.dataset_id for block in previous.blocks if block.binding), None)
            changes, selected = [], []
            for cid, clause in slots:
                target_prompt = clause if len(clauses) > 1 else request.prompt
                targets = ([block for block in inferred_targets if block.content.component == cid] if inferred_targets is not None else target_blocks(previous, cid, target_prompt)) if action in {"update", "remove"} else []
                if any(change["id"] == target.id for target in targets for change in changes):
                    raise PlanningError("Combineer wijzigingen aan hetzelfde onderdeel in één deelvraag.")
                if action in {"remove", "update"} and not targets:
                    raise PlanningError("Er is geen passend onderdeel om te wijzigen of verwijderen.")
                if action == "remove":
                    ids = {block.id for block in targets}
                    blocks = [block for block in blocks if block.id not in ids]
                    changes.extend({"operation": "remove", "id": bid} for bid in ids)
                    selected.append(cid)
                    continue
                if layout_intent and action == "create" and any(block.content.component == cid for block in blocks):
                    continue
                quantity = 2 if re.search(r"\b(twee|two|2)\s+(?:grafieken|charts|tabellen|tables)\b", clause, re.I) else 1
                compare_fields = [key for key in ["registered", "casual"] if any(re.search(r"\b" + alias + r"\b", request.prompt, re.I) for alias in [key, *FIELDS[key]["aliases"]])]
                if cid == "BarChart" and dataset_id and len(compare_fields) == 2 and sum(slot[0] == "BarChart" for slot in slots) == 1 and not targets:
                    quantity = 2
                repeats = targets if targets else [None] * quantity
                for position, target in enumerate(repeats):
                    meta = next(item for item in CATALOG if item["id"] == cid)
                    if target:
                        content, source, title = target.content.model_dump(), target.source, target.title
                    else:
                        content, source, title = {"component": cid, **deepcopy(DEMOS[cid])}, "demo", meta["title"]
                    if cid == "Summary":
                        content["text"], source = clause[:4000], "input"
                    if cid == "Form":
                        aliases = {"name": r"\b(naam|name)\b", "email": r"\b(email|e-mail|emailadres)\b", "message": r"\b(bericht|message|feedback)\b"}
                        fields = [field for field in content["fields"] if re.search(aliases.get(field["name"], re.escape(field["name"])), request.prompt, re.I)]
                        if fields:
                            content["fields"] = fields
                    if cid in request.data:
                        content, source = request.data[cid].model_dump(), "provided"
                    elif grounded := extract_content(cid, clause):
                        content, source = grounded, "input"
                    if quoted := re.search(r'["“]([^"”]{1,160})["”]', target_prompt if target else clause):
                        title = quoted.group(1)
                    bid = target.id if target else cid.lower()
                    if target is None:
                        sequence = 1
                        occupied = {block.id for block in blocks}
                        while bid in occupied:
                            sequence += 1
                            bid = f"{cid.lower()}-{sequence}"
                    # Binding is recomputed from a server-owned dataset, never trusted from the client.
                    block = Block(id=bid, title=title, source="input" if source == "dataset" else source, content=content)
                    prior_plan = target.binding.plan if target and target.binding else None
                    if prior_plan is None and action == "add":
                        prior_plan = next((item.binding.plan for item in previous.blocks if item.binding and item.binding.plan.dataset_id == dataset_id), None)
                    if dataset_id and cid in {"Metrics", "BarChart", "DataTable"}:
                        forced = compare_fields[position] if quantity == 2 and len(compare_fields) == 2 else None
                        global_years = set(re.findall(r"\b(?:19|20)\d{2}\b", request.prompt))
                        scoped = clause
                        if len(global_years) == 1 and not re.search(r"\b(?:19|20)\d{2}\b", clause):
                            scoped += " " + next(iter(global_years))
                        plan = data_plan(scoped, cid, dataset_id, prior_plan, forced)
                        block = materialize(block, plan)
                        if forced:
                            block.title = FIELDS[forced]["label"]
                    if target:
                        blocks = [block if item.id == target.id else item for item in blocks]
                    else:
                        blocks.append(block)
                    selected.append(cid)
                    changes.append({"operation": "update" if target else "add", "id": bid})
            spec = compose(blocks, layout)
            diagnostics.update({"selected": selected, "status": "ready", "plan": {"operation": action, "requirements": len(clauses), "patch": changes, "preserved_ids": [block.id for block in previous.blocks if not any(change["id"] == block.id for change in changes)], "dataset_id": dataset_id, "planner": "bounded-tree-compositor"}, "candidates": [{"clause": clause, "top": ranked[:3]} for clause, ranked in zip(clauses, rankings)]})
            message = "De geselecteerde onderdelen zijn verwijderd." if action == "remove" else "Je interface is samengesteld. Je kunt afzonderlijke onderdelen wijzigen of de brondata filteren."
        except (PlanningError, ValueError) as exc:
            spec, message = previous, str(exc)
            diagnostics.update({"status": "needs_clarification", "selected": [], "plan": {"committed": False, "reason": str(exc)}})
        except RuntimeError as exc:
            spec, message = previous, "Deze modelroute is niet beschikbaar. Kies een andere route of bekijk de inspector."
            diagnostics.update({"status": "backend_unavailable", "selected": [], "backend_error": type(exc).__name__})
        diagnostics.update({"total_ms": round((time.perf_counter() - started) * 1000, 2), "llm_calls": 0, "catalog_size": len(CATALOG)})
        return {"message": message, "spec": spec.model_dump(), "diagnostics": diagnostics}
