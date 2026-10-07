"""Regenerate the checked-in canonical Public API v1 OpenAPI document."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))

from src.acre.developer_platform.app import create_app


target = ROOT / "openapi" / "acre-developer-platform-v01.json"
target.write_text(json.dumps(create_app(False).openapi(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(target)
