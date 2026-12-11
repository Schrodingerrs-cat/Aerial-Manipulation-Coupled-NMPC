#!/bin/bash
# SAC residual RL on top of the frozen controller C.  Env: TAG, ARGS.
#SBATCH --nodes=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=1-00:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python scripts/${SCRIPT:-am3_rl_control_train.py} $TAG $ARGS 2>&1 | grep --line-buffered -v -i -E "acados|OCP|reuse|warn"
