#!/bin/bash
# After N failure validation: run D on N's failures, build training pool v2, submit the 24-run training array on it.  Self-contained; submit once (CPU node).
#SBATCH --job-name=ocrl_pipe
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=08:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
hostname; lscpu | grep "Model name"
python scripts/am3_failure_validate.py --ctrl D --only failure_validation --out failure_validation_D --workers 16 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"
python scripts/am3_build_pool.py failure_validation failure_validation_D am3_domain_mm_train_v2.json
module load slurm; POOL=am3_domain_mm_train_v2.json STEPS=2000000 sbatch -A fyuan3 -p short -q short -t 1-00:00:00 scripts/turing/train_array.sbatch
