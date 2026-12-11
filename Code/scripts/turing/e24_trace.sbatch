#!/bin/bash
#SBATCH --job-name=ocrl_e24
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=5
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1
python scripts/am3_e24_bias_trace.py 2>&1 | grep -v -i -E "warn|acados|OCP|reuse|^-L|External functions|Templated|Build completed"
