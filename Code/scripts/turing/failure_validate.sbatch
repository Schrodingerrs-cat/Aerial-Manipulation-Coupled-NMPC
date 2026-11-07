#!/bin/bash
# Failure validation of N on the training pool (simulation only): CPU node.  Submit: sbatch -A fyuan3 -p short -q short -t 01:00:00 scripts/turing/failure_validate.sbatch
#SBATCH --job-name=ocrl_fval
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=06:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
hostname; lscpu | grep "Model name"; python scripts/am3_failure_validate.py --workers 16 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"
