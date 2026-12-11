#!/bin/bash
# Generalisation of the cloned policy vs N: CTRL, OUT; 5 noise seeds + clean run per scenario.
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=8
#SBATCH --mem=8G
#SBATCH --time=02:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OCRL_NSEEDS=5
python scripts/am3_failure_validate.py --pool ${POOL:-am3_domain_imu_gen.json} --families imu --ctrl "$CTRL" --out $OUT --workers 8 2>&1 | tail -3
