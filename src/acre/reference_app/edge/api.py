"""Separate playground and a stateless, streamable UI protocol."""
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, StreamingResponse

from .catalog import CATALOG, EXAMPLES, fingerprint
from .contracts import GenerateRequest, UISpec
from .engine import ENGINE

router = APIRouter(tags=["GenUI Edge"])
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
    return {"components": CATALOG, "examples": EXAMPLES, "fingerprint": fingerprint(), "protocol": "acre.ui/1"}


@router.get("/api/genui/v2/schema")
def schema():
    contract = UISpec.model_json_schema()
    return {"schema": contract, "components": CATALOG, "tool": {"name": "render_ui", "description": "Render a validated UI independently of assistant prose", "parameters": contract}, "instructions": "Return acre.ui/1 data only. Use registered components and exact props. Never emit code, HTML, URLs or handlers. Data values must come from supplied evidence. Mark illustrative values source=demo. UI is independent of chat prose."}


@router.post("/api/genui/v2/generate")
def generate(request: GenerateRequest):
    return ENGINE.generate(request)


@router.post("/api/genui/v2/stream")
def stream(request: GenerateRequest):
    def events():
        yield json.dumps({"type": "start", "protocol": "acre.ui/1"}) + "\n"
        result = ENGINE.generate(request)
        yield json.dumps({"type": "message", "text": result["message"]}) + "\n"
        yield json.dumps({"type": "layout", "layout": result["spec"]["layout"]}) + "\n"
        for block in result["spec"]["blocks"]:
            yield json.dumps({"type": "block", "block": block}) + "\n"
        yield json.dumps({"type": "done", **result}) + "\n"
    return StreamingResponse(events(), media_type="application/x-ndjson", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
