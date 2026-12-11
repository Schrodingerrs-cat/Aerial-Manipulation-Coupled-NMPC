#!/bin/bash
# Biased random test only (original seed-6007 stream).  Env: MODEL, OUT.
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=03:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python scripts/am3_c4_eval.py $OUT $MODEL --workers 8 2>&1 | grep -E "^biased|^student|Error|Traceback"
