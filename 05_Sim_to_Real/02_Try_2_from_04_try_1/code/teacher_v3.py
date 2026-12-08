"""Scripted teacher v3: same task as v2, but the MOTION follows the real teleoperation demos phase by phase.

Why: the co-trained ACT (real + teacher_v2) learned two contradicting ways to do the task. Audit of the
20 real demos vs 86 v2 demos (2026-12-07) showed v2 opened the jaws while still approaching, carried with
the arm stretched (elbow ~17, wrist_flex ~80), rolled the wrist, ended at the bowl with jaws 45 % open,
while the real operator does (from real episodes 1/5/12, degrees in REAL units):
  start      : varied home pose (lift -104..-55, elbow 58..97, wflex 45..61), jaws 3..11 %, still ~1 s
  approach   : ~4 s to a pose ABOVE the box with jaws unchanged
  open       : arm still, pause, open jaws to 33..38 % over ~2 s, pause
  descend    : ~3 s down to the grasp pose (lift +10..+20, elbow -5..-9 vs above), settle
  close      : jaws command 18..22 % (measured stays ~26 on the box), hold
  lift       : shoulder_lift only, -15..-22 deg in ~1 s (elbow / wrist unchanged)
  carry      : shoulder_pan only, to the bowl (~-31) in ~3 s, posture unchanged
  release    : pause, open jaws to 36..44 % over ~1 s, hold
  return     : ~3 s back to a home pose (lift ~-52, elbow ~60, wflex ~50, pan ~0), jaws drift to 3..35 %
  wrist_roll : never moves (real -0.2 deg = sim -90.2 deg)
v3 reproduces this: Cartesian IK (4 joints, wrist_roll fixed) only to reach "above" and "grasp";
lift / carry / return are joint-space moves like the operator's. Output format is identical to v2
(episode.npz + images + result.json), so convert_teacher_v2.py converts it unchanged.
  isaaclab.sh -p teacher_v3.py --episodes 100 --seed 31 --visual-random --name v3prod
"""
import argparse
import json
import math
import random
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from isaaclab.app import AppLauncher

import teacher_v2 as v2

FPS, SUBSTEPS = 30, 4
ROLL_SIM_DEG = -90.2                      # real wrist_roll -0.2 deg; never moves in the real demos
HOME_REAL = {"shoulder_pan": (-3.0, 3.0), "shoulder_lift": (-75.0, -55.0), "elbow_flex": (57.0, 80.0),
             "wrist_flex": (45.0, 61.0)}  # start poses seen in the real demos (deg, real = sim units here)
ABOVE_SEED_REAL = {"shoulder_pan": 16.6, "shoulder_lift": -12.5, "elbow_flex": 51.0}  # real mean, gripper above box
END_REAL = {"shoulder_pan": (-3.0, 3.0), "shoulder_lift": (-56.0, -50.0), "elbow_flex": (58.0, 63.0),
            "wrist_flex": (48.0, 54.0)}   # where the operator parks the arm after releasing


