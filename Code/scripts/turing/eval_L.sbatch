#!/bin/bash
# One trained L run (array task i -> i-th run directory *_p4_s*) on the failure set + up to 60 retention scenarios of the test list.  Needs test_N.json (job eval_n_d).  Skips runs without a final model.
#SBATCH --job-name=ocrl_evL
#SBATCH --nodes=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=06:00:00
#SBATCH --constraint=Intel
#SBATCH --output=%x_%A_%a.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
if [ -n "$TAGLIST" ]; then tag=$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" $TAGLIST); else tag=$(ls -d results/am3_rl/*_p4_s* | sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" | xargs -n1 basename); fi          # TAGLIST: file with one run tag per line
[ -n "$tag" ] && [ -f results/am3_rl/$tag/ckpt/model.zip ] || { echo "no model for $tag"; exit 0; }
F=payload,contact,propulsion,disturbance_slow,disturbance_sudden
python scripts/am3_failure_validate.py --pool am3_domain_mm_test.json --families $F --ctrl L:results/am3_rl/$tag/ckpt/model.zip --only test_N --classes candidate,limit,pass --cap-pass 60 --out test_L_$tag --workers 8 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"
