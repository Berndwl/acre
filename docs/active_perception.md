# Active Perception

The v0.1 environment is a lightweight generated 2D evidence scene with a hidden mug-or-bowl identity, partial visibility, asymmetric occlusion, and observation costs. Policies see evidence, never evaluator identity.

Conditions are random view, greedy visibility confidence, model-style zoom selection, and ACRE value-of-information selection. The primary metric is observations to correct identification; accuracy, moves, model calls, and total observation cost are also retained.

The environment is intentionally small. A successful result justifies a harder identity/location/object-permanence variant, not a claim about general robotic perception.
