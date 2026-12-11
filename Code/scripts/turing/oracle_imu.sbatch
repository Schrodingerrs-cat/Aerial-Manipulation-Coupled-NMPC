#!/bin/bash
#SBATCH --job-name=ocrl_p1
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=48G
#SBATCH --time=06:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
sha256sum scripts/am3_e10_oracle2.py config/am3_domain_imu_oracle.json
python scripts/am3_e10_oracle2.py imu o1_line_pitch_m1,o2_line_pitch_m2,o3_circle_pitch_m1,o4_line_roll_p3,o5_line_yaw_p2,o6_line_contact_pitch_m2_held --pool am3_domain_imu_oracle.json --workers 16 2>&1 | grep -v -i -E "warn|acados|OCP|reuse|^-L|External functions|Templated|Build completed"
