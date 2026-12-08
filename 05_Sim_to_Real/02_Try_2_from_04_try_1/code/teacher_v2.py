"""Scripted teacher v2: randomized placements, many episodes per launch, recorded demonstrations.

Builds on teacher_v1.py (7/8 placements succeeded). Per episode:
- workpiece position uniform in [--left-range] x [--forward-range] (cm), yaw = -35 deg + U(+-yaw-range)
- start pose = take02 frame 0 + small random joint offsets; phase durations jittered
- every control frame (30 Hz) records the camera image (JPEG), the measured joints (state) and the
  commanded joint targets (action), both in sim radians; convert_teacher_v2.py maps them to real units
- only successful episodes keep their images (failures keep result.json for diagnosis)
"""
import argparse
import json
import math
import random
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from isaaclab.app import AppLauncher

FPS, SUBSTEPS = 30, 4
START_DEG = {"shoulder_pan": -2.2, "shoulder_lift": -60.1, "elbow_flex": 58.2,
             "wrist_flex": 60.9, "wrist_roll": -90.2}
START_GRIP_PCT = 11.3
GRASP_REL_POS = (0.0130, 0.0266, 0.0939)          # take02 frame 360, gripper link in workpiece frame
GRASP_REL_QUAT = (0.01219, -0.09206, -0.98643, 0.13536)
BOWL_XY = (0.12, -0.22)
RIM_Z = 0.003 + 0.063
BOWL_INNER_R = 0.085
BASE_YAW_DEG = -35.0
BOX_HALF_H = 0.0125


WHITE_INPUTS = []  # robot material inputs recolored to white (randomized per episode when --visual-random)
CAMERA_EYE = (-0.07469109101400224, -0.4252120859954013, 0.6)
CAMERA_TARGET = (0.0, -0.22, 0.0)


def scene_color_inputs():
    """Collect the color inputs of the table, workpiece and bowl (PreviewSurface diffuseColor or displayColor)."""
    import omni.usd
    from pxr import Usd, UsdGeom, UsdShade

    stage = omni.usd.get_context().get_stage()
    found = {}
    for key, path in (("table", "/World/Table"), ("box", "/World/Workpiece"), ("bowl_base", "/World/BowlBase"), ("bowl_wall", "/World/BowlWall")):
        root = stage.GetPrimAtPath(path)
        entries = []
        if root:
            for prim in Usd.PrimRange(root):
                if prim.IsA(UsdShade.Shader):
                    inp = UsdShade.Shader(prim).GetInput("diffuseColor")
                    if inp and inp.Get() is not None:
                        entries.append(("shader", inp, tuple(float(v) for v in inp.Get())))
                if prim.IsA(UsdGeom.Gprim):
                    attr = UsdGeom.Gprim(prim).GetDisplayColorAttr()
                    val = attr.Get()
                    if val is not None and len(val):
                        entries.append(("display", attr, tuple(float(v) for v in val[0])))
        found[key] = entries
    return found


