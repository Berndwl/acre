"""Tiny dependency-free Python client for ACRE's public API."""

from __future__ import annotations

import json
from typing import Any, Dict, Optional
from urllib.request import Request, urlopen


class ACREClient:
    def __init__(self, base_url: str = "http://localhost:8000", timeout: float = 10.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.runs = _Runs(self)
        self.goals = _Goals(self)

    def _request(self, method: str, path: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        request = Request(
            f"{self.base_url}{path}",
            data=json.dumps(payload).encode("utf-8") if payload is not None else None,
            headers={"Content-Type": "application/json"},
            method=method,
        )
        with urlopen(request, timeout=self.timeout) as response:  # noqa: S310 - caller controls endpoint
            return json.loads(response.read().decode("utf-8"))

    def _post(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", path, payload)

    def next(self, **payload: Any) -> Dict[str, Any]:
        return self._post("/v1/next", payload)

    def route(self, **payload: Any) -> Dict[str, Any]:
        return self._post("/v1/route", payload)

    def verify(self, **payload: Any) -> Dict[str, Any]:
        return self._post("/v1/verify", payload)


class GoalHandle(dict):
    def __init__(self, client: ACREClient, value: Dict[str, Any]):
        super().__init__(value); self._client = client

    @property
    def goal_id(self) -> str: return str(self["goal_id"])
    def refresh(self): return self._client.goals.get(self.goal_id)
    def state(self): return self._client._request("GET", f"/v1/goals/{self.goal_id}/state")
    def frontier(self): return self._client._request("GET", f"/v1/goals/{self.goal_id}/frontier")
    def plan(self): return self._client._request("GET", f"/v1/goals/{self.goal_id}/plan")
    def evidence(self): return self._client._request("GET", f"/v1/goals/{self.goal_id}/evidence")
    def hypotheses(self): return self._client._request("GET", f"/v1/goals/{self.goal_id}/hypotheses")
    def knowledge(self): return self._client._request("GET", f"/v1/goals/{self.goal_id}/knowledge")
    def skills(self): return self._client._request("GET", f"/v1/goals/{self.goal_id}/skills")
    def runs(self): return self._client._request("GET", f"/v1/goals/{self.goal_id}/runs")
    def trace(self): return self._client._request("GET", f"/v1/goals/{self.goal_id}/trace")
    def pause(self): return self._client.goals._control(self.goal_id, "pause")
    def resume(self): return self._client.goals._control(self.goal_id, "resume")
    def cancel(self): return self._client.goals._control(self.goal_id, "cancel")
    def patch(self, **changes: Any): return GoalHandle(self._client, self._client._request("PATCH", f"/v1/goals/{self.goal_id}", changes))
    def publish_event(self, **event: Any): return self._client._post(f"/v1/goals/{self.goal_id}/events", event)


class _Runs:
    def __init__(self, client: ACREClient): self.client = client
    def create(self, **request: Any): return self.client._post("/v1/runs", request)
    def get(self, run_id: str): return self.client._request("GET", f"/v1/runs/{run_id}")
    def run(self, **request: Any): return self.create(**request)


class _Goals:
    def __init__(self, client: ACREClient): self.client = client
    def create(self, **request: Any) -> GoalHandle: return GoalHandle(self.client, self.client._post("/v1/goals", request))
    def get(self, goal_id: str) -> GoalHandle: return GoalHandle(self.client, self.client._request("GET", f"/v1/goals/{goal_id}"))
    def list(self, workspace_id: str = "local"): return self.client._request("GET", f"/v1/goals?workspace_id={workspace_id}")
    def _control(self, goal_id: str, operation: str): return GoalHandle(self.client, self.client._post(f"/v1/goals/{goal_id}/{operation}", {}))
    def publish_event(self, **event: Any): return self.client._post("/v1/goals/events", event)
