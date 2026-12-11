#!/bin/bash
# 10 noise seeds + clean run for an R1b/R1c checkpoint (CTRL = N or L:<model.zip>), identical conditions. Env: CTRL, OUT.
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=02:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OCRL_NSEEDS=10
python scripts/am3_failure_validate.py --pool am3_domain_imu_r1b.json --families imu --ctrl "$CTRL" --out $OUT --workers 4 2>&1 | tail -3
