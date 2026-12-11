#!/bin/bash
cd ~/project_OCRL/Code
sbatch -J ev10_N --export=ALL,CTRL=N,OUT=ev10_N scripts/turing/r1c_eval10.sbatch
for t in r1b_B_s0 r1b_B_s1 r1b_B_s2 r1c_ctrl_s0 r1c_ctrl_s1 r1c_E1_s0 r1c_E1_s1 r1c_E1_s2; do
 sbatch -J ev10_$t --export=ALL,CTRL=L:results/am3_rl/$t/ckpt/model.zip,OUT=ev10_$t scripts/turing/r1c_eval10.sbatch; done
