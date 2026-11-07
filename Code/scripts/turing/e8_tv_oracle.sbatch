#!/bin/bash
#SBATCH --job-name=ocrl_e8
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=48G
#SBATCH --time=08:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
sha256sum scripts/am3_e8_tv_oracle.py ocrl/am3_ctrl_corr.py ocrl/am3_nmpc.py
python scripts/am3_e8_tv_oracle.py ${IDS:-mm_train_030,mm_train_045,mm_train_080,mm_train_105,mm_train_020,mm_train_056,mm_train_031,mm_train_017,mm_train_027} 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"
