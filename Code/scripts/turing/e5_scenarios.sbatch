#!/bin/bash
# Audit gate E5 (first-event ordering, payload hover).  CPU, Intel nodes only (acados build).
#SBATCH --job-name=ocrl_e5s
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
hostname; lscpu | grep "Model name"; python -c "import mujoco,casadi,numpy,torch,stable_baselines3 as s;print('mujoco',mujoco.__version__,'casadi',casadi.__version__,'numpy',numpy.__version__,'torch',torch.__version__,'sb3',s.__version__)"
sha256sum scripts/am3_e5_trace.py ocrl/am3_plant.py ocrl/am3_episode.py ocrl/am3_nmpc.py ocrl/am3_ctrl_n.py ocrl/am3_task.py config/am3_acceptance_v2.json
python scripts/am3_e5_trace.py --workers 8 --scenarios mm_train_030,mm_train_045,mm_train_080,mm_train_105,mm_train_000,mm_train_010,mm_train_005,mm_train_020 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"
