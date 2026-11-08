#!/bin/bash
# N and tuned D on the pilot development panel (3 noise seeds + mismatch-free).
#SBATCH --job-name=ocrl_pev
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=04:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
F=contact,nominal; P=am3_domain_mm_pilot_dev.json
python scripts/am3_failure_validate.py --pool $P --families $F --ctrl N --out pilot_N --workers 16 2>&1 | tail -3
python scripts/am3_failure_validate.py --pool $P --families $F --ctrl D_tuned --out pilot_Dt --workers 16 2>&1 | tail -3
