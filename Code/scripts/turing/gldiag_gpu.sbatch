#!/bin/bash
#SBATCH --job-name=gldiag
#SBATCH --gres=gpu:1
#SBATCH --exclude=gpu-4-[11-15,21-29],gpu-6-[01-20]
#SBATCH --time=00:10:00
#SBATCH --output=gldiag_gpu_%j.log
hostname; nvidia-smi -L | head -2; ldconfig -p | grep -i "libEGL\|libGL\.\|nvidia-egl\|OSMesa" | head -8
. /etc/profile.d/modules.sh 2>/dev/null; module load ffmpeg/6.1.1 2>&1 | tail -1
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl
GL=${TMPDIR:-/tmp}/gl_$SLURM_JOB_ID; mkdir -p $GL; for l in EGL GL GLX GLdispatch OpenGL; do f=$(ldconfig -p | awk -v n="lib$l.so" '$1 ~ "^"n"\\.so" {print $NF; exit}'); [ -n "$f" ] && ln -sf $f $GL/lib$l.so; done; ls $GL; export LD_LIBRARY_PATH=$GL:$LD_LIBRARY_PATH
MUJOCO_GL=egl PYOPENGL_PLATFORM=egl python - <<PY
import mujoco, numpy as np
m = mujoco.MjModel.from_xml_string("<mujoco><worldbody><geom type='sphere' size='.1'/></worldbody></mujoco>"); d = mujoco.MjData(m); r = mujoco.Renderer(m, 64, 64); mujoco.mj_forward(m, d); r.update_scene(d); print("render ok", r.render().shape)
PY
