#!/bin/bash
# Robustness grid.  Env: KIND (arm|bias), OUT.
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=12:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python scripts/am3_g1_grid.py $KIND $OUT --workers 16 2>&1 | grep -E "^arm|^bias|^   |Error|Traceback"
