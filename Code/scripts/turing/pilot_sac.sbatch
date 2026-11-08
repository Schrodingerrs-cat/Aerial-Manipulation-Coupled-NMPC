#!/bin/bash
# Limited contact-focused SAC pilot (one run).  SAC, 'ordered' reward, near-zero start, no curriculum, pool = config/am3_domain_mm_pilot_train.json.  Resumable: rerun the same command.
#SBATCH --job-name=ocrl_pilot
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=6
#SBATCH --mem=16G
#SBATCH --gres=gpu:1
#SBATCH --exclude=gpu-4-[11-15,21-29],gpu-6-[01-20]
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
sha256sum scripts/am3_train.py ocrl/am3_rl.py config/am3_domain_mm_pilot_train.json
python scripts/am3_train.py pilot_sac_ordered_s${SEED:-0} --algo sac --reward ordered --curriculum 0 --seed ${SEED:-0} --envs 5 --steps ${STEPS:-600000} --device cuda --pool am3_domain_mm_pilot_train.json --noise-aug