def apply_visual_randomization(rng, colors, light_path="/World/Light"):
    """Randomize lighting, table/box/bowl/robot colors. Returns the sampled values for logging."""
    import omni.usd
    from pxr import Gf, Vt

    stage = omni.usd.get_context().get_stage()
    v = {}
    light = stage.GetPrimAtPath(light_path)
    v["light_intensity"] = rng.uniform(400.0, 1200.0)
    warm = rng.uniform(-0.08, 0.08)  # >0 warmer, <0 cooler
    v["light_color"] = [1.0, 1.0 - abs(warm) * 0.3, 1.0 - warm] if warm > 0 else [1.0 + warm, 1.0 + warm * 0.3, 1.0]
    from pxr import UsdLux
    dome = UsdLux.DomeLight(light)
    dome.GetIntensityAttr().Set(v["light_intensity"])
    dome.GetColorAttr().Set(Gf.Vec3f(*v["light_color"]))

    def scaled(base, factor, tint=0.0):
        return [max(0.0, min(1.0, c * factor + tint * (i - 1))) for i, c in enumerate(base)]

    table_gray = rng.uniform(0.45, 0.90)  # white cloth under varying light (real frames look darker)
    tint = rng.uniform(-0.03, 0.03)
    targets = {
        "table": lambda base: [max(0.0, min(1.0, table_gray + tint * (i - 1))) for i in range(3)],
        "box": lambda base: scaled(base, rng.uniform(0.85, 1.12)),
        "bowl_base": None, "bowl_wall": None,
    }
    bowl_factor = rng.uniform(0.2, 1.0)  # real bowl looks almost black
    targets["bowl_base"] = targets["bowl_wall"] = lambda base: scaled(base, bowl_factor)
    v["table_gray"], v["bowl_factor"] = table_gray, bowl_factor
    for key, entries in colors.items():
        for kind, handle, base in entries:
            new = targets[key](base)
            if kind == "shader":
                handle.Set(Gf.Vec3f(*new))
            else:
                handle.Set(Vt.Vec3fArray([Gf.Vec3f(*new)]))
    white = rng.uniform(0.70, 0.90)
    for inp in WHITE_INPUTS:
        inp.Set(Gf.Vec3f(white, white, white * rng.uniform(0.94, 1.0)))
    v["robot_white"] = white
    v["camera_eye_jitter_m"] = [rng.uniform(-0.01, 0.01) for _ in range(3)]
    v["camera_target_jitter_m"] = [rng.uniform(-0.01, 0.01), rng.uniform(-0.01, 0.01), 0.0]
    return {k: (round(x, 4) if isinstance(x, float) else [round(y, 4) for y in x]) for k, x in v.items()}


def whiten_robot(root_path):
    """Recolor the SO-101 asset's yellow materials to the real robot's white (same rule as
    collect_take02_demo.py). Edits only the in-memory stage; no USD file is saved."""
    import omni.usd
    from pxr import Gf, Usd, UsdGeom, UsdShade

    stage = omni.usd.get_context().get_stage()
    root = stage.GetPrimAtPath(root_path)
    for _ in range(16):  # instance proxies cannot take material overrides
        instances = [prim for prim in Usd.PrimRange(root) if prim.IsInstance()]
        if not instances:
            break
        for prim in instances:
            prim.SetInstanceable(False)

    def is_yellow(rgb):
        r, g, b = rgb
        return r > 0.25 and g > 0.20 and b < min(r, g) * 0.65

    done, changed = set(), 0
    WHITE_INPUTS.clear()
    for prim in Usd.PrimRange(root):
        if not prim.IsA(UsdGeom.Mesh):
            continue
        material, _ = UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial()
        if not material:
            continue
        path = str(material.GetPath())
        if path in done:
            changed += 1
            continue
        edited = False
        for context in ("mdl", "", "glslfx"):
            surface = material.ComputeSurfaceSource(context)
            source = surface[0] if surface else None
            if not source:
                continue
            for name in ("diffuse_color_constant", "diffuseColor", "base_color", "baseColor", "albedo"):
                inp = source.GetInput(name)
                value = inp.Get() if inp else None
                if value is None or isinstance(value, str) or not hasattr(value, "__len__") or len(value) != 3:
                    continue
                if is_yellow([float(v) for v in value]):
                    inp.Set(Gf.Vec3f(0.78, 0.78, 0.74))
                    WHITE_INPUTS.append(inp)
                    edited = True
        if edited:
            done.add(path)
            changed += 1
    return changed


def pct_to_rad(pct, lo, hi):
    return lo + (hi - lo) * pct / 100.0


