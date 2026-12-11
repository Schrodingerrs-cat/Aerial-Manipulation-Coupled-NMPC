#!/bin/bash
# IMU/estimator error sweep for one controller: CTRL=N or D_tuned.
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=04:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
sha256sum scripts/am3_e23_imu_sweep.py ocrl/am3_episode.py
python scripts/am3_e23_imu_sweep.py --ctrl ${CTRL:-N} --workers 16 2>&1 | grep -v -i -E "warn|acados|OCP|reuse|^-L|External functions|Templated|Build completed"
