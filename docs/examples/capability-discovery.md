# Capability discovery example

The Examples Gallery executes AUTO and HYBRID examples through the real browser SDK. The capability panel now reads the actual run and trace rather than displaying a prewritten reranker outcome.

For an AUTO run it shows:

- eligible candidates after hard policy filters;
- candidates retrieved before optional reranking;
- the final bounded candidate count;
- whether the tiny reranker was invoked, skipped, failed with hybrid fallback, or was off;
- generative-model use separately from reranker use.

The v0.1 product default is hybrid-only, so ordinary examples normally display “Experimental reranking is off for this run.” This is deliberate: the frozen benchmark did not justify enabling the model by default. Controlled traces in `results/capability_reranking_v01/end_to_end/` demonstrate both invoked and skipped paths.

