# ACRE-DP run artifacts

Run `python scripts/run_discovery_lab.py --playground all` to create timestamped, immutable run directories. Blocked experiments still receive manifests and summaries, but no synthetic scores.

Expected subdirectories: `unsupervised`, `perception`, `cs2`, `active_perception`, `rl_teacher`, `world_model`, and `transfer`.
