# Branches and repository history

## Branches on GitHub

| Branch | Contents |
|---|---|
| `main` | Everything: the NMPC and baseline work in the root, the RL and learned-correction work under `RL/`, the final report in `docs/Optimal_Final/`, and the README. |
| `audit/snapshot-2026-11-06` | The NMPC and baseline work and its audits and evidence, without `RL/`. |
| `payload-swing` | Sahil Gajera's latest RL, estimator and hybrid work (9 Dec 2026), with its original history. Copied into `RL/payload-swing/` on `main`. |
| `rl-endtoend-r6` | Sahil Gajera's earlier end-to-end RL work, with its original history. Copied into `RL/rl-endtoend-r6/` on `main`. |

## History rewrite on 18 December 2026

The commits on `main` and `audit/snapshot-2026-11-06` were rewritten to remove co-author trailers, so their commit hashes changed. `payload-swing` and `rl-endtoend-r6` were not touched, and their histories branch from the old `main` (commit `f15ae25`). To update an existing clone of `main`:

```
git fetch origin
git checkout main
git reset --hard origin/main
```

## Not tracked by git

These stay on the author's machine and can be regenerated or are third-party:

* `Source/`: literature and reference material.
* `Code/results/**/*.npz`: raw per-step simulation logs; rerun the experiments to regenerate them.
* `Code/results/acados_codegen/` and `Code/third_party/`: generated solver code and third-party code (acados is built from source).
