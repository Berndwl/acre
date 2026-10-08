# Attention and events

`POST /v2/events` persists an event, deduplicates by event id, and compares type/entity with each run's attention policy. Irrelevant events are ignored.

Verified or authoritative matching events may update run state and resume a run waiting for that event. Unverified events never become state: their ids are queued in `pending_event_verification`, and the attention decision is `VERIFY`.

The trace records the untrusted event provenance and attention decision. This alpha proves trusted resume, duplicate suppression, and the untrusted verification boundary. Precision/recall and adversarial event-injection benchmarks remain pending.
