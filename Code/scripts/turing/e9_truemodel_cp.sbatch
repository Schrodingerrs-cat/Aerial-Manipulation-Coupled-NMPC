#!/bin/bash
#SBATCH --job-name=ocrl_e9
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=14
#SBATCH --mem=48G
#SBATCH --time=06:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
sha256sum scripts/am3_e9_truemodel_cp.py ocrl/am3_pred.py ocrl/am3_ctrl_n.py ocrl/am3_plant.py
python scripts/am3_e9_truemodel_cp.py mm_train_056,mm_train_031,mm_train_001,mm_train_021,mm_train_026,mm_train_061,mm_train_066,mm_train_071,mm_train_017,mm_train_027,mm_train_057,mm_train_062,mm_train_072,mm_train_107 --workers 14 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"
