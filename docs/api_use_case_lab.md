# ACRE API Use-Case Lab

The Use-Case Lab is a product/API demonstration surface, not another benchmark. It exposes ten interactive causal simulators behind one generic session contract and a separate dashboard at `/use-cases`.

## Available domains

Incident Response, Procurement, Predictive Maintenance, Smart Home, Release Operations, Project Operations, Building Energy, Fleet Logistics, Scientific Experiment and Service Operations.

Each simulator owns domain truth and transitions. The lab session owns generic observations, evidence, beliefs, GoalFrontier, decisions, provenance, timeline and metrics. The ACRE core is not modified with domain-specific rules.

## Try it

Start the playground server, then open `http://localhost:8000/use-cases`. A domain can be selected from the overview cards or directly at `/use-cases/<slug>`. Start, pause, step, auto-run, reset, choose a seed/preset, inject an event and inspect the API payloads.

Ground truth is hidden by default. The toggle is a teaching aid and never feeds the decision endpoints.

## Product claim

This lab demonstrates a reusable API boundary and transparent reasoning loop. It does not claim general business autonomy, optimal planning or universal transfer.
