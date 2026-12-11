#!/bin/bash
#SBATCH --job-name=ocrl_e21
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=03:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OCRL_TASK_CONFIG=am3_task_v1_shapes.json
sha256sum scripts/am3_e21_curved_wall.py ocrl/am3_plant.py
python scripts/am3_e21_curved_wall.py --workers 16 2>&1 | grep -v -i -E "warn|acados|OCP|reuse|^-L|External functions|Templated|Build completed"
