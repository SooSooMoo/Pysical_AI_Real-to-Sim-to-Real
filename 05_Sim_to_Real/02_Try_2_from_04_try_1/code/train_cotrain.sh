#!/usr/bin/env bash
# Co-training ACT on this PC (WSL, lerobot 0.6.1) with the step-3 settings, except where noted.
#   usage: bash train_cotrain.sh <dataset_name_under_~/.cache/huggingface/lerobot/local> [steps] [batch]
# Differences from step 3 (act_16train_4eval_fp32_20261113_161537):
#   - data: real 20 episodes (repeated) + sim teacher episodes
#   - eval_split=0: real episodes are repeated, so a held-out split would leak; judge on the real robot
#   - batch 8 / 20k steps (step 3: batch 2 / 10k) because the merged data is ~10x larger
#   - image_transforms enabled (brightness/contrast/saturation/hue/sharpness/affine) to help sim-to-real
set -euo pipefail
name="${1:?dataset name}"
steps="${2:-20000}"
batch="${3:-8}"
save_freq="${SAVE_FREQ:-5000}"   # 10000 keeps only 2 checkpoints (C: is nearly full)
workers="${NUM_WORKERS:-4}"   # fewer workers = less RAM (WSL service crashed with 4 on 2026-12-08)
root="$HOME/.cache/huggingface/lerobot/local/$name"
tag="act_cotrain_${name}_b${batch}_s${steps}_$(date +%Y%m%d_%H%M%S)"
out="$HOME/so101_training/$tag"
mkdir -p "$HOME/so101_training"
source "$HOME/venvs/lerobot/bin/activate"
lerobot-train \
  --dataset.repo_id="local/$name" --dataset.root="$root" \
  --dataset.eval_split=0.0 --dataset.video_backend=pyav \
  --dataset.image_transforms.enable=true \
  --policy.type=act --policy.device=cuda --policy.use_amp=false \
  --policy.chunk_size=100 --policy.n_action_steps=100 --policy.push_to_hub=false \
  --batch_size="$batch" --num_workers="$workers" --steps="$steps" --seed=42 \
  --eval_steps=0 --save_freq="$save_freq" --log_freq=200 --wandb.enable=false \
  --output_dir="$out" 2>&1 | tee "$HOME/so101_training/$tag.log"
echo "OUTPUT_DIR $out"
