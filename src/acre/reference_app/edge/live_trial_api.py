from functools import lru_cache
import json
from threading import RLock
from uuid import UUID
from typing import Literal
import time

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse

from .experiment_store import RatingConflict
from .live_trial_store import LiveRating, LiveTrialRequest, ROUTES
from .live_trials import LiveTrialService
from .live_scenarios import EXAMPLES, VERSION
from .live_sources import PROFILES, read_source
from .live_presentations import COMPONENTS, intent, project
from .live_observer import ReadBike
from .live_benchmarks import assess, check_values


router = APIRouter(prefix='/live-trials')


class PreviewRequest(ReadBike):
    view: Literal['chart', 'line', 'table', 'both', 'metrics', 'summary', 'dashboard']



_service_lock = RLock()


@lru_cache
def _create_service():
    from .chat_api import service as chat_service
    chat = chat_service()
    svc = LiveTrialService(provider=chat.provider, manager=chat.manager, decisions=chat.decisions, runtime=chat.runtime)
    svc.store.recover()
    return svc


def service():
    # lru_cache alone can construct two services on concurrent first requests.
    # Recovery must finish before any request reserves a new running trial.
    with _service_lock:
        return _create_service()


@router.get('/catalog')
def catalog():
    return {'routes': ROUTES, 'examples': EXAMPLES, 'scope': 'live_end_to_end_independent_conversations',
            'trained_classifier': False, 'hidden_states': False, 'observer_margin_calibrated': False,
            'native_acre': {'route': 'acre', 'request_adapter': 'bounded_uci_rules_v1', 'semantic_policy': 'NO_MODEL',
                            'capability_mode': 'EXPLICIT', 'verification_scope': 'local_snapshot_recomputation'},
            'components': COMPONENTS, 'profiles': [{'id': k, **v} for k, v in PROFILES.items()],
            'scenario_version': VERSION, 'suites': ['smoke', 'shapes', 'robustness', 'full']}


@router.post('/stream')
async def stream(body: LiveTrialRequest):
    try:
        doc, repeated = service().store.begin(body)
    except KeyError:
        raise HTTPException(404, 'Deze live proef bestaat niet.') from None
    except RatingConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    async def events():
        iterator = service().stream(doc, repeated)
        try:
            async for event in iterator:
                yield json.dumps(event, ensure_ascii=False) + '\n'
        finally:
            await iterator.aclose()
    return StreamingResponse(events(), media_type='application/x-ndjson', headers={'Cache-Control': 'no-store', 'X-Accel-Buffering': 'no'})


@router.post('/preview')
def preview(body: PreviewRequest):
    started = time.perf_counter()
    try:
        source = read_source(body.year, body.profile)
        ui, validation = project(intent(body.view, source), source, 'Handmatige bronpreview', {})
        return {'ui': ui, 'source': source, 'validation': validation, 'values_match_raw_snapshot': check_values({'ui': ui, 'source': source}),
                'wall_ms': round((time.perf_counter() - started) * 1000, 2), 'model_calls': 0, 'scope': 'deterministic_source_preview_no_model'}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get('/runs')
def recent():
    return service().store.recent()


@router.get('/runs/{id}')
def get(id: UUID):
    try:
        return service().store.get(id)
    except KeyError:
        raise HTTPException(404, 'Deze live proef bestaat niet.') from None


@router.get('/runs/{id}/export')
def export(id: UUID):
    return JSONResponse(get(id), headers={'Content-Disposition': f'attachment; filename="genui-live-trial-{id}.json"'})


@router.get('/runs/{id}/assessment')
def assessment(id: UUID, case_id: str | None = None):
    return assess(get(id), case_id)


@router.post('/runs/{id}/ratings')
def rate(id: UUID, command: LiveRating):
    try:
        return service().store.rate(id, command)
    except KeyError:
        raise HTTPException(404, 'Deze live proef bestaat niet.') from None
    except RatingConflict as exc:
        raise HTTPException(409, str(exc)) from exc
