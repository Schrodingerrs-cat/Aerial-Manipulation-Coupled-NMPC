#!/bin/bash
# Pool v3 pipeline: oracle span (5x5 constant corrections) on N's failures -> pool v3 -> training array -> evaluation chain.  Needs failure_validation.json and failure_validation_D.json from the earlier pipeline.
#SBATCH --job-name=ocrl_pipe3
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=10:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
hostname; lscpu | grep "Model name"
F=payload,contact,propulsion
python scripts/am3_oracle_span.py --only failure_validation --classes candidate,limit --families $F --grid 5 --out oracle_span_train --workers 16 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse" | head -3
python scripts/am3_build_pool.py failure_validation failure_validation_D oracle_span_train am3_domain_mm_train_v3.json || exit 1
A="-A fyuan3 -p short -q short"
J=$(POOL=am3_domain_mm_train_v3.json STEPS=2000000 sbatch --parsable $A -t 1-00:00:00 scripts/turing/train_array.sbatch); echo train=$J
E=$(sbatch --parsable $A -t 06:00:00 --array=0-23 --dependency=afterany:$J scripts/turing/eval_L.sbatch); echo evL=$E
sbatch --parsable $A --dependency=afterany:$E scripts/turing/report.sbatch
