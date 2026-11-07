#!/bin/bash
# Reproduce the first-reset worker crash seen on gpu-4-* nodes: build the env directly (no subprocess) and take 20 steps.
#SBATCH --job-name=ocrl_probe
#SBATCH --nodes=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:20:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1
hostname; lscpu | grep "Model name"
python -X faulthandler -c "
import json; from ocrl.am3_rl import CorrectionEnv
pool=json.load(open('config/am3_domain_mm_train.json'))['scenarios']; e=CorrectionEnv(seed=0,pool=pool,reward='sparse'); o,_=e.reset(); print('reset ok')
for i in range(20): e.step(e.action_space.sample())
print('steps ok')" 2>&1 | tail -25
