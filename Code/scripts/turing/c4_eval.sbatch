#!/bin/bash
# Bias student evaluation.  Env: TAG (model run), OUT.  Clean lists via c2_eval with bias features, biased random test via c4_eval.
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=06:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OCRL_BIAS_FEATURES=1
M=results/am3_ctrlC/$TAG/model.npz; if [ -n "$SELECT" ]; then python scripts/am3_c5_select.py $TAG; M=results/am3_ctrlC/$TAG/model_best.npz; fi
python scripts/am3_c2_eval.py ${OUT}_heldout2 $M heldout2 val --workers 8 2>&1 | grep -E "^scenarios|FAIL|Error|Traceback"
python scripts/am3_c4_eval.py ${OUT}_biased $M --workers 8 2>&1 | grep -E "^biased|^student|Error|Traceback"
