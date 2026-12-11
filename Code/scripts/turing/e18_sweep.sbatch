#!/bin/bash
# Credible-failure search for nominal N (speed ladder, then mild contact mismatch) + static feasibility of the faster paths.
#SBATCH --job-name=ocrl_e18
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=04:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OCRL_TASK_CONFIG=am3_task_v1_speeds.json
F='warn|acados|OCP|reuse|^-L|External functions|Templated|Build completed'
sha256sum scripts/am3_e18_credible_sweep.py config/am3_task_v1_speeds.json
echo "#### feasibility"; python scripts/am3_feasibility.py line_T3 line_T2 line_T1.5 line_T1 circle_T8 circle_T6 circle_T5 circle_T4 circle_T3 rounded_triangle_T8 rounded_triangle_T6 rounded_triangle_T5 rounded_triangle_T4 2>&1 | grep -v -i -E "$F" | cut -c1-400 | tail -20
echo "#### sweep"; python scripts/am3_e18_credible_sweep.py --workers 16 2>&1 | grep -v -i -E "$F"