def smooth(s):
    s = max(0.0, min(1.0, s))
    return s * s * (3 - 2 * s)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--episodes", type=int, default=3)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--left-range", type=float, nargs=2, default=[-8.5, -2.5])
    p.add_argument("--forward-range", type=float, nargs=2, default=[17.0, 25.0])
    p.add_argument("--yaw-range-deg", type=float, default=2.0,
                   help="box yaw jitter on top of the yaw that keeps the box aligned with the un-rolled gripper")
    p.add_argument("--keep-failed", action="store_true", help="keep the images of failed episodes (debug)")
    p.add_argument("--posture", choices=["real", "v2"], default="real",
                   help="real: wrist_flex follows the operator during the grasp; v2: old gripper-orientation IK")
    p.add_argument("--wflex-above-deg", type=float, nargs=2, default=[24.0, 31.0],
                   help="real demos: wrist_flex ~27 above the box")
    p.add_argument("--wflex-descend-add-deg", type=float, nargs=2, default=[3.0, 9.0],
                   help="real demos: wrist_flex ~34 at the grasp, i.e. +7 while descending")
    p.add_argument("--release-depth-cm", type=float, default=2.0, help="box bottom below the bowl rim at release")
    p.add_argument("--end-grip-pct", type=float, nargs=2, default=[3.0, 12.0], help="real demos end at ~6 %%")
    p.add_argument("--max-ee-err-mm", type=float, default=10.0)
    p.add_argument("--above-cm", type=float, default=5.0, help="height of the 'above the box' pose over the grasp pose")
    p.add_argument("--open-pct", type=float, nargs=2, default=[33.0, 38.0])
    # real: jaws stop on the box at ~26 %, operator commands ~18.6 (7 below contact). sim (v2 data): jaws stop
    # at ~30 %. Same squeeze depth in sim = 30 - (4..7) -> 23..26. Commanding 18..22 in sim squeezed 8..12 below
    # contact and the box squirted out sideways (v3 trials 1-4, 2026-12-07).
    p.add_argument("--close-pct", type=float, nargs=2, default=[23.0, 26.0])
    p.add_argument("--release-pct", type=float, nargs=2, default=[36.0, 44.0])
    p.add_argument("--lift-deg", type=float, nargs=2, default=[15.0, 22.0])
    p.add_argument("--rot-weight", type=float, default=0.15)
    p.add_argument("--jpeg-quality", type=int, default=95)
    p.add_argument("--visual-random", action="store_true")
    p.add_argument("--name", default="v3")
    args = p.parse_args()
    rng = random.Random(args.seed)

    directory = Path(__file__).resolve().parent
    run_id = datetime.now(timezone(timedelta(hours=9))).strftime("%Y%m%dT%H%M%S_JST")
    out_root = directory / "results" / "teacher_v3" / f"{args.name}_seed{args.seed}_{run_id}"
    out_root.mkdir(parents=True, exist_ok=False)
    (out_root / "run_args.json").write_text(json.dumps(vars(args), indent=1), encoding="utf-8")
    print("RESULT_DIR", out_root, flush=True)

    app = AppLauncher(headless=True, enable_cameras=True).app
    try:
        import numpy as np
        import torch
        from PIL import Image

        import isaaclab.sim as sim_utils
        from isaaclab.assets import Articulation
        from isaaclab.sensors import Camera, CameraCfg
        from isaaclab.utils.math import compute_pose_error, quat_apply, quat_conjugate, quat_from_euler_xyz, quat_mul
        from isaaclab_assets.robots.so101 import SO101_CFG
        from scene_take02_visual_candidate import spawn_workspace

        def t(v):
            return v.torch if hasattr(v, "torch") else v

        dt = 1 / (FPS * SUBSTEPS)
        sim = sim_utils.SimulationContext(sim_utils.SimulationCfg(dt=dt, device="cuda:0"))
        robot = Articulation(cfg=SO101_CFG.replace(prim_path="/World/SO101"))
        workpiece = spawn_workspace(sim_utils, left_cm=-4.5, forward_cm=21.0, bowl_depth_cm=6.3)
        light = sim_utils.DomeLightCfg(intensity=900.0)
        light.func("/World/Light", light)
        camera = Camera(CameraCfg(prim_path="/World/ReviewCamera", width=640, height=480, data_types=["rgb"],
                                  spawn=sim_utils.PinholeCameraCfg(focal_length=30.46153846153846, horizontal_aperture=20.955)))
        n_white = v2.whiten_robot("/World/SO101")
        print(f"WHITE_MESH_COUNT={n_white}", flush=True)
        colors = v2.scene_color_inputs()
        sim.reset()
        dev = sim.device

        def place_camera(eye_jitter=(0.0, 0.0, 0.0), target_jitter=(0.0, 0.0, 0.0)):
            eye = [a + b for a, b in zip(v2.CAMERA_EYE, eye_jitter)]
            target = [a + b for a, b in zip(v2.CAMERA_TARGET, target_jitter)]
            camera.set_world_poses_from_view(torch.tensor([eye], device=dev), torch.tensor([target], device=dev))

        place_camera()
        for _ in range(10):
            sim.render()

        names = list(robot.joint_names)
        J = {n: names.index(n) for n in ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")}
        ik_joints = [J[n] for n in ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex")]  # wrist_roll fixed
        jaw = J["gripper"]
        limits = t(robot.data.soft_joint_pos_limits)[0]
        jaw_lo, jaw_hi = limits[jaw].tolist()
        ee_body = robot.body_names.index("gripper")
        arm5 = [J[n] for n in ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll")]
        rel_pos = torch.tensor([v2.GRASP_REL_POS], device=dev)
        rel_quat = torch.tensor([v2.GRASP_REL_QUAT], device=dev)
        rel_quat = rel_quat / rel_quat.norm(dim=-1, keepdim=True)
        zero = torch.zeros(1, device=dev)
        q_cmd = torch.zeros(1, len(names), device=dev)

        def pct_to_rad(pct):
            return jaw_lo + (jaw_hi - jaw_lo) * pct / 100.0

        def ee_pose():
            x = t(robot.data.body_link_pose_w)[0, ee_body]
            return x[:3].unsqueeze(0), x[3:].unsqueeze(0)

        def box_pose():
            x = t(workpiece.data.root_link_pose_w)[0]
            return x[:3].unsqueeze(0), x[3:].unsqueeze(0)

        def jacobian_cols(cols):
            jac = t(robot.data.body_link_jacobian_w)
            row = ee_body if jac.shape[1] == len(robot.body_names) else ee_body - 1
            return jac[0, row][:, cols]

        def call_keyword(fn, word, value):
            import inspect
            params = [n for n in inspect.signature(fn).parameters if word in n]
            fn(**{params[0]: value})

        def nlerp(q0, q1, s):
            if float((q0 * q1).sum()) < 0:
                q1 = -q1
            q = (1 - s) * q0 + s * q1
            return q / q.norm(dim=-1, keepdim=True)

        def physics_frame():
            robot.set_joint_position_target(q_cmd)
            for _ in range(SUBSTEPS):
                robot.write_data_to_sim()
                sim.step(render=False)
                robot.update(dt)
                workpiece.update(dt)

        def ik_step(goal_pos, goal_quat, gain=0.6, lam=0.01, max_step=0.05):
            cur_pos, cur_quat = ee_pose()
            pos_err, rot_err = compute_pose_error(cur_pos, cur_quat, goal_pos, goal_quat, rot_error_type="axis_angle")
            err = torch.cat([pos_err[0], args.rot_weight * rot_err[0]])
            Jm = jacobian_cols(arm5).clone()[:, :4]          # pan, lift, elbow, wrist_flex
            Jm[3:] *= args.rot_weight
            dq = Jm.T @ torch.linalg.solve(Jm @ Jm.T + (lam ** 2) * torch.eye(6, device=dev), err)
            dq = (gain * dq).clamp(-max_step, max_step)
            q_cmd[0, ik_joints] = (q_cmd[0, ik_joints] + dq).clamp(limits[ik_joints, 0], limits[ik_joints, 1])

        class Recorder:
            def __init__(self, folder):
                self.img_dir = folder / "images"
                self.img_dir.mkdir(parents=True)
                self.state, self.action = [], []

            def frame(self):
                sim.render()
                camera.update(SUBSTEPS * dt)
                rgb = t(camera.data.output["rgb"])[0, ..., :3].cpu().numpy()
                Image.fromarray(rgb).save(self.img_dir / f"{len(self.state):06d}.jpg", quality=args.jpeg_quality)
                self.state.append(t(robot.data.joint_pos)[0].cpu().numpy().copy())

        def step(rec):
            """record observation, then the command (action) that is sent this frame, then simulate."""
            rec.frame()
            rec.action.append(q_cmd[0].cpu().numpy().copy())
            physics_frame()

        def secs(lo, hi):
            return max(3, int(round(rng.uniform(lo, hi) * FPS)))

        def hold(rec, lo, hi):
            for _ in range(secs(lo, hi)):
                step(rec)

        def jaw_ramp(rec, to_pct, lo, hi):
            start = float(q_cmd[0, jaw])
            n = secs(lo, hi)
            for k in range(n):
                q_cmd[0, jaw] = start + smooth((k + 1) / n) * (pct_to_rad(to_pct) - start)
                step(rec)

        def joint_move(rec, targets_rad, lo, hi):
            """operator-like joint-space move: smooth interpolation of the given joints only."""
            idx = list(targets_rad)
            start = q_cmd[0, idx].clone()
            goal = torch.tensor([targets_rad[i] for i in idx], device=dev)
            n = secs(lo, hi)
            for k in range(n):
                q_cmd[0, idx] = start + smooth((k + 1) / n) * (goal - start)
                step(rec)

        def cart_move(rec, phases, tag, goal_pos, goal_quat, lo, hi, settle=(0.2, 0.4)):
            start_pos, start_quat = (v.clone() for v in ee_pose())
            n = secs(lo, hi)
            for k in range(n + secs(*settle)):
                s = smooth((k + 1) / n)
                ik_step(start_pos + s * (goal_pos - start_pos), nlerp(start_quat, goal_quat, s))
                step(rec)
            cur, _ = ee_pose()
            phases.append({"phase": tag, "ee_goal_err_mm": round(float((cur - goal_pos).norm()) * 1000, 1)})

        # --- posture "real": the point between the jaws (= box centre at the take02 grasp) is placed by IK on
        # pan / lift / elbow, while wrist_flex follows the operator's values. Same calibration as the real arm,
        # so the arm shape then matches the demos (v3 trial 5: elbow 31 / wflex 57 vs real 51 / 27 above the box).
        jaw_local = quat_apply(quat_conjugate(rel_quat), -rel_pos)      # box centre in the gripper frame
        pos3 = [J["shoulder_pan"], J["shoulder_lift"], J["elbow_flex"]]
        wfl = J["wrist_flex"]

        def jaw_point():
            p, q = ee_pose()
            return p + quat_apply(q, jaw_local)

        def ik_point_step(goal_point, wflex_rad, gain=0.6, lam=0.01, max_step=0.05):
            p, q = ee_pose()
            r = quat_apply(q, jaw_local)[0]
            err = goal_point[0] - (p[0] + r)
            Jf = jacobian_cols(pos3)
            skew = torch.zeros(3, 3, device=dev)
            skew[0, 1], skew[0, 2], skew[1, 0] = -r[2], r[1], r[2]
            skew[1, 2], skew[2, 0], skew[2, 1] = -r[0], -r[1], r[0]
            Jp = Jf[:3] - skew @ Jf[3:]                                   # velocity of the jaw point
            dq = Jp.T @ torch.linalg.solve(Jp @ Jp.T + (lam ** 2) * torch.eye(3, device=dev), err)
            dq = (gain * dq).clamp(-max_step, max_step)
            q_cmd[0, pos3] = (q_cmd[0, pos3] + dq).clamp(limits[pos3, 0], limits[pos3, 1])
            q_cmd[0, wfl] = wflex_rad

        def point_move(rec, phases, tag, goal_point, wflex_goal_rad, lo, hi, settle=(0.2, 0.4)):
            start_pt = jaw_point().clone()
            w0 = float(q_cmd[0, wfl])
            n = secs(lo, hi)
            for k in range(n + secs(*settle)):
                s = smooth((k + 1) / n)
                ik_point_step(start_pt + s * (goal_point - start_pt), w0 + s * (wflex_goal_rad - w0))
                step(rec)
            phases.append({"phase": tag, "ee_goal_err_mm": round(float((jaw_point() - goal_point).norm()) * 1000, 1)})

        pivot = t(robot.data.root_pos_w)[0, :2].cpu().numpy()
        # BASE_YAW_DEG is the box yaw at the take02 spot (left -4.5, forward 21). With the wrist never rolling,
        # the gripper's heading turns only with shoulder_pan, i.e. with the box's angle around the robot base,
        # so the box yaw must turn by the same angle to stay graspable without rolling.
        ang_ref = math.atan2(-0.21 - pivot[1], -0.045 - pivot[0])
        summary = []
        for ep in range(args.episodes):
            left = rng.uniform(*args.left_range)
            fwd = rng.uniform(*args.forward_range)
            ang_pos = math.atan2(-fwd / 100 - pivot[1], left / 100 - pivot[0])
            yaw = v2.BASE_YAW_DEG + math.degrees(ang_pos - ang_ref)   # first guess, refined by jaw_facing_yaw()
            folder = out_root / f"episode_{ep:04d}"
            rec = Recorder(folder)
            phases = []
            info = {"episode": ep, "left_cm": round(left, 2), "forward_cm": round(fwd, 2), "yaw_deg": round(yaw, 2)}
            home = {n: rng.uniform(*r) for n, r in HOME_REAL.items()}
            start_grip = rng.uniform(3.0, 12.0)

            def reset_scene(box_yaw_deg):
                q_cmd.zero_()
                for n, v in home.items():
                    q_cmd[0, J[n]] = math.radians(v)
                q_cmd[0, J["wrist_roll"]] = math.radians(ROLL_SIM_DEG)
                q_cmd[0, jaw] = pct_to_rad(start_grip)
                robot.write_joint_position_to_sim_index(position=q_cmd)
                robot.write_joint_velocity_to_sim_index(velocity=torch.zeros_like(q_cmd))
                bq = quat_from_euler_xyz(zero, zero, torch.tensor([math.radians(box_yaw_deg)], device=dev))
                pose = torch.cat([torch.tensor([[left / 100, -fwd / 100, v2.BOX_HALF_H]], device=dev), bq], dim=-1)
                call_keyword(workpiece.write_root_pose_to_sim_index, "pose", pose)
                call_keyword(workpiece.write_root_velocity_to_sim_index, "vel", torch.zeros(1, 6, device=dev))
                for _ in range(20):
                    physics_frame()

            def box_yaw_deg():
                _, b_quat = box_pose()
                x_axis = quat_apply(b_quat, torch.tensor([[1.0, 0.0, 0.0]], device=dev))
                return math.degrees(math.atan2(float(x_axis[0, 1]), float(x_axis[0, 0])))

            def jaw_facing_yaw():
                """unrecorded dry run: IK to the 'above' pose, then the box yaw the (un-rolled) jaws face there."""
                b_pos, b_quat = box_pose()
                g_quat = quat_mul(b_quat, rel_quat)
                up = torch.tensor([[0.0, 0.0, args.above_cm / 100]], device=dev)
                above_pos = b_pos + quat_apply(b_quat, rel_pos) + up
                if args.posture == "real":
                    # start the IK from the operator's 'above the box' joint angles, so it settles on the same
                    # arm shape (elbow up/down) the operator used, then plan 'above' and 'grasp' joint targets
                    q_cmd[0, J["shoulder_pan"]] = math.radians(ABOVE_SEED_REAL["shoulder_pan"])
                    q_cmd[0, J["shoulder_lift"]] = math.radians(ABOVE_SEED_REAL["shoulder_lift"])
                    q_cmd[0, J["elbow_flex"]] = math.radians(ABOVE_SEED_REAL["elbow_flex"])
                    q_cmd[0, wfl] = math.radians(wflex_above)
                    q_cmd[0, jaw] = pct_to_rad(36.0)
                    robot.write_joint_position_to_sim_index(position=q_cmd)
                    robot.write_joint_velocity_to_sim_index(velocity=torch.zeros_like(q_cmd))
                    for _ in range(150):
                        ik_point_step(b_pos + up, math.radians(wflex_above))
                        physics_frame()
                    plan["above"] = q_cmd[0].clone()
                    plan["above_err_mm"] = round(float((jaw_point() - (b_pos + up)).norm()) * 1000, 1)
                else:
                    for _ in range(150):
                        ik_step(above_pos, g_quat)
                        physics_frame()
                _, e_quat = ee_pose()
                if args.posture == "real":
                    for _ in range(120):
                        ik_point_step(b_pos, math.radians(wflex_grasp))
                        physics_frame()
                    plan["grasp"] = q_cmd[0].clone()
                    plan["grasp_err_mm"] = round(float((jaw_point() - b_pos).norm()) * 1000, 1)
                x_axis = quat_apply(quat_mul(e_quat, quat_conjugate(rel_quat)), torch.tensor([[1.0, 0.0, 0.0]], device=dev))
                return math.degrees(math.atan2(float(x_axis[0, 1]), float(x_axis[0, 0])))

            wflex_above = rng.uniform(*args.wflex_above_deg)
            wflex_grasp = wflex_above + rng.uniform(*args.wflex_descend_add_deg)
            info["wflex_above_grasp_deg"] = [round(wflex_above, 1), round(wflex_grasp, 1)]
            plan = {}
            twists = []
            for _ in range(2):                   # box yaw -> where the jaws face -> box yaw
                reset_scene(yaw)
                d = jaw_facing_yaw() - yaw
                d = math.degrees(math.atan2(math.sin(math.radians(d)), math.cos(math.radians(d))))
                twists.append(round(d, 2))
                yaw += d
            info["dry_run_twists_deg"] = twists
            info["plan_err_mm"] = [plan.get("above_err_mm"), plan.get("grasp_err_mm")]
            info["jaw_facing_yaw_deg"] = round(yaw, 2)
            yaw += rng.uniform(-args.yaw_range_deg, args.yaw_range_deg)
            info["yaw_deg"] = round(yaw, 2)
            reset_scene(yaw)
            if args.visual_random:
                vis = v2.apply_visual_randomization(rng, colors)
                place_camera(vis["camera_eye_jitter_m"], vis["camera_target_jitter_m"])
                info["visual"] = vis
            for _ in range(20):
                physics_frame()
            for _ in range(6):
                sim.render()
            info["home_deg"] = {k: round(v, 1) for k, v in home.items()}
            try:
                hold(rec, 0.5, 1.2)                                                   # still start
                b_pos, b_quat = (v.clone() for v in box_pose())
                grasp_pos = b_pos + quat_apply(b_quat, rel_pos)
                grasp_quat = quat_mul(b_quat, rel_quat)
                up = torch.tensor([[0.0, 0.0, args.above_cm / 100]], device=dev)
                wg = math.radians(wflex_grasp)
                arm4 = [J["shoulder_pan"], J["shoulder_lift"], J["elbow_flex"], wfl]

                def plan_move(tag, key, goal_point, lo, hi, settle):
                    joint_move(rec, {i: float(plan[key][i]) for i in arm4}, lo, hi)
                    hold(rec, *settle)
                    phases.append({"phase": tag, "ee_goal_err_mm": round(float((jaw_point() - goal_point).norm()) * 1000, 1)})

                if args.posture == "real":
                    plan_move("approach_above", "above", b_pos + up, 3.5, 4.5, (0.2, 0.4))  # jaws unchanged
                else:
                    cart_move(rec, phases, "approach_above", grasp_pos + up, grasp_quat, 3.5, 4.5)
                hold(rec, 0.5, 1.5)                                                   # pause above the box
                jaw_ramp(rec, rng.uniform(*args.open_pct), 1.5, 2.5)                  # open, arm still
                hold(rec, 0.3, 1.0)
                if args.posture == "real":
                    plan_move("descend", "grasp", b_pos, 2.5, 3.5, (0.3, 0.6))
                else:
                    cart_move(rec, phases, "descend", grasp_pos, grasp_quat, 2.5, 3.5, settle=(0.3, 0.6))
                jaw_ramp(rec, rng.uniform(*args.close_pct), 0.8, 1.2)                 # close on the box
                hold(rec, 0.3, 0.7)
                lift_to = float(q_cmd[0, J["shoulder_lift"]]) - math.radians(rng.uniform(*args.lift_deg))
                joint_move(rec, {J["shoulder_lift"]: lift_to}, 0.8, 1.3)              # shoulder only
                bp, _ = box_pose()
                extra = 0
                while float(bp[0, 2]) - v2.BOX_HALF_H < v2.RIM_Z + 0.012 and extra < 3:  # clear the bowl rim
                    lift_to -= math.radians(6.0)
                    joint_move(rec, {J["shoulder_lift"]: lift_to}, 0.4, 0.6)
                    bp, _ = box_pose()
                    extra += 1
                info["extra_lift_steps"] = extra
                info["box_z_after_lift_mm"] = round(float(bp[0, 2]) * 1000, 1)
                # carry: shoulder_pan only, so that the held box swings onto the bowl direction
                ang_box = math.atan2(float(bp[0, 1]) - pivot[1], float(bp[0, 0]) - pivot[0])
                ang_bowl = math.atan2(v2.BOWL_XY[1] - pivot[1], v2.BOWL_XY[0] - pivot[0])
                d_world = math.atan2(math.sin(ang_bowl - ang_box), math.cos(ang_bowl - ang_box))
                pan_sign = 1.0 if float(jacobian_cols([J["shoulder_pan"]])[5, 0]) >= 0 else -1.0
                pan_to = float(q_cmd[0, J["shoulder_pan"]]) + pan_sign * d_world
                ee0, _ = ee_pose()
                gap0 = float((ee0 - bp).norm())
                joint_move(rec, {J["shoulder_pan"]: pan_to}, 2.5, 3.5)
                hold(rec, 0.2, 0.5)
                # lower: the operator then reaches out and down into the bowl (real: lift -32 -> -14,
                # elbow 50 -> 38 between carry and release); box bottom ends 5 mm above the rim, over the centre
                ee1, ee_q = (v.clone() for v in ee_pose())
                bp, _ = box_pose()
                info["box_z_after_carry_mm"] = round(float(bp[0, 2]) * 1000, 1)
                info["box_slip_mm"] = round(abs(float((ee1 - bp).norm()) - gap0) * 1000, 1)
                if args.posture == "real":
                    # over the bowl centre at the current height, then down into the bowl (box bottom
                    # args.release_depth_cm below the rim, like the operator's release at lift ~-14)
                    over = torch.tensor([[v2.BOWL_XY[0], v2.BOWL_XY[1], float(bp[0, 2])]], device=dev)
                    jp = jaw_point()
                    w_now = float(q_cmd[0, wfl])
                    point_move(rec, phases, "lower", jp + (over - bp), w_now, 1.0, 1.5, settle=(0.1, 0.2))
                    bp, _ = box_pose()
                    down = torch.tensor([[v2.BOWL_XY[0], v2.BOWL_XY[1],
                                          v2.RIM_Z - args.release_depth_cm / 100 + v2.BOX_HALF_H]], device=dev)
                    point_move(rec, phases, "lower_in", jaw_point() + (down - bp), w_now, 1.0, 1.5)
                else:
                    box_goal = torch.tensor([[v2.BOWL_XY[0], v2.BOWL_XY[1], v2.RIM_Z + v2.BOX_HALF_H + 0.005]], device=dev)
                    cart_move(rec, phases, "lower", ee1 + (box_goal - bp), ee_q, 1.5, 2.5)
                hold(rec, 0.3, 0.8)
                jaw_ramp(rec, rng.uniform(*args.release_pct), 0.7, 1.2)               # release
                hold(rec, 0.8, 1.5)
                bp, _ = box_pose()
                x, y, z = bp[0].tolist()
                dist = math.hypot(x - v2.BOWL_XY[0], y - v2.BOWL_XY[1])
                in_bowl = dist < v2.BOWL_INNER_R - 0.02 and z < v2.RIM_Z
                end = {J[n]: math.radians(rng.uniform(*r)) for n, r in END_REAL.items()}
                joint_move(rec, end, 2.5, 3.5)                                         # return home
                jaw_ramp(rec, rng.uniform(*args.end_grip_pct), 0.5, 1.0)
                hold(rec, 0.8, 1.5)
                bp, _ = box_pose()
                x, y, z = bp[0].tolist()
                dist_end = math.hypot(x - v2.BOWL_XY[0], y - v2.BOWL_XY[1])
                success = in_bowl and dist_end < v2.BOWL_INNER_R - 0.02 and z < v2.RIM_Z and \
                    info["box_slip_mm"] < 15.0 and \
                    all(ph["ee_goal_err_mm"] < args.max_ee_err_mm for ph in phases if not ph["phase"].startswith("lower"))
                info.update(success=success, dist_mm=round(dist_end * 1000, 1),
                            box_final_mm=[round(v * 1000, 1) for v in (x, y, z)])
            except Exception as exc:
                info.update(success=False, error=repr(exc))
            info.update(frames=len(rec.state), seconds=round(len(rec.state) / FPS, 1), phases=phases)
            if info["success"]:
                np.savez(folder / "episode.npz", state_rad=np.stack(rec.state).astype(np.float32),
                         action_rad=np.stack(rec.action).astype(np.float32), joint_names=np.array(names))
            elif not args.keep_failed:
                shutil.rmtree(rec.img_dir, ignore_errors=True)
            (folder / "result.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
            summary.append({k: info.get(k) for k in ("episode", "left_cm", "forward_cm", "yaw_deg", "success",
                                                     "dist_mm", "seconds", "box_z_after_lift_mm",
                                                     "extra_lift_steps", "box_z_after_carry_mm", "box_slip_mm",
                                                     "jaw_facing_yaw_deg", "dry_run_twists_deg", "plan_err_mm",
                                                     "wflex_above_grasp_deg", "error")})
            print("PHASE_ERR", json.dumps(phases), flush=True)
            print("EPISODE", json.dumps(summary[-1]), flush=True)

        n_ok = sum(1 for s in summary if s["success"])
        (out_root / "summary.json").write_text(json.dumps({"attempts": len(summary), "successes": n_ok,
                                                           "episodes": summary}, indent=1), encoding="utf-8")
        print(f"TEACHER_V3_DONE attempts={len(summary)} successes={n_ok} dir={out_root}", flush=True)
    except BaseException:
        import sys
        import traceback
        print("SCRIPT_ERROR_BEGIN", flush=True)
        traceback.print_exc(file=sys.stdout)
        print("SCRIPT_ERROR_END", flush=True)
        raise
    finally:
        app.close()


if __name__ == "__main__":
    main()
