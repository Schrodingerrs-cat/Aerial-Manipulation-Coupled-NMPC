#!/bin/bash
# Throughput benchmark on one GPU node: short SAC and PPO runs (5 simulation workers), steps/s from the episode log.  Submit: sbatch -A fyuan3 -p short -q short -t 01:00:00 scripts/turing/bench.sbatch
#SBATCH --job-name=ocrl_bench
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=6
#SBATCH --mem=16G
#SBATCH --gres=gpu:1
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
hostname; nvidia-smi --query-gpu=name,memory.total --format=csv,noheader; lscpu | grep "Model name"; python -c "import torch; print('cuda', torch.cuda.is_available(), torch.__version__)"
for alg in sac ppo; do
  s=$(date +%s); python scripts/am3_train.py bench_$alg --algo $alg --reward shaped --curriculum 1 --seed 0 --envs 5 --steps 25000 --ckpt-every 12500 --device cuda 2>&1 | grep -E "^done|resumed|Error"; e=$(date +%s)
  echo "$alg wall $((e - s)) s for 25000 steps"; done
