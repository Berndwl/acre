# ACRE RL Teacher

This phase does not revisit the parked learned ActionCandidate selector. The new interface lets ACRE select experiences: reset state, region, difficulty and targeted repetitions. Reward and RL architecture remain fixed across conditions.

Conditions: normal RL, random curriculum, LLM teacher, ACRE teacher and LLM+ACRE teacher. The primary metric is environment interactions to a fixed performance target, with post-training distribution shift.
