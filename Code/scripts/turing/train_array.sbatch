#!/bin/bash
# 2 x 2 x 2 x 3-seed training array (24 tasks): task = ((algo*2 + reward)*2 + curriculum)*3 + seed, algo: 0 sac 1 ppo, reward: 0 sparse 1 shaped, curriculum: 0 off 1 on.
# Submit (fyuan3 account; 'short' allows 12 GPUs per user for 1 day, 'long' 4 GPUs for 7 days):  STEPS=1000000 sbatch -A fyuan3 -p short -q short -t 1-00:00:00 scripts/turing/train_array.sbatch
# Prebuild the acados solver once BEFORE submitting (avoids concurrent code generation):  python -c "from ocrl.am3_ctrl_n import NMPC; NMPC()"
# Authority multiplier: OCRL_D_SCALE=<x> before sbatch (default 1); it is part of the run tag.
# POOL=<file in config/> trains on that pool instead of the full training pool (tag gets _p4).
# Re-submitting the same command resumes every task from its checkpoint.
#SBATCH --job-name=ocrl_rl
#SBATCH --array=0-23
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=6
#SBATCH --mem=16G
#SBATCH --gres=gpu:1
#SBATCH --exclude=gpu-4-[11-15,21-29],gpu-6-[01-20]   # gpu-6: Blackwell, torch 2.5.1+cu121 has no kernels; gpu-4: AMD EPYC / unverified CPUs, the acados build here dies with "Illegal instruction" (probe 2473403)
#SBATCH --output=%x_%A_%a.log
set -e
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
i=$SLURM_ARRAY_TASK_ID; seed=$((i % 3)); curr=$(((i / 3) % 2)); rew=$(((i / 6) % 2)); alg=$((i / 12))
ALGO=(sac ppo); REW=(sparse shaped)
python scripts/am3_train.py ${ALGO[$alg]}_${REW[$rew]}_c${curr}_a${OCRL_D_SCALE:-1}${POOL:+_p4}_s${seed} --algo ${ALGO[$alg]} --reward ${REW[$rew]} --curriculum $curr --seed $seed --envs 5 --steps ${STEPS:-1000000} --device cuda ${POOL:+--pool $POOL}
