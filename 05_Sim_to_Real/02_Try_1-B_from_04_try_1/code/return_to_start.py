"""Move the SO-101 follower back to the take02 start pose (real episode 1, frame 0) with torque ON.

Used between evaluation trials instead of aligning by hand. Phases, each slow and joint-limited:
  0. open the gripper to at least 45 (drops a held box where it is)
  1. retract: shoulder_lift, elbow_flex, wrist_flex  (lifts the arm away from table / bowl first)
  2. rotate:  shoulder_pan, wrist_roll
  3. gripper to the take02 start opening
Safety:
  - calibration on the motors must equal the saved file; position mode required; nothing else is written
  - each command step is <= 0.4 deg (body) / 0.5 (gripper) at 20 Hz  (= 8 deg/s)
  - each command stays within 3 deg of the measured position, so a blocked joint is not forced
  - per-phase timeout 30 s, Ctrl+C or any error -> hold at the measured position (torque stays ON)
  - torque stays ON at the end so the arm holds the start pose for the next rollout
  usage: python return_to_start.py [--preview]
"""
import argparse
import json
import math
import os
import time
from dataclasses import asdict
from pathlib import Path

import pyarrow.parquet as pq
from lerobot.motors import Motor, MotorCalibration, MotorNormMode
from lerobot.motors.feetech import FeetechMotorsBus

# Robot serial port, e.g. /dev/serial/by-id/usb-...-if00 or /dev/ttyACM0
PORT = os.environ.get('SO101_ROBOT_PORT', '<your-robot-port>')
NAMES = ['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll', 'gripper']
SHORT = dict(zip(NAMES, ['pan', 'lift', 'elbow', 'wflex', 'roll', 'grip']))
BODY = NAMES[:-1]
STEP = {n: 0.4 for n in BODY} | {'gripper': 0.5}
TRACK = 3.0
HZ = 20
GRIP_RELEASE = 45.0


class RestrictedBus(FeetechMotorsBus):
    armed = False

    def write(self, data_name, *args, **kwargs):
        if not self.armed or data_name not in ('Goal_Position', 'Torque_Enable'):
            raise RuntimeError(f'Write forbidden: {data_name}')
        return super().write(data_name, *args, **kwargs)

    def sync_write(self, data_name, *args, **kwargs):
        if not self.armed or data_name != 'Goal_Position':
            raise RuntimeError(f'Write forbidden: {data_name}')
        return super().sync_write(data_name, *args, **kwargs)

    def disconnect(self, disable_torque=False):
        return super().disconnect(disable_torque=False)


def take02_rows():
    root = Path.home() / '.cache/huggingface/lerobot/local/so101_yellow_pick_place_20_trimmed_v1'
    rows = []
    for p in sorted((root / 'data').rglob('*.parquet')):
        rows.extend(r for r in pq.read_table(p, columns=['episode_index', 'frame_index', 'observation.state']).to_pylist()
                    if r['episode_index'] == 1)
    return sorted(rows, key=lambda r: r['frame_index'])


def take02_start():
    return dict(zip(NAMES, take02_rows()[0]['observation.state']))


