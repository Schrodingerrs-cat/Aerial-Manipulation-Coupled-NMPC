#!/bin/bash
# Submit the R1 runs once (skip-guarded by job name), each followed by its evaluation job.  Base config B = SAC, ordered reward, zero-init actor, exploration std 0.2, critic burn-in (beta 0.05, 20k-100k steps), lr 1e-4, auto entropy, T_discount 30 s.
cd ~/project_OCRL/Code; . /etc/profile.d/modules.sh 2>/dev/null; module load slurm >/dev/null 2>&1; A="-A fyuan3 -p short -q short"
B="--reward ordered --zero-init --init-std 0.2 --burnin-beta 0.05 --burnin-min 20000 --burnin-max 100000 --lr 1e-4"
sub() { tag=$1; shift; args="$*"
  if squeue -u ajshah1 -h -o %j | grep -qx "r1_$tag"; then echo skip $tag; return; fi
  J=$(TAG=r1_$tag ARGS="--seed ${SEED:-0} $args" sbatch --parsable -J r1_$tag -t 1-00:00:00 $A scripts/turing/r1_train.sbatch); E=$(TAG=r1_$tag sbatch --parsable -J r1e_$tag --dependency=afterany:$J $A scripts/turing/r1_eval.sbatch); echo $tag train=$J eval=$E; }
SEED=0 sub B_s0 $B; SEED=1 sub B_s1 $B; SEED=2 sub B_s2 $B
SEED=0 sub V1_shaped ${B/ordered/shaped}
SEED=0 sub V2_entfixed $B --ent-coef 0.01
SEED=0 sub V3_gamma5s $B --tdiscount 5
SEED=0 sub V5_noburnin --reward ordered --zero-init --init-std 0.2 --lr 1e-4
SEED=0 sub V6_lr3e4 ${B/--lr 1e-4/--lr 3e-4}
squeue -u ajshah1 -h -o "%i %j %T"
