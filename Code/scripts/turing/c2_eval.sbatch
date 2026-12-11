#!/bin/bash
# Track C evaluation of N and C on the same scenario lists.  Env: OUT, MODEL, POOLS.
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=04:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python scripts/am3_c2_eval.py $OUT $MODEL $POOLS --workers 8 2>&1 | grep -v -i -E "acados|OCP|reuse|warn"
