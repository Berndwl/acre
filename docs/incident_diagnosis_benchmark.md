# Incident Diagnosis Lab Benchmark Specification

## 1. Domain Overview & Purpose

The **Incident Diagnosis Lab** simulates a distributed multi-service microservice infrastructure experiencing operational degradation. The agent acts as an automated site reliability engineer (SRE) investigating telemetry, health probes, service logs, and distributed trace spans to isolate the true root cause.

---

## 2. Infrastructure Architecture & Service Topology

```
                  ┌──────────────────────┐
                  │       Gateway        │
                  └──────────┬───────────┘
                             │
              ┌──────────────┴──────────────┐
              ▼                             ▼
       ┌──────────────┐              ┌──────────────┐
       │     Auth     │              │    Orders    │
       └──────┬───────┘              └──────┬───────┘
              │                             │
              ▼                             ▼
       ┌──────────────┐              ┌──────────────┐
       │    Redis     │              │   Postgres   │
       └──────────────┘              └──────┬───────┘
                                            │
                                            ▼
                                     ┌──────────────┐
                                     │   Payment    │
                                     │ ExternalMock │
                                     └──────────────┘
```

---

## 3. Injected Operational Faults

1. **`REDIS_POOL_EXHAUSTION`**: Leaked connection handles causing downstream authentication timeouts (HTTP 504).
2. **`POSTGRES_LOCK_TIMEOUT`**: Exclusive row-level transaction deadlocks on the orders table during concurrent inventory sync.
3. **`AUTH_EXPIRED_CREDENTIAL`**: Expired mTLS internal service certificates rejecting internal RPC calls.
4. **`GATEWAY_DNS_FAILURE`**: CoreDNS intermittent resolver timeouts at the ingress controller.
5. **`PAYMENT_EXTERNAL_TIMEOUT`**: Third-party external payment gateway SLA breach dropping webhook acknowledgments.

---

## 4. Diagnostic Actions

- `query_health(service)`: Probes HTTP `/healthz` endpoint (Cost: 1.0).
- `query_logs(service)`: Scans application stderr/stdout log streams (Cost: 1.0).
- `query_metrics(service)`: Inspects CPU, memory, and connection pool saturation metrics (Cost: 1.0).
- `trace_service(service)`: Inspects OpenTelemetry distributed trace spans with span latencies (Cost: 1.0).
- `submit_diagnosis(service)`: Submits definitive root-cause diagnosis, terminating episode.