def take02_grasp_ready():
    """take02 frame with the widest gripper opening before the grasp (box below, jaws open, not yet closing)."""
    rows = take02_rows()
    first_half = rows[:len(rows) // 2]
    best = max(first_half, key=lambda r: r['observation.state'][5])
    print(f"grasp-ready = take02 frame {best['frame_index']} ({best['frame_index'] / 30:.1f} s)")
    return dict(zip(NAMES, best['observation.state']))


def fmt(d, ref=None):
    return '  '.join(f'{SHORT[n]}={(d[n] - ref[n]) if ref else d[n]:+6.1f}' for n in NAMES)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--preview', action='store_true', help='read and print only, no torque, no movement')
    ap.add_argument('--to', choices=['start', 'grasp'], default='start',
                    help='start: take02 start pose (default). grasp: take02 grasp-ready pose above the box '
                         '(diagnostic; must be run FROM the start pose)')
    args = ap.parse_args()
    target = take02_grasp_ready() if args.to == 'grasp' else take02_start()
    saved = json.loads((Path.home() / '.cache/huggingface/lerobot/calibration/robots/so_follower/white_follower.json').read_text())
    calibration = {n: MotorCalibration(**saved[n]) for n in NAMES}
    bus = RestrictedBus(port=PORT, calibration=calibration,
                        motors={n: Motor(i, 'sts3215', MotorNormMode.RANGE_0_100 if n == 'gripper' else MotorNormMode.DEGREES)
                                for i, n in enumerate(NAMES, 1)})

    def positions():
        p = {n: float(v) for n, v in bus.sync_read('Present_Position', num_retry=2).items()}
        if set(p) != set(NAMES) or not all(math.isfinite(v) for v in p.values()):
            raise RuntimeError('Invalid position measurement')
        return p

    def run_phase(label, goal, joints):
        nonlocal command
        print(f'--- {label}', flush=True)
        t0 = time.monotonic()
        stable = 0
        tick = 0
        while True:
            t = time.monotonic()
            meas = positions()
            for n in joints:
                step = max(-STEP[n], min(STEP[n], goal[n] - command[n]))
                command[n] = max(meas[n] - TRACK, min(meas[n] + TRACK, command[n] + step))
            bus.sync_write('Goal_Position', command)
            done = all(abs(command[n] - goal[n]) < 1e-3 and abs(meas[n] - goal[n]) <= 2.5 for n in joints)
            stable = stable + 1 if done else 0
            if tick % 20 == 0:
                print('  DELTA ' + fmt(meas, target), flush=True)
            if stable >= 5:
                return
            if time.monotonic() - t0 > 30:
                raise RuntimeError(f'{label}: not reached in 30 s (blocked or tracking error). Holding.')
            tick += 1
            time.sleep(max(0.0, 1 / HZ - (time.monotonic() - t)))

    command = {}
    try:
        bus.connect()
        actual = {n: asdict(c) for n, c in bus.read_calibration().items()}
        if actual != saved:
            raise RuntimeError('Calibration mismatch: nothing written, no movement')
        if any(int(bus.read('Operating_Mode', n, normalize=False)) != 0 for n in NAMES):
            raise RuntimeError('Position mode required: nothing written, no movement')
        start = positions()
        torque = {n: int(bus.read('Torque_Enable', n, normalize=False)) for n in NAMES}
        print('目標(take02開始) ' + fmt(target))
        print('現在             ' + fmt(start))
        print('DELTA(現在-目標) ' + fmt(start, target))
        print('Torque:', torque)
        if any(abs(start[n] - target[n]) > 150 for n in BODY):
            raise RuntimeError('A joint is more than 150 deg from target; check the arm before moving')
        if args.to == 'grasp':
            start_pose = take02_start()
            if any(abs(start[n] - start_pose[n]) > 5 for n in BODY):
                raise RuntimeError('--to grasp must start from the take02 start pose (run without --to first)')
        if args.preview:
            print('PREVIEW ONLY: no movement.')
            return 0
        if args.to == 'grasp':
            print('順番: 1)爪を開く 2)土台の回転・手首のひねり（高い姿勢のまま） 3)肩・ひじ・手首を下ろして箱の真上へ')
        else:
            print('順番: 0)爪を開く 1)肩・ひじ・手首を引き上げる 2)土台の回転・手首のひねり 3)爪を開始時の開きへ')
        print('最大 8度/秒。止めたいときは Ctrl+C（その場で保持、トルクON のまま）')
        if input('アームの周りを空けて手を離し、Enterで開始（文字入力で中止）: '):
            print('中止しました。何も動かしていません。')
            return 0
        meas = positions()
        command = dict(meas)
        bus.armed = True
        for n in NAMES:  # seed goals at the measured position BEFORE torque, so nothing jumps
            bus.write('Goal_Position', n, meas[n], num_retry=2)
        for n in NAMES:
            bus.write('Torque_Enable', n, 1, num_retry=2)
        if args.to == 'grasp':
            run_phase('1 爪を開く', target, ['gripper'])
            run_phase('2 土台の回転・手首のひねり', target, ['shoulder_pan', 'wrist_roll'])
            run_phase('3 肩・ひじ・手首を下ろす', target, ['shoulder_lift', 'elbow_flex', 'wrist_flex'])
            final = positions()
            print('到着 DELTA ' + fmt(final, target))
            print('完了: 掴む直前の姿勢でトルクON のまま保持しています。')
            return 0
        if meas['gripper'] < GRIP_RELEASE:
            run_phase('0 爪を開く', {'gripper': GRIP_RELEASE}, ['gripper'])
        run_phase('1 肩・ひじ・手首', target, ['shoulder_lift', 'elbow_flex', 'wrist_flex'])
        run_phase('2 土台の回転・手首のひねり', target, ['shoulder_pan', 'wrist_roll'])
        run_phase('3 爪', target, ['gripper'])
        final = positions()
        print('到着 DELTA ' + fmt(final, target))
        print('完了: 開始姿勢でトルクON のまま保持しています。このまま評価を実行できます。')
        return 0
    except (Exception, KeyboardInterrupt) as exc:
        if bus.armed and bus.is_connected:
            try:
                bus.sync_write('Goal_Position', positions())
                print('停止: 今の位置で保持しています（トルクON）。')
            except Exception as hold_error:
                print('保持を確認できません。動き続けるなら電源を切ってください。', repr(hold_error))
        print('理由:', repr(exc))
        return 1
    finally:
        if bus.is_connected:
            bus.disconnect(disable_torque=False)


if __name__ == '__main__':
    raise SystemExit(main())
