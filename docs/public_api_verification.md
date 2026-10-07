# ACRE verification

`POST /v1/verify` checks whether a claim is sufficiently supported. Model output is a proposal or prediction, never verified system truth by itself.

```bash
curl -X POST http://localhost:8000/v1/verify -H "Content-Type: application/json" -d '{
  "claim":{"key":"package_delivered","value":true},
  "evidence":[{"source":"vision_model","type":"MODEL_PROPOSAL","value":"possible_package","confidence":0.61}],
  "checks":[{"id":"request_second_camera_frame","type":"OBSERVE","metadata":{"resolves":["package_delivered"]}}]
}'
```

The response is `UNVERIFIED`, `safe_to_act: false`, with the next useful check. Even a request that labels `MODEL_OUTPUT` as `VERIFIED` is downgraded to `PROPOSED` by the public boundary.

Use `/freshness` when an old fact may no longer apply, `/conflict` when sources disagree, `/trust` for contextual empirical reliability, and `/check-before-act` for action preconditions.
