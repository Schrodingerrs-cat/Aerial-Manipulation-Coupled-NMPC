#!/bin/bash
# D (EKF correction) at 1x / 2x / 4x correction authority on the families N fails (payload, contact, propulsion), 4 scenarios per family x path.  CPU node, simulation only.
#SBATCH --job-name=ocrl_auth
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for sc in 1 2 4; do echo "== D authority x$sc"; OCRL_D_SCALE=$sc python scripts/am3_pool_pass.py --ctrl D --families payload,contact,propulsion --per 4 --workers 16 --out sweep_D_x$sc 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"; done
