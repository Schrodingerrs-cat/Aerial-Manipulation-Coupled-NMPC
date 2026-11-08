#!/bin/bash
# RL engineering checks + ordered-reward grid (no training).
#SBATCH --job-name=ocrl_e12r
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=04:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
mkdir -p results/audit_rl
F='warn|acados|OCP|reuse|^-L|External functions|Templated|Build completed'
sha256sum scripts/am3_e12_rl_checks.py ocrl/am3_rl.py ocrl/am3_ctrl_corr.py
for s in am3_e12_rl_checks am3_check_zero_parity am3_check_obs_parity am3_check_timeline; do echo "#### $s"; python scripts/$s.py > results/audit_rl/$s.out 2>&1; echo "#### $s exit $?"; grep -v -i -E "$F" results/audit_rl/$s.out | tail -30; done
echo "#### reward grid shaped (old) and ordered"; OCRL_REWARD=shaped python scripts/am3_reward_grid.py --workers 16 > results/audit_rl/grid_shaped.out 2>&1; OCRL_REWARD=ordered python scripts/am3_reward_grid.py --workers 16 > results/audit_rl/grid_ordered.out 2>&1
python scripts/am3_e13_reward_order.py
