from functools import lru_cache
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from .experiment_store import ExperimentStore, ExperimentRating, RatingConflict
from .ui_experiments import CASES, VARIANTS, ExperimentRequest, compare_presentations

router = APIRouter(prefix='/experiments')


@lru_cache
def store():
    return ExperimentStore()


@router.get('/catalog')
def catalog():
    return {'variants': VARIANTS, 'cases': [{key: case[key] for key in ('id', 'title', 'prompt', 'accepted')} for case in CASES],
            'scope': 'presentation_only_after_source_ready', 'trained_classifier': False}


@router.post('/compare')
async def compare(body: ExperimentRequest, request: Request):
    from .chat_api import service
    svc = service()
    try:
        turn = svc.store.get(body.turn_id) if body.turn_id else None
        result = await compare_presentations(body, turn=turn, manager=svc.manager, provider=svc.provider, decisions=svc.decisions, disconnected=request.is_disconnected)
        store().put(result)
        return result
    except KeyError:
        raise HTTPException(404, 'De bron voor deze proef bestaat niet.') from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get('/runs')
def recent():
    return store().recent()


@router.get('/runs/{id}')
def get(id: UUID):
    try:
        return store().get(id)
    except KeyError:
        raise HTTPException(404, 'Deze proef bestaat niet.') from None


@router.get('/runs/{id}/export')
def export(id: UUID):
    return JSONResponse(get(id), headers={'Content-Disposition': f'attachment; filename="genui-experiment-{id}.json"'})


@router.post('/runs/{id}/ratings')
def rate(id: UUID, command: ExperimentRating):
    try:
        return store().rate(id, command)
    except KeyError:
        raise HTTPException(404, 'Deze proef bestaat niet.') from None
    except RatingConflict as exc:
        raise HTTPException(409, str(exc)) from exc
