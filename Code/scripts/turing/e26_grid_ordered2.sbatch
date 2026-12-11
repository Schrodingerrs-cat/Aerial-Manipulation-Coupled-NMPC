#!/bin/bash
#SBATCH --job-name=ocrl_e26b
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=48G
#SBATCH --time=01:30:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OCRL_REWARD=ordered2
python scripts/am3_e26_learning_diag.py grid --workers 16 2>&1 | grep -v -i -E 'warn|acados|OCP|reuse|^-L|External functions|Templated|Build completed'
