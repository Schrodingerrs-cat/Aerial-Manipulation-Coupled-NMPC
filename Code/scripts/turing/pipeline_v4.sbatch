#!/bin/bash
# Pool v4 (no representability gate) -> training array (_p4) -> eval of the new runs; plus evaluation of every earlier run (old pool / p2) on the test list.
#SBATCH --job-name=ocrl_pipe4
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:30:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
python scripts/am3_build_pool.py failure_validation failure_validation_D - am3_domain_mm_train_v4.json 2>&1 | tail -1
python - <<'PY'
import json; p = json.load(open("config/am3_domain_mm_train_v4.json")); print("v4 pool:", len(p["scenarios"]))
PY
A="-A fyuan3 -p short -q short"
ls -d results/am3_rl/*_a1_*s[0-2] 2>/dev/null | xargs -n1 basename | grep -v "_p3_\|_p4_" > old_runs.txt; wc -l old_runs.txt
EO=$(TAGLIST=old_runs.txt sbatch --parsable $A -t 06:00:00 --array=0-$(( $(wc -l < old_runs.txt) - 1 )) scripts/turing/eval_L.sbatch); echo evOld=$EO
J=$(POOL=am3_domain_mm_train_v4.json STEPS=2000000 sbatch --parsable $A -t 1-00:00:00 scripts/turing/train_array.sbatch); echo train=$J
E=$(sbatch --parsable $A -t 06:00:00 --array=0-23 --dependency=afterany:$J scripts/turing/eval_L.sbatch); echo evL=$E
echo report=$(sbatch --parsable $A --dependency=afterany:$E:$EO scripts/turing/report.sbatch)
