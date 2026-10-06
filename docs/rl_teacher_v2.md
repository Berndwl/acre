# RL Teacher v2

The executable adapter uses Gymnasium `CartPole-v1` and Stable-Baselines3 DQN with the same policy class, optimizer family, reward, and budget in every condition. Teachers may select gravity/exposure order; IID and shifted-gravity performance are evaluated after each stage. Ten seeds are the default full-run gate.

R0 trains at default gravity. R1 samples gravity randomly. R2 uses an easy-to-hard proposed schedule. R3 chooses the next gravity from the latest IID/OOD evidence. R4 gates the proposed schedule on observed competence. Reward modification remains forbidden.

This is still a narrow curriculum surface. A pinned MiniGrid or highway environment remains the stronger next externalization gate.
