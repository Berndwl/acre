"""Separate playground and a stateless, streamable UI protocol."""
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, StreamingResponse

from .catalog import CATALOG, DATA_EXAMPLES, EXAMPLES, fingerprint
from .contracts import GenerateRequest, RebindRequest, UISpec
from .datasets import PlanningError, list_datasets, materialize
from .planner import compose
from .engine import ENGINE
from .review_api import router as review_router
from .chat_api import router as chat_router

router = APIRouter(tags=["GenUI Edge"])
router.include_router(review_router)
router.include_router(chat_router)
WEB = Path(__file__).parents[1] / "web"


@router.get("/genui/v2", include_in_schema=False)
def playground():
    return FileResponse(WEB / "edge.html", media_type="text/html")


@router.get("/api/genui/v2/assets/{filename}", include_in_schema=False)
def asset(filename: str):
    if filename not in {"edge.js", "edge.css"}:
        raise HTTPException(404, "Unknown asset")
    path = WEB / "assets" / filename
    if not path.is_file():
        raise HTTPException(503, "Run npm run build:edge in web/frontend")
    return FileResponse(path, media_type="text/javascript" if filename.endswith(".js") else "text/css")


@router.get("/api/genui/v2/catalog")
def catalog():
    return {"components": CATALOG, "examples": EXAMPLES, "data_examples": DATA_EXAMPLES, "fingerprint": fingerprint(), "protocol": "acre.ui/2"}


@router.get("/api/genui/v2/datasets")
def datasets():
    return list_datasets()


@router.get("/api/genui/v2/backends")
def backends():
    from .backends import BACKENDS
    return BACKENDS.status()


@router.post("/api/genui/v2/rebind")
def rebind(request: RebindRequest):
    block = next((item for item in request.spec.blocks if item.id == request.block_id), None)
    if not block or not block.binding:
        raise HTTPException(400, "Dit onderdeel heeft geen databinding")
    try:
        updated = []
        blocks = []
        for item in request.spec.blocks:
            if item.binding and item.binding.plan.dataset_id == block.binding.plan.dataset_id:
                plan = item.binding.plan.model_copy(update={"filters": request.filters})
                blocks.append(materialize(item, plan))
                updated.append(item.id)
            else:
                blocks.append(item)
        return {"spec": compose(blocks, request.spec.layout).model_dump(), "updated_ids": updated}
    except PlanningError as exc:
        raise HTTPException(400, str(exc)) from None


@router.get("/api/genui/v2/schema")
def schema():
    contract = UISpec.model_json_schema()
    return {"schema": contract, "components": CATALOG, "tool": {"name": "render_ui", "description": "Render a validated UI independently of assistant prose", "parameters": contract}, "instructions": "Return acre.ui/2 data only. Use registered components and exact props. Never emit code, HTML, URLs or handlers. Data values must come from supplied evidence. Mark illustrative values source=demo. UI is independent of chat prose."}


@router.post("/api/genui/v2/generate")
def generate(request: GenerateRequest):
    return ENGINE.generate(request)


@router.post("/api/genui/v2/stream")
def stream(request: GenerateRequest):
    def events():
        yield json.dumps({"type": "start", "protocol": "acre.ui/2"}) + "\n"
        result = ENGINE.generate(request)
        yield json.dumps({"type": "message", "text": result["message"]}) + "\n"
        yield json.dumps({"type": "layout", "layout": result["spec"]["layout"]}) + "\n"
        for block in result["spec"]["blocks"]:
            yield json.dumps({"type": "block", "block": block}) + "\n"
        yield json.dumps({"type": "done", **result}) + "\n"
    return StreamingResponse(events(), media_type="application/x-ndjson", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
