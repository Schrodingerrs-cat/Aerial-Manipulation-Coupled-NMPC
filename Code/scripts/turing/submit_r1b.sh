#!/bin/bash
# R1b: base config on the pitch -0.25 deg scenario, 3 seeds, each followed by its evaluation job (skip-guarded by job name).
cd ~/project_OCRL/Code; . /etc/profile.d/modules.sh 2>/dev/null; module load slurm >/dev/null 2>&1; A="-A fyuan3 -p short -q short"
B="--reward ordered --zero-init --init-std 0.2 --burnin-beta 0.05 --burnin-min 20000 --burnin-max 100000 --lr 1e-4"
for s in 0 1 2; do tag=r1b_B_s$s
  if squeue -u ajshah1 -h -o %j | grep -qx $tag; then echo skip $tag; continue; fi
  J=$(TAG=$tag ARGS="--seed $s $B" sbatch --parsable -J $tag -t 1-00:00:00 $A scripts/turing/r1b_train.sbatch); E=$(TAG=$tag sbatch --parsable -J ${tag}_eval --dependency=afterany:$J $A scripts/turing/r1b_eval.sbatch); echo $tag train=$J eval=$E; done
