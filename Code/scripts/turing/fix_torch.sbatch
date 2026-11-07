#!/bin/bash
# One-off: replace the CPU-only torch in the ocrl env by the CUDA 12.1 build (pip skipped it because 2.5.1+cpu satisfied ==2.5.1; --no-deps would omit the nvidia runtime wheels) and verify on a GPU node.
#SBATCH --job-name=ocrl_torch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --gres=gpu:1
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl
pip install --force-reinstall torch==2.5.1+cu121 --index-url https://download.pytorch.org/whl/cu121
python -c "import torch; print('torch', torch.__version__, 'cuda available', torch.cuda.is_available(), torch.cuda.get_device_name(0)); x = torch.randn(1000, 1000, device='cuda'); print('matmul ok', float((x @ x).sum().isfinite()))"