def smooth(s):
    s = max(0.0, min(1.0, s))
    return s * s * (3 - 2 * s)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--episodes", type=int, default=3, help="number of attempts")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--left-range", type=float, nargs=2, default=[-8.5, -2.5])
    p.add_argument("--forward-range", type=float, nargs=2, default=[17.0, 25.0])
    p.add_argument("--yaw-range-deg", type=float, default=15.0)
    p.add_argument("--start-jitter-deg", type=float, default=5.0)
    p.add_argument("--speed", type=float, default=1.6, help="phase duration multiplier (1.6 ~ real demo pace)")
    p.add_argument("--open-pct", type=float, default=35.6)
    p.add_argument("--close-pct", type=float, default=26.0)
    p.add_argument("--carry-box-z-cm", type=float, default=12.0)
    p.add_argument("--rot-weight", type=float, default=0.15)
    p.add_argument("--jpeg-quality", type=int, default=95)
    p.add_argument("--visual-random", action="store_true", help="randomize light, colors and camera pose per episode")
    p.add_argument("--name", default="v2")
    args = p.parse_args()
    rng = random.Random(args.seed)

    directory = Path(__file__).resolve().parent
    run_id = datetime.now(timezone(timedelta(hours=9))).strftime("%Y%m%dT%H%M%S_JST")
    out_root = directory / "results" / "teacher_v2" / f"{args.name}_seed{args.seed}_{run_id}"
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
        from isaaclab.utils.math import compute_pose_error, quat_apply, quat_from_euler_xyz, quat_mul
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
        n_white = whiten_robot("/World/SO101")
        print(f"WHITE_MESH_COUNT={n_white}", flush=True)
        colors = scene_color_inputs()
        print("COLOR_INPUTS", json.dumps({k: len(v) for k, v in colors.items()}), flush=True)
        sim.reset()
        dev = sim.device
        def place_camera(eye_jitter=(0.0, 0.0, 0.0), target_jitter=(0.0, 0.0, 0.0)):
            eye = [a + b for a, b in zip(CAMERA_EYE, eye_jitter)]
            target = [a + b for a, b in zip(CAMERA_TARGET, target_jitter)]
            camera.set_world_poses_from_view(torch.tensor([eye], device=dev), torch.tensor([target], device=dev))

        place_camera()
        for _ in range(10):  # warm up the renderer so the first recorded image is clean
            sim.render()

        names = list(robot.joint_names)
        arm = [names.index(n) for n in ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll")]
        jaw = names.index("gripper")
        limits = t(robot.data.soft_joint_pos_limits)[0]
        jaw_lo, jaw_hi = limits[jaw].tolist()
        ee_body = robot.body_names.index("gripper")
        rel_pos = torch.tensor([GRASP_REL_POS], device=dev)
        rel_quat = torch.tensor([GRASP_REL_QUAT], device=dev)
        rel_quat = rel_quat / rel_quat.norm(dim=-1, keepdim=True)
        zero = torch.zeros(1, device=dev)
        q_cmd = torch.zeros(1, len(names), device=dev)

        def ee_pose():
            x = t(robot.data.body_link_pose_w)[0, ee_body]
            return x[:3].unsqueeze(0), x[3:].unsqueeze(0)

        def box_pose():
            x = t(workpiece.data.root_link_pose_w)[0]
            return x[:3].unsqueeze(0), x[3:].unsqueeze(0)

        def jacobian():
            jac = t(robot.data.body_link_jacobian_w)
            row = ee_body if jac.shape[1] == len(robot.body_names) else ee_body - 1
            return jac[0, row][:, arm]

        def call_keyword(fn, word, value):
            """These Isaac Lab writers take keyword-only arguments; find the one whose name contains `word`."""
            import inspect
            params = [n for n in inspect.signature(fn).parameters if word in n]
            if not params:
                raise TypeError(f"{fn.__name__}: no parameter containing '{word}' in {list(inspect.signature(fn).parameters)}")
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
            J = jacobian().clone()
            J[3:] *= args.rot_weight
            dq = J.T @ torch.linalg.solve(J @ J.T + (lam ** 2) * torch.eye(6, device=dev), err)
            dq = (gain * dq).clamp(-max_step, max_step)
            q_cmd[0, arm] = (q_cmd[0, arm] + dq).clamp(limits[arm, 0], limits[arm, 1])

        class Recorder:
            def __init__(self, folder):
                self.folder = folder
                self.img_dir = folder / "images"
                self.img_dir.mkdir(parents=True)
                self.state, self.action = [], []

            def observe(self):
                sim.render()
                camera.update(SUBSTEPS * dt)
                rgb = t(camera.data.output["rgb"])[0, ..., :3].cpu().numpy()
                Image.fromarray(rgb).save(self.img_dir / f"{len(self.state):06d}.jpg", quality=args.jpeg_quality)
                self.state.append(t(robot.data.joint_pos)[0].cpu().numpy().copy())

            def act(self):
                self.action.append(q_cmd[0].cpu().numpy().copy())

        def control_frame(rec, goal=None, jaw_pct=None):
            rec.observe()
            if goal is not None:
                ik_step(*goal)
            if jaw_pct is not None:
                q_cmd[0, jaw] = pct_to_rad(jaw_pct, jaw_lo, jaw_hi)
            rec.act()
            physics_frame()

        def move(rec, phases, tag, goal, frames, jaw_from=None, jaw_to=None, settle=0):
            frames = max(5, int(round(frames * args.speed * rng.uniform(0.85, 1.15))))
            settle = int(round(settle * args.speed))
            start_pos, start_quat = (v.clone() for v in ee_pose())
            goal_pos, goal_quat = goal
            for k in range(frames + settle):
                s = smooth((k + 1) / frames)
                pct = None if jaw_to is None else jaw_from + s * (jaw_to - jaw_from)
                control_frame(rec, (start_pos + s * (goal_pos - start_pos), nlerp(start_quat, goal_quat, s)), pct)
            cur_pos, _ = ee_pose()
            bp, _ = box_pose()
            phases.append({"phase": tag, "ee_goal_err_mm": round(float((cur_pos - goal_pos).norm()) * 1000, 1),
                           "jaw_deg": round(math.degrees(float(t(robot.data.joint_pos)[0, jaw])), 2),
                           "box_mm": [round(v * 1000, 1) for v in bp[0].tolist()]})

        summary = []
        for ep in range(args.episodes):
            left = rng.uniform(*args.left_range)
            fwd = rng.uniform(*args.forward_range)
            yaw = BASE_YAW_DEG + rng.uniform(-args.yaw_range_deg, args.yaw_range_deg)
            folder = out_root / f"episode_{ep:04d}"
            rec = Recorder(folder)
            phases = []
            info = {"episode": ep, "left_cm": round(left, 2), "forward_cm": round(fwd, 2), "yaw_deg": round(yaw, 2)}

            # reset robot and workpiece
            for n, v in START_DEG.items():
                jitter = 0.0 if n == "wrist_roll" else rng.uniform(-args.start_jitter_deg, args.start_jitter_deg)
                q_cmd[0, names.index(n)] = math.radians(v + jitter)
            q_cmd[0, jaw] = pct_to_rad(START_GRIP_PCT, jaw_lo, jaw_hi)
            robot.write_joint_position_to_sim_index(position=q_cmd)
            robot.write_joint_velocity_to_sim_index(velocity=torch.zeros_like(q_cmd))
            bq = quat_from_euler_xyz(zero, zero, torch.tensor([math.radians(yaw)], device=dev))
            pose = torch.cat([torch.tensor([[left / 100, -fwd / 100, BOX_HALF_H]], device=dev), bq], dim=-1)
            call_keyword(workpiece.write_root_pose_to_sim_index, "pose", pose)
            call_keyword(workpiece.write_root_velocity_to_sim_index, "vel", torch.zeros(1, 6, device=dev))
            if args.visual_random:
                vis = apply_visual_randomization(rng, colors)
                place_camera(vis["camera_eye_jitter_m"], vis["camera_target_jitter_m"])
                info["visual"] = vis
            for _ in range(20):          # settle, not recorded
                physics_frame()
            for _ in range(6):           # let the renderer converge after the reset / appearance change
                sim.render()
            try:
                for _ in range(int(15 * args.speed)):   # still start, recorded
                    control_frame(rec)
                b_pos, b_quat = (v.clone() for v in box_pose())
                grasp_pos = b_pos + quat_apply(b_quat, rel_pos)
                grasp_quat = quat_mul(b_quat, rel_quat)
                up = torch.tensor([[0.0, 0.0, 0.05]], device=dev)
                move(rec, phases, "pregrasp", (grasp_pos + up, grasp_quat), 90, START_GRIP_PCT, args.open_pct)
                move(rec, phases, "descend", (grasp_pos, grasp_quat), 45, settle=10)
                move(rec, phases, "close", (grasp_pos, grasp_quat), 25, args.open_pct, args.close_pct, settle=8)
                held_pos, held_quat = (v.clone() for v in ee_pose())
                bp, _ = box_pose()
                lift_pos = held_pos + torch.tensor([[0.0, 0.0, args.carry_box_z_cm / 100 - float(bp[0, 2])]], device=dev)
                move(rec, phases, "lift", (lift_pos, held_quat), 60)
                bp, _ = box_pose()
                d = math.atan2(BOWL_XY[1], BOWL_XY[0]) - math.atan2(float(bp[0, 1]), float(bp[0, 0]))
                rz = quat_from_euler_xyz(zero, zero, torch.tensor([d], device=dev))
                ee_now, q_now = ee_pose()
                box_rot = quat_apply(rz, bp)
                shift = torch.tensor([[BOWL_XY[0] - float(box_rot[0, 0]), BOWL_XY[1] - float(box_rot[0, 1]), 0.0]], device=dev)
                carry_pos = quat_apply(rz, ee_now) + shift
                carry_quat = quat_mul(rz, q_now)
                move(rec, phases, "carry", (carry_pos, carry_quat), 90, settle=15)
                move(rec, phases, "release", (carry_pos, carry_quat), 15, args.close_pct, 45.0)
                for _ in range(int(30 * args.speed)):   # wait, recorded
                    control_frame(rec)
                bp, _ = box_pose()
                x, y, z = bp[0].tolist()
                dist = math.hypot(x - BOWL_XY[0], y - BOWL_XY[1])
                success = dist < BOWL_INNER_R - 0.02 and z < RIM_Z and all(ph["ee_goal_err_mm"] < 5.0 for ph in phases)
                info.update(success=success, dist_mm=round(dist * 1000, 1), box_final_mm=[round(v * 1000, 1) for v in (x, y, z)])
            except Exception as exc:  # keep going with the next episode
                info.update(success=False, error=repr(exc))
            info.update(frames=len(rec.state), phases=phases)
            if info["success"]:
                np.savez(folder / "episode.npz", state_rad=np.stack(rec.state).astype(np.float32),
                         action_rad=np.stack(rec.action).astype(np.float32), joint_names=np.array(names))
            else:
                shutil.rmtree(rec.img_dir, ignore_errors=True)
            (folder / "result.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
            summary.append({k: info.get(k) for k in ("episode", "left_cm", "forward_cm", "yaw_deg", "success", "dist_mm", "frames", "error")})
            print("EPISODE", json.dumps(summary[-1]), flush=True)

        n_ok = sum(1 for s in summary if s["success"])
        (out_root / "summary.json").write_text(json.dumps({"attempts": len(summary), "successes": n_ok, "episodes": summary}, indent=1), encoding="utf-8")
        print(f"TEACHER_V2_DONE attempts={len(summary)} successes={n_ok} dir={out_root}", flush=True)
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
