# Hypotheses and bounded value of information

Runs may carry competing hypotheses. Each hypothesis has a statement, status, supporting and contradicting evidence ids, and discriminator requirements.

The ordinary frontier remains the default. Bounded VOI activates only when more than one hypothesis is active and an eligible requirement is explicitly named as a discriminator. The current transparent score is `information_gain / max(cost, 0.001)`. Selecting an experiment consumes the experiment budget.

Observed discriminator results can move a hypothesis to `SUPPORTED` or `CONTRADICTED`. The trace records experiment selection and hypothesis updates.

This is experimental. A focused test proves the cheaper of two equal-information discriminators is selected; it does not establish that VOI reduces end-to-end cost on a controlled benchmark. The current verdict is `INCONCLUSIVE`.
