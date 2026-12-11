#!/bin/bash
#SBATCH --job-name=ocrl_p1b
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=48G
#SBATCH --time=06:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
sha256sum scripts/am3_e10_oracle2.py config/am3_domain_imu_oracle_small.json
python scripts/am3_e10_oracle2.py imu s1_line_pitch_m0.25,s2_line_pitch_m0.5,s3_line_pitch_m0.75,s4_circle_pitch_m0.5,s5_line_pitch_p0.5 --pool am3_domain_imu_oracle_small.json --workers 16 2>&1 | grep -v -i -E "warn|acados|OCP|reuse|^-L|External functions|Templated|Build completed"
