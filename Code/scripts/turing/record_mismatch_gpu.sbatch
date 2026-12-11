#!/bin/bash
# Recording of nominal N vs true-model N on one contact-mismatch scenario, on a GPU node (NVIDIA EGL).  The nodes lack the glvnd dispatcher libEGL.so.1; it is provided by a separate conda prefix ~/glenv (libs only, ocrl env untouched).
#SBATCH --job-name=ocrl_recg
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --exclude=gpu-4-[11-15,21-29],gpu-6-[01-20]
#SBATCH --time=02:00:00
#SBATCH --output=%x_%j.log
hostname; nvidia-smi -L | head -1
. /etc/profile.d/modules.sh 2>/dev/null; module load ffmpeg/6.1.1 2>&1 | tail -1; source ~/miniconda3/etc/profile.d/conda.sh
if [ ! -f ~/glenv/lib/libEGL.so.1 ]; then conda create -p ~/glenv -y -c conda-forge libegl libgl libglvnd 2>&1 | tail -3; fi
if [ ! -x ~/glenv/bin/ffmpeg ]; then conda install -p ~/glenv -y -c conda-forge ffmpeg 2>&1 | tail -3; fi          # the cluster ffmpeg module did not provide a binary in batch jobs
export PATH=$HOME/glenv/bin:$PATH
ls ~/glenv/lib | grep -i "libEGL\|libGL\." | head
NV=$(ls /usr/share/glvnd/egl_vendor.d/*nvidia*.json /etc/glvnd/egl_vendor.d/*nvidia*.json 2>/dev/null | head -1); echo vendor json: $NV
if [ -z "$NV" ]; then NV=$HOME/glenv/10_nvidia.json; echo '{"file_format_version":"1.0.0","ICD":{"library_path":"libEGL_nvidia.so.0"}}' > $NV; fi
export __EGL_VENDOR_LIBRARY_FILENAMES=$NV LD_LIBRARY_PATH=$HOME/glenv/lib:$LD_LIBRARY_PATH MUJOCO_GL=egl PYOPENGL_PLATFORM=egl
conda activate ocrl; cd ~/project_OCRL/Code; export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python - <<PY
import mujoco
m = mujoco.MjModel.from_xml_string("<mujoco><worldbody><geom type='sphere' size='.1'/></worldbody></mujoco>"); d = mujoco.MjData(m); r = mujoco.Renderer(m, 64, 64); mujoco.mj_forward(m, d); r.update_scene(d); print("RENDER OK", r.render().shape)
PY
[ $? -eq 0 ] || { echo RENDER_TEST_FAILED; exit 1; }
SC=${SC:-mm_train_056}; which ffmpeg
python scripts/am3_compare.py MISMATCH_N_vs_Ntrue_$SC line --domain mm_train --scenario $SC --pair N,NT 2>&1 | tail -15
