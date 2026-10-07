# Active retrieval to active perception bridge

ACRE-AIL uses a generic `InformationCandidate` with an identifier, type, cost, latency, expected value, authority and metadata. Current types are document, database and tool-like sources; a later computer-use study can add `DOM`, `ACCESSIBILITY_TREE`, `SCREENSHOT` and `VISION_MODEL` without placing browser-specific logic inside AIL.

The proposed mapping is:

| Active retrieval | Future active perception |
|---|---|
| document query | DOM read |
| source query | accessibility-tree inspection |
| retrieval request | screenshot |
| follow-up retrieval | zoom, crop or scroll |
| evidence sufficient / early stop | goal verified / stop interacting |

Research hypothesis:

> If ACRE active retrieval reduces unnecessary source queries, the same decision logic may reduce unnecessary screenshots, vision calls and UI actions in browser/computer use.

The v0.2 retrieval result motivates testing this hypothesis: active retrieval reduced source queries by 64.4% without changing task accuracy. It does **not** establish that browser actions, screenshots or vision calls will fall by the same amount. Computer-use research must measure that separately.
