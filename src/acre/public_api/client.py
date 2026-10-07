"""Tiny dependency-free Python client for ACRE's public API."""

from __future__ import annotations

import json
from typing import Any, Dict
from urllib.request import Request, urlopen


class ACREClient:
    def __init__(self, base_url: str = "http://localhost:8000", timeout: float = 10.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _post(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        request = Request(
            f"{self.base_url}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=self.timeout) as response:  # noqa: S310 - caller controls endpoint
            return json.loads(response.read().decode("utf-8"))

    def next(self, **payload: Any) -> Dict[str, Any]:
        return self._post("/v1/next", payload)

    def route(self, **payload: Any) -> Dict[str, Any]:
        return self._post("/v1/route", payload)

    def verify(self, **payload: Any) -> Dict[str, Any]:
        return self._post("/v1/verify", payload)
