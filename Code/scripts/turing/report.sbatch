#!/bin/bash
#SBATCH --job-name=ocrl_report
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:20:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
python scripts/am3_report.py results/am3_rl/comparison_N_D_L.md
