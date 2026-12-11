#!/bin/bash
# Compilation video of nominal N: LIST=config/am3_montage_fail.json or _pass.json, TAG=output name.  GPU node (EGL) with the glenv prefix (libEGL.so.1, ffmpeg).
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --exclude=gpu-4-[11-15,21-29],gpu-6-[01-20]
#SBATCH --time=03:00:00
#SBATCH --output=%x_%j.log
. /etc/profile.d/modules.sh 2>/dev/null; source ~/miniconda3/etc/profile.d/conda.sh
NV=$(ls /usr/share/glvnd/egl_vendor.d/*nvidia*.json /etc/glvnd/egl_vendor.d/*nvidia*.json 2>/dev/null | head -1); [ -z "$NV" ] && NV=$HOME/glenv/10_nvidia.json
export __EGL_VENDOR_LIBRARY_FILENAMES=$NV LD_LIBRARY_PATH=$HOME/glenv/lib:$LD_LIBRARY_PATH PATH=$HOME/glenv/bin:$PATH MUJOCO_GL=egl PYOPENGL_PLATFORM=egl OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
conda activate ocrl; cd ~/project_OCRL/Code; hostname; which ffmpeg
python scripts/am3_e17_montage.py $TAG $LIST 2>&1 | grep -v "EGLError\|__del__\|Traceback\|File \"\|glCheckError\|Exception ignored\|^\s" | tail -30
