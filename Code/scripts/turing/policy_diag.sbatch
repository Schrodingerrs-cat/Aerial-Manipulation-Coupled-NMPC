#!/bin/bash
#SBATCH --job-name=ocrl_pol
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1
for t in sac_shaped_c1_a1_p2_s0 sac_sparse_c1_a1_p2_s0; do echo == $t; python scripts/am3_policy_diag.py results/am3_rl/$t/ckpt/model.zip 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"; done
