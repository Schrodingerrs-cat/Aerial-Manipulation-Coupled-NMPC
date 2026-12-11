#!/bin/bash
# Track B learned attitude-bias estimator (DAgger from the oracle).  Env: TAG, ARGS.
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=1-00:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python scripts/am3_b1_bias.py $TAG $ARGS 2>&1 | grep -v -i -E "acados|OCP|reuse|warn"
