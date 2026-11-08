#!/bin/bash
cd ~/project_OCRL/Code; . /etc/profile.d/modules.sh 2>/dev/null; module load slurm >/dev/null 2>&1; A="-A fyuan3 -p short -q short"
squeue -u ajshah1 -h -o %j | grep -qx e10_payload2 && echo skip payload2 || echo payload2 $(TAG=payload2 IDS=mm_train_045,mm_train_080,mm_train_105,mm_train_020 sbatch --parsable -J e10_payload2 $A scripts/turing/e10_oracle2.sbatch)
squeue -u ajshah1 -h -o %j | grep -qx e10_contact0 && echo skip contact0 || echo contact0 $(TAG=contact0 IDS=mm_train_021,mm_train_071,mm_train_136,mm_train_226,mm_train_266 sbatch --parsable -J e10_contact0 $A scripts/turing/e10_oracle2.sbatch)
squeue -u ajshah1 -h -o %j | grep -qx e10_contact1 && echo skip contact1 || echo contact1 $(TAG=contact1 IDS=mm_train_026,mm_train_076,mm_train_146,mm_train_231,mm_train_271 sbatch --parsable -J e10_contact1 $A scripts/turing/e10_oracle2.sbatch)
squeue -u ajshah1 -h -o %j | grep -qx e10_contact2 && echo skip contact2 || echo contact2 $(TAG=contact2 IDS=mm_train_031,mm_train_081,mm_train_156,mm_train_236,mm_train_286 sbatch --parsable -J e10_contact2 $A scripts/turing/e10_oracle2.sbatch)
squeue -u ajshah1 -h -o %j | grep -qx e10_contact3 && echo skip contact3 || echo contact3 $(TAG=contact3 IDS=mm_train_056,mm_train_106,mm_train_171,mm_train_246 sbatch --parsable -J e10_contact3 $A scripts/turing/e10_oracle2.sbatch)
squeue -u ajshah1 -h -o %j | grep -qx e10_contact4 && echo skip contact4 || echo contact4 $(TAG=contact4 IDS=mm_train_061,mm_train_121,mm_train_181,mm_train_251 sbatch --parsable -J e10_contact4 $A scripts/turing/e10_oracle2.sbatch)
