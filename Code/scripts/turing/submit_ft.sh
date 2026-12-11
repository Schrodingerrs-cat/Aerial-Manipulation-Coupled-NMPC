#!/bin/bash
# SAC fine-tuning from the cloned actor bc_s0 on the clean + pitch -0.25 pool; critic-first burn-in so the actor stays at the clone until the critic fits it.
cd ~/project_OCRL/Code; . /etc/profile.d/modules.sh 2>/dev/null; module load slurm >/dev/null 2>&1; A="-A fyuan3 -p short -q short"
B="--reward ordered2 --init-from results/am3_rl/bc_s0/ckpt/model.zip --init-std 0.1 --burnin-beta 0.05 --burnin-min 20000 --burnin-max 100000 --lr 1e-4 --pool am3_domain_imu_r1d.json"
for s in 0 1 2; do tag=ft_s$s
  J=$(TAG=$tag ARGS="--seed $s $B" sbatch --parsable -J $tag -t 1-00:00:00 $A scripts/turing/r1b_train.sbatch); E=$(CTRL=L:results/am3_rl/$tag/ckpt/model.zip OUT=ev10_$tag sbatch --parsable -J ev10_$tag --dependency=afterany:$J $A scripts/turing/r1c_eval10.sbatch); echo $tag train=$J eval=$E; done
