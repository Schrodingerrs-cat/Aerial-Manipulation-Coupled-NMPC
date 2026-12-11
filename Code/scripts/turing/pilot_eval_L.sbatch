#!/bin/bash
# Evaluate a pilot checkpoint on the held-out development panel (3 noise seeds + mismatch-free).  MODEL (path relative to Code/) and OUT (result tag) via environment.
#SBATCH --job-name=ocrl_pel
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=03:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
sha256sum $MODEL
python scripts/am3_failure_validate.py --pool am3_domain_mm_pilot_dev.json --families contact,nominal --ctrl L:$MODEL --out $OUT --workers 16 2>&1 | tail -3
