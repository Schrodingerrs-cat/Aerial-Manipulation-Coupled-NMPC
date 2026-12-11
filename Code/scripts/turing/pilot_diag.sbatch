#!/bin/bash
# Diagnostic of an archived pilot checkpoint: nominal line task, zero / deterministic / stochastic policy (action magnitudes), and the policy on the pilot development panel.  TAG env selects the archived run.
#SBATCH --job-name=ocrl_pdg
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=03:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
M=results/am3_rl/_archive_pilot_v1/ckpt/model.zip
python scripts/am3_policy_diag.py $M 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse\|^-L\|External\|Templated\|Build"
python scripts/am3_failure_validate.py --pool am3_domain_mm_pilot_dev.json --families contact,nominal --ctrl L:$M --out pilot_L_v1_278k --workers 16 2>&1 | tail -3
