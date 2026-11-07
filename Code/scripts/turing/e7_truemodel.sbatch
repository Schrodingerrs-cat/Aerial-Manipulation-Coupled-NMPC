#!/bin/bash
# Audit gate E7: 2x2 (nominal vs true-model N) x (baseline pose vs pose ablation alt1).  Baseline files untouched; pose selected by OCRL_TASK_CONFIG.
#SBATCH --job-name=ocrl_e7
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=11
#SBATCH --mem=48G
#SBATCH --time=08:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
hostname; lscpu | grep "Model name"; sha256sum scripts/am3_e7_truemodel.py ocrl/am3_pred.py ocrl/am3_nmpc.py ocrl/am3_ctrl_n.py ocrl/am3_task.py config/am3_task_v1.json config/am3_task_v1_pose_alt1.json config/am3_acceptance_v2.json
echo "=== baseline pose"; python scripts/am3_e7_truemodel.py base --workers 11 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"
echo "=== pose alt1"; OCRL_TASK_CONFIG=am3_task_v1_pose_alt1.json python scripts/am3_e7_truemodel.py alt1 --workers 11 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"
