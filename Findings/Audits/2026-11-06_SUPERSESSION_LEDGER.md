# Supersession ledger (2026-11-06): which result group came from which code/pool, and its status
All groups are EXPLORATORY unless stated. Code commits: before 313710f nothing was committed; manifests `Code/config/am3_freeze_v{3,4,5}.json` list file hashes at their creation time. Acceptance file for all groups: `am3_acceptance_v2.json` (v3-v5 byte-identical copies).
| Group | Jobs / location | Code, pool | Status |
|---|---|---|---|
| Old pool SAC/PPO (`*_a1_s*`, 6 runs, 0.8-2M steps) | arrays 2471538/2471779 | freeze v3 code, `am3_domain_mm_train.json` (300), large initial noise | exploratory; evaluated in comparison_interim.md; none beat N |
| p2 runs (`*_p2_s*`, 15 dirs) | array 2473551 | pool v2 (107 targets incl. 60 payload + 107 retention), large initial noise; cancelled 6 Nov | exploratory; collapsed (policy diagnostic) |
| p3 (gated pool, `_aborted_gated_pool_p3/`, 12 dirs) | array 2477533 | pool v3 (1 target) | aborted, kept for the record |
| p4 (`*_p4_s*`, 12 runs, 450-650k steps) | array 2480224 (cancelled 6 Nov 19:24) | pool v4 (214), near-zero SAC init, freeze v5 code | exploratory; checkpoints archived; SAC runs were reaching curriculum stages 1-2 |
| N / D failure validation | 2473285, D on candidates in 2473429 | training list, freeze v3 code | observed failures (Controller-Failure standard: observed, not validated limitations) |
| N / D test list (seed 66) | 2474556 | freeze v5 code | N and D tuned on nothing; list partially consulted (21 earlier L runs evaluated); relabel before final claims |
| Payload diagnostics | 2474559, 2481381 (E1/E2), 2481394, 2481400, 2481414 (E5), 2481425 (E6) | commit 313710f + scripts in `Code/scripts/am3_e*` | audit evidence, `PAYLOAD_CAUSALITY.md` |
| Withdrawn statements | | | 'limit = actuator limit' (39 payload scenarios); 'payload outside span' as fact (now DERIVED quasi-static); 'payload failure is a 20 mm threshold edge' (rejected) |
