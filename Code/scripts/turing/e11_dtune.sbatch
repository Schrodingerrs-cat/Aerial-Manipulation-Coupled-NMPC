#!/bin/bash
#SBATCH --job-name=ocrl_e11
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=48G
#SBATCH --time=06:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
sha256sum scripts/am3_e11_dtune.py ocrl/am3_ekf.py results/am3_predictor/ekf_residuals.json config/am3_domain_mm_dev.json config/am3_domain_mm_val.json
python scripts/am3_e11_dtune.py --workers 16 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"
