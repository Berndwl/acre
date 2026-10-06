# Learned World Model Trust v2

The world-model gate collects real `(state, action, next_state)` transitions from Gymnasium CartPole and trains a small MLP normally. No failure region is encoded. Evaluation adds unseen sensor noise and compares normal versus shifted prediction error.

W0 uses no model. W1 always trusts. W2 uses a static error threshold. W3 uses contextual trust and must detect increased error before imagined transitions are admitted. Real and simulated interactions, mismatch, invalid imagined plans, and shift detection are reported separately.

Prediction error alone is not goal success. The current adapter therefore labels any conclusion partial unless a downstream policy reaches a fixed performance target with fewer real interactions.
