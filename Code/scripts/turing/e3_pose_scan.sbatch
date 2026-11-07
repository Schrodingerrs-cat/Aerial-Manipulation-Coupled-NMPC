#!/bin/bash
#SBATCH --job-name=ocrl_pscan
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=01:30:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1
sha256sum scripts/am3_e3_pose_scan.py ocrl/am3_pred.py ocrl/am3_ref.py config/am3_task_v1.json
python scripts/am3_e3_pose_scan.py 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"
