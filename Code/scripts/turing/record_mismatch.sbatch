#!/bin/bash
# Recording: nominal N vs true-model N on one contact-mismatch scenario (default mm_train_056).  Needs ffmpeg + EGL/osmesa rendering on the node.
#SBATCH --job-name=ocrl_rec
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=02:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
. /etc/profile.d/modules.sh 2>/dev/null; module load ffmpeg/6.1.1 mesa/25.0.5 2>&1 | tail -1
GL=${TMPDIR:-/tmp}/gl_$SLURM_JOB_ID; mkdir -p $GL; for d in $(echo $LD_LIBRARY_PATH | tr ":" "\n"); do for l in EGL GL OSMesa GLX GLdispatch; do f=$(ls $d/lib$l.so.* 2>/dev/null | head -1); [ -n "$f" ] && ln -sf $f $GL/lib$l.so; done; done; ls $GL; export LD_LIBRARY_PATH=$GL:$LD_LIBRARY_PATH          # PyOpenGL looks for unversioned names
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MUJOCO_GL=${MUJOCO_GL:-egl} PYOPENGL_PLATFORM=${PYOPENGL_PLATFORM:-egl}
which ffmpeg; SC=${SC:-mm_train_056}
python scripts/am3_compare.py MISMATCH_N_vs_Ntrue_$SC line --domain mm_train --scenario $SC --pair N,NT 2>&1 | tail -15
