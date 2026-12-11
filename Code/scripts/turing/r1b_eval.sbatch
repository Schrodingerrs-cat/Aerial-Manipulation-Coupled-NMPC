#!/bin/bash
# Evaluate an R1 checkpoint: deterministic policy, scenario noise seeds +0 (training seed), +1000, +2000, and the mismatch-free run.  Env: TAG.
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python scripts/am3_failure_validate.py --pool am3_domain_imu_r1b.json --families imu --ctrl L:results/am3_rl/$TAG/ckpt/model.zip --out r1b_eval_$TAG --workers 4 2>&1 | tail -4
python - <<PY
import json; o = json.load(open("results/am3_rl/r1b_eval_$TAG.json"))[0]; print("EVAL $TAG:", [(r["off"], r["clean"], r["ok"], r["failed"][:3], r["abort"]) for r in o["runs"]])
PY
