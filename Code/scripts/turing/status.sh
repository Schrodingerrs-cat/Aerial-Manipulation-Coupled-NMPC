#!/bin/bash
# One-shot status of the RL runs (no polling): queue/accounting, then per run: DONE flag, steps, stage, episodes, success over the last 100 episodes.
source /etc/profile.d/modules.sh 2>/dev/null; module load slurm >/dev/null 2>&1
sacct -u $USER --starttime today -X -n --format=JobID%14,State%10,Elapsed%10,NodeList%12 | grep -v "^ *[0-9]* *\(COMPLETED\)" | head -40
cd ~/project_OCRL/Code/results/am3_rl 2>/dev/null || exit 0
for d in sac_* ppo_*; do [ -s $d/episodes.csv ] || continue
  awk -F, -v n=$d -v f=$([ -f $d/DONE ] && echo DONE || echo active) 'NR>1{s=$1; st=$2; ok[NR]=$3; w=$6} END{c=NR-1; if(c<1) exit; m=(c>100?100:c); for(i=NR-m+1;i<=NR;i++) k+=ok[i]; printf "%-26s %-6s steps %-8s stage %-3s episodes %-5d success(last %d) %.2f  steps/s %.0f\n", n, f, s, st, c, m, k/m, s/w}' $d/episodes.csv
done
