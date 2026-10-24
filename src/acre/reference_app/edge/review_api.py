"""Local, persisted extraction review endpoints. Same trust boundary as the hub."""
from functools import lru_cache
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse

from .backends import ROOT, BACKENDS
from .review_contracts import Command, EXAMPLE, ReviewInput
from .review_engine import extract_document
from .review_sources import SourceError
from .review_store import ReviewConflict, ReviewStore
from .review_pipeline import SemanticUnavailable, SchemaRequired, public_document
from .review_catalog import SCHEMAS, EXAMPLES

router = APIRouter(prefix="/api/genui/v2/review", tags=["GenUI Review"])


@lru_cache
def store():
    return ReviewStore(ROOT / ".cache/genui-reviews.sqlite3")


def valid_id(review_id):
    try:
        UUID(review_id)
    except ValueError:
        raise HTTPException(404, "Controle niet gevonden")


def guarded(call):
    try:
        return call()
    except KeyError:
        raise HTTPException(404, "Controle niet gevonden")
    except ReviewConflict as exc:
        raise HTTPException(409, str(exc))
    except SemanticUnavailable as exc:
        raise HTTPException(503, str(exc))
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.get("/catalog")
def catalog():
    return {"protocol": "acre.review/1", "patterns": ["ReviewExtraction", "ClarifyChoice"], 'schemas': list(SCHEMAS.values()), 'examples': EXAMPLES, "example": EXAMPLE, "backends": [{"id": "rules", "label": "Bronregels + JSON-LD", "available": True}, {"id": "gliner", "label": "Bronregels + GLiNER2.5 (experimenteel)", "available": next(b["available"] for b in BACKENDS.status() if b["id"] == "gliner")}], "limits": {"text_characters": 60000, "gliner_characters": 8000}}


@router.post("/sessions")
def create(request: ReviewInput):
    try:
        document = store().pipeline.create(request)
    except SchemaRequired as exc:
        raise HTTPException(422, {'code': 'REVIEW_SCHEMA_REQUIRED', 'message': str(exc), 'details': {'routing': exc.routing}})
    except SemanticUnavailable as exc:
        raise HTTPException(503, str(exc))
    except SourceError as exc:
        raise HTTPException(422, str(exc))
    except Exception as exc:
        # Failed inference never silently becomes a rules-only run.
        raise HTTPException(503, f"Extractie niet uitgevoerd ({type(exc).__name__}). Probeer bronregels of controleer het lokale model.") from exc
    return public_document(store().create(document))


@router.get("/sessions")
def recent():
    return store().recent()


@router.get("/sessions/{review_id}")
def get(review_id: str):
    valid_id(review_id)
    return public_document(guarded(lambda: store().get(review_id)))


@router.post("/sessions/{review_id}/actions")
def action(review_id: str, request: Command):
    valid_id(review_id)
    return public_document(guarded(lambda: store().apply(review_id, request)))


@router.get('/sessions/{review_id}/search')
def search(review_id: str, q: str = Query(min_length=1, max_length=500), across: bool = False):
    valid_id(review_id)
    return guarded(lambda: store().search(review_id, q, across))


@router.get("/sessions/{review_id}/export")
def export(review_id: str, training: bool = False):
    valid_id(review_id)
    result = guarded(lambda: store().export(review_id, training))
    return JSONResponse(result, headers={"Content-Disposition": f'attachment; filename="review-{review_id}{"-training" if training else ""}.json"'})
