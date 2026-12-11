#!/bin/bash
# R1d: clean + pitch -0.25 deg 50/50 pool with reward ordered2 (rotor-margin cost, failure rate 2.5).  Control: no persistent exploration (2 seeds).  E1: episode-constant exploration offset sigma 0.3 (3 seeds).  Skip-guarded by job name.
cd ~/project_OCRL/Code; . /etc/profile.d/modules.sh 2>/dev/null; module load slurm >/dev/null 2>&1; A="-A fyuan3 -p short -q short"
B="--reward ordered2 --zero-init --init-std 0.2 --burnin-beta 0.05 --burnin-min 20000 --burnin-max 100000 --lr 1e-4 --pool am3_domain_imu_r1d.json"
sub() { tag=$1; shift; args="$*"
  if squeue -u ajshah1 -h -o %j | grep -qx "$tag"; then echo skip $tag; return; fi
  J=$(TAG=$tag ARGS="$args" sbatch --parsable -J $tag -t 1-00:00:00 $A scripts/turing/r1b_train.sbatch); E=$(CTRL=L:results/am3_rl/$tag/ckpt/model.zip OUT=ev10_$tag sbatch --parsable -J ev10_$tag --dependency=afterany:$J $A scripts/turing/r1c_eval10.sbatch); echo $tag train=$J eval=$E; }
for s in 0 1; do sub r1d_ctrl_s$s --seed $s $B; done
for s in 0 1 2; do sub r1d_E1_s$s --seed $s $B --persist-noise 0.3; done
