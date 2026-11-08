#!/bin/bash
#SBATCH --job-name=ocrl_e14
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=14
#SBATCH --mem=48G
#SBATCH --time=06:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
sha256sum scripts/am3_e14_contact_fidelity.py ocrl/am3_pred.py ocrl/am3_ctrl_n.py ocrl/am3_plant.py
python scripts/am3_e14_contact_fidelity.py --workers 6 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"
