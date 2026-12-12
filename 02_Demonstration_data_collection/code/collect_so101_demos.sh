#!/usr/bin/env bash
# Collect SO-101 teleoperation demonstrations (one LeRobot dataset per take).
#
# On 2026-11-13 these commands were typed directly into the Ubuntu (WSL)
# terminal as a loop, five takes per session (takes 6-10, 11-15, 16-20).
# This file puts that loop into one script. The LeRobot options are the ones
# used for the 20 demonstrations; only the serial ports and the camera folder
# are replaced by environment variables.
#
# Each take:
#   1. Enter to start, then record 35 s with the leader arm
#      (camera 640x480 from the Windows publisher, 30 fps).
#   2. Type the result (success / failure).
#   3. Enter, then 30 s of teleoperation without recording to move the arms
#      back to the start pose. Put the workpiece back afterwards.
#
# Before running:
#   - On Windows, start so101_camera_share.py and keep it running.
#   - export SO101_ROBOT_PORT=/dev/serial/by-id/<follower-port>
#     export SO101_LEADER_PORT=/dev/serial/by-id/<leader-port>
#     export SO101_CAMERA_SHARE=/mnt/c/Users/<windows-user>/so101-camera-share
#
# Usage: bash collect_so101_demos.sh [first_take] [last_take]   (default: 1 5)
set -u

first=${1:-1}
last=${2:-5}
: "${SO101_ROBOT_PORT:?set SO101_ROBOT_PORT to the follower serial port}"
: "${SO101_LEADER_PORT:?set SO101_LEADER_PORT to the leader serial port}"
: "${SO101_CAMERA_SHARE:?set SO101_CAMERA_SHARE to the folder with latest.jpg}"
here=$(cd "$(dirname "$0")" && pwd)

session_tag="$(date +%Y%m%d_%H%M%S)"
robot_args=(
  --robot.type=so101_follower
  --robot.port="$SO101_ROBOT_PORT"
  --robot.id=white_follower
  '--robot.max_relative_target={"shoulder_pan":3,"shoulder_lift":4,"elbow_flex":4,"wrist_flex":3,"wrist_roll":3,"gripper":3}'
  --robot.disable_torque_on_disconnect=false
  --teleop.type=so101_leader
  --teleop.port="$SO101_LEADER_PORT"
  --teleop.id=black_leader
)
camera='{"workspace":{"type":"so101_shared_jpeg","fps":30,"width":640,"height":480,"path":"'"$SO101_CAMERA_SHARE"'/latest.jpg"}}'

for trial in $(seq "$first" "$last"); do
  printf '\n========== 通算%s件目 ==========\n' "$trial"
  echo "ワーク・両アームは開始位置ですか？ 手は画面から離れていますか？"
  read -r -p "準備完了ならEnter（終了はq＋Enter）: " answer
  if [ "$answer" = "q" ]; then
    break
  fi

  if ! python "$here/record_shared_camera.py" \
    "${robot_args[@]}" \
    --robot.cameras="$camera" \
    --dataset.repo_id="local/so101_manual_${session_tag}_take${trial}" \
    --dataset.single_task="Pick up the yellow object and place it in the red container." \
    --dataset.fps=30 \
    --dataset.episode_time_s=35 \
    --dataset.num_episodes=1 \
    --dataset.push_to_hub=false \
    --display_data=false \
    --play_sounds=false; then
    echo "記録でエラーが発生しました。ここで停止します。"
    break
  fi

  printf '\n通算%s件目の保存処理が終了しました。\n' "$trial"
  read -r -p "結果を入力してください（成功／失敗など）: " result
  printf '通算%s件目: %s\n' "$trial" "$result"

  if [ "$trial" -lt "$last" ]; then
    read -r -p "アームを元へ戻す操作を始めるならEnter（終了はq＋Enter）: " answer
    if [ "$answer" = "q" ]; then
      break
    fi
    echo "接続後、リーダーで開始姿勢へ戻してください。録画なし・30秒です。"
    if ! lerobot-teleoperate \
      "${robot_args[@]}" \
      --fps=30 \
      --teleop_time_s=30; then
      echo "戻す操作でエラーが発生しました。ここで停止します。"
      break
    fi
    echo "追従が終了しました。ワークを容器から開始位置へ戻してください。"
    echo "手を画面から離してから、次の記録を開始してください。"
  fi
done
echo "セッション識別番号: $session_tag"
