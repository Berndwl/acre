"""Isolated chatlab API; external event/endpoint injection is not exposed."""
from functools import lru_cache
import json
from uuid import UUID

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from .chat_contracts import ChatRequest, ChatAction, ReplayRequest
from .chat_provider import LocalChatProvider
from .chat_replay import CASES, compare, fixture
from .chat_service import ChatService, public_turn
from .chat_store import ChatConflict
from .experiment_api import router as experiment_router
from .live_trial_api import router as live_trial_router

router = APIRouter(prefix='/api/genui/v2/chat', tags=['GenUI Chat Lab'])
router.include_router(experiment_router)
router.include_router(live_trial_router)


@lru_cache
def service():
    return ChatService()


@router.get('/catalog')
async def catalog():
    status = await LocalChatProvider().status()
    return {'provider': status, 'examples': [{k: c[k] for k in ('id', 'title', 'prompt', 'expected')} for c in CASES],
            'hooks': ['input', 'output', 'tools', 'hybrid', 'final'], 'protocol': 'acre.chat/1',
            'note': 'GenUI-hookonderzoek. Gemma-selectie is ongetraind en ongekalibreerd; hidden-state-probe nog niet beschikbaar.'}


@router.post('/stream')
async def stream(request: ChatRequest):
    async def events():
        async for event in service().stream(request):
            yield json.dumps(event, ensure_ascii=False) + '\n'
    return StreamingResponse(events(), media_type='application/x-ndjson', headers={'Cache-Control': 'no-store', 'X-Accel-Buffering': 'no'})


@router.get('/turns')
def recent():
    return service().store.recent()


@router.get('/turns/{id}')
def get_turn(id: UUID):
    try:
        doc = service().store.get(id)
        service().publish(doc)
        return public_turn(doc)
    except KeyError:
        raise HTTPException(404, 'Deze chatbeurt bestaat niet.') from None


@router.post('/turns/{id}/cancel')
def cancel(id: UUID):
    try:
        return service().cancel(str(id))
    except KeyError:
        raise HTTPException(404, 'Deze chatbeurt bestaat niet.') from None


@router.post('/turns/{id}/actions')
def action(id: UUID, command: ChatAction):
    try:
        return service().answer(str(id), command)
    except KeyError:
        raise HTTPException(404, 'Deze chatbeurt bestaat niet.') from None
    except ChatConflict as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post('/replay')
async def replay(request: ReplayRequest):
    try:
        record = fixture(request.case_id) if request.case_id else service().store.get(request.turn_id)
        return await run_in_threadpool(compare, record, routing=request.routing, manager=service().manager, decisions=service().decisions)
    except KeyError:
        raise HTTPException(404, 'Replaybron bestaat niet.') from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, f'Replay mislukt ({type(exc).__name__}); er is geen verborgen wissel naar bronregels.') from exc
