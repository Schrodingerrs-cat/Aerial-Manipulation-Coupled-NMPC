#!/bin/bash
# N and D on the fresh test list (all five families, 3 noise seeds + mismatch-free run); N's classes define the failure / retention sets for the L evaluation.
#SBATCH --job-name=ocrl_evND
#SBATCH --nodes=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=12:00:00
#SBATCH --constraint=Intel
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
F=payload,contact,propulsion,disturbance_slow,disturbance_sudden; P=am3_domain_mm_test.json
python scripts/am3_failure_validate.py --pool $P --families $F --out test_N --workers 16 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"
python scripts/am3_failure_validate.py --pool $P --families $F --ctrl D --out test_D --workers 16 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"
