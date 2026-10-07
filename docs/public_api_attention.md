# ACRE ATTENTION

`POST /v1/attention` filters world changes by goal impact. Events can include `goal_impact` from 0 to 1 and `requires_verification`.

```bash
curl -X POST http://localhost:8000/v1/attention -H "Content-Type: application/json" -d '{
  "goals":["Leave for meeting on time","Receive important package"],
  "events":[
    {"id":"e2","type":"calendar_update","goal_impact":0.9},
    {"id":"e3","type":"package_detected","goal_impact":0.6,"requires_verification":true},
    {"id":"e4","type":"battery_update","value":81,"goal_impact":0}
  ]
}'
```

The calendar event requests `REPLAN`, the package event requests `VERIFY`, and the battery event is ignored. Each event is evaluated through the canonical decision engine.
