#!/bin/bash
# R1 training run (NMPC + learned correction, SAC) on the trivial scenario.  Env: TAG, ARGS (extra train.py arguments).
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=6
#SBATCH --mem=16G
#SBATCH --gres=gpu:1
#SBATCH --exclude=gpu-4-[11-15,21-29],gpu-6-[01-20]
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
sha256sum scripts/am3_train.py ocrl/am3_rl.py ocrl/am3_episode.py config/am3_domain_imu_r1b.json
echo "ARGS: $ARGS"
python scripts/am3_train.py $TAG --algo sac --curriculum 0 --envs 5 --steps ${STEPS:-300000} --device cuda --pool am3_domain_imu_r1b.json $ARGS
