#!/bin/bash
# Larger / other shapes at baseline speed: static feasibility, then N clean and with mild contact mismatch.
#SBATCH --job-name=ocrl_e19
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=04:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OCRL_TASK_CONFIG=am3_task_v1_shapes.json OCRL_SWEEP_OUT=e19_shapes_sweep.json
F='warn|acados|OCP|reuse|^-L|External functions|Templated|Build completed'
sha256sum scripts/am3_e18_credible_sweep.py config/am3_task_v1_shapes.json
echo "#### feasibility"; python scripts/am3_feasibility.py line_L16 line_vertical_L12 line_diagonal_L17 circle_R4 circle_R6 square_10 zigzag_14 triangle_big hexagon_R6 2>&1 | grep -v -i -E "$F" | cut -c1-400 | tail -20
echo "#### sweep"; python scripts/am3_e18_credible_sweep.py --workers 16 2>&1 | grep -v -i -E "$F"
