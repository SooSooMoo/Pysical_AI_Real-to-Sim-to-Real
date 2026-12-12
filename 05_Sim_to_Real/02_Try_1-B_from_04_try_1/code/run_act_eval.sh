#!/usr/bin/env bash
# One real-robot ACT trial (45 s by default; SO101_EVAL_SECONDS=60 for the old length) with the SAME rollout settings as step 3
# (run_act_current_start.sh, 2026-11-13); only the policy path and the run label change.
#   usage: SO101_ROBOT_PORT=/dev/ttyACM0 bash run_act_eval.sh <pretrained_model dir> <label>
#   (SO101_ROBOT_PORT = the follower's serial port; SO101_CAMERA_DIR = folder of so101_shared_camera.py, read by rollout_warp.py)
#   e.g.   bash run_act_eval.sh ~/so101_training/act_16train_4eval_fp32_20261113_161537/checkpoints/010000/pretrained_model step3
set -u
policy="${1:?pretrained_model dir}"
label="${2:?label, e.g. step3 or cotrain}"
# 3rd arg: n_action_steps = frames executed from each 100-frame prediction before re-predicting (default 100)
nsteps="${3:-100}"
secs="${SO101_EVAL_SECONDS:-45}"   # real demos are 22-28 s; 45 s leaves margin (step-3 evals used 60)
[[ "$nsteps" =~ ^[0-9]+$ && "$nsteps" -ge 1 && "$nsteps" -le 100 ]] || { echo "n_action_steps must be 1..100"; exit 1; }
label="${label}_n${nsteps}"
[ -f "$policy/config.json" ] || { echo "config.json not found in $policy"; exit 1; }
run_tag="$(date +%Y%m%d_%H%M%S)"
eval_name="rollout_eval_${label}_${run_tag}"  # lerobot-rollout requires names starting with rollout_
eval_root="$HOME/.cache/huggingface/lerobot/local/$eval_name"
eval_log="$HOME/so101_training/${eval_name}.log"
mkdir -p "$HOME/so101_training"
source "$HOME/venvs/lerobot/bin/activate"
# Software camera correction (rotate/shift each frame to the take02 view) is ON when
# ~/so101_training/cam_warp.json exists. Set SO101_CAM_WARP=off to disable it.
rollout_py="$HOME/so101_training/rollout_warp.py"
warp="$HOME/so101_training/cam_warp.json"
if [[ "${SO101_CAM_WARP:-}" != off && -f "$warp" ]]; then export SO101_CAM_WARP="$warp"; else unset SO101_CAM_WARP; fi
echo "policy: $policy"
echo "camera warp: ${SO101_CAM_WARP:-OFF}"
echo "n_action_steps: $nsteps"
echo "trial seconds: $secs"
read -r -p "${secs}秒のACT評価。爪と周囲の空間を確認し、手を離してEnter（文字入力で中止）: " answer
if [[ -n "$answer" ]]; then exit 0; fi
python "$rollout_py" \
  --strategy.type=episodic --inference.type=sync \
  --policy.path="$policy" \
  --policy.device=cuda --policy.use_amp=false --policy.n_action_steps="$nsteps" \
  --robot.type=so101_follower \
  --robot.port="${SO101_ROBOT_PORT:-<your-robot-port>}" \
  --robot.id=white_follower \
  --robot.cameras='{"workspace":{"type":"so101_shared_jpeg","fps":30,"width":640,"height":480}}' \
  --robot.max_relative_target='{"shoulder_pan":3,"shoulder_lift":4,"elbow_flex":4,"wrist_flex":3,"wrist_roll":3,"gripper":3}' \
  --robot.disable_torque_on_disconnect=false --return_to_initial_position=false \
  --fps=30 --dataset.repo_id="local/$eval_name" --dataset.root="$eval_root" \
  --dataset.no_stamp=true --dataset.fps=30 --dataset.num_episodes=1 \
  --dataset.episode_time_s="$secs" --dataset.reset_time_s=0 \
  --dataset.single_task="Pick up the yellow object and place it in the red container." \
  --dataset.push_to_hub=false --dataset.streaming_encoding=true \
  --dataset.encoder_threads=2 --dataset.rgb_encoder.vcodec=h264 \
  --dataset.rgb_encoder.preset=fast --display_data=false --play_sounds=false \
  2>&1 | tee "$eval_log"
eval_status=${PIPESTATUS[0]}
echo "終了コード: $eval_status"
echo "評価データ保存先: $eval_root"
echo "実行ログ保存先: $eval_log"
exit "$eval_status"
