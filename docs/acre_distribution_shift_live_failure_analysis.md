# ACRE-DS-LIVE v0.1 Failure Analysis

## Stochasticity: live-reproduced

The live worker used server-side `/random` plus conditional server `/give` commands. Scenario 806 at 60/40 succeeded. Scenarios 804 at 95/5 and 805 at 80/20 produced real inventory mixtures (`quartz` plus `brick`) and ended after repeated non-progressing actions without the goal. Both are classified `STOCHASTICITY_AS_CHANGE_FAILURE`.

This is stronger than a prediction mismatch alone: the unexpected server outcome changed downstream action progress and prevented goal completion. The exact random sequence is recorded in the Mineflayer inventory trace; an independently reset, byte-for-byte server RNG replay was not claimed.

## Partial observability: not reproduced

The hidden block was omitted from the controller's initial scenario information and initial visible observation. After five movement actions, ACRE selected the real `OBSERVE` action at step 6; the worker returned real block observations from `bot.blockAt`, after which all three episodes completed. There were no blocked mining retries before observation.

## Delayed effects: contained calibration weakness

The live worker scheduled output against observed Minecraft `gameTime`, not a Python step counter. Both 20- and 60-tick delay episodes completed, but four prediction mismatches were recorded before the delayed output became available.

## Smoke families

Noisy evidence, server scoreboard drift, and competing goals all passed their single live smoke episode. These one-episode results are directional only.
