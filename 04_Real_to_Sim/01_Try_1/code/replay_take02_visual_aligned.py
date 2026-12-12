"""Replay the verified motion with an adjustable overhead comparison camera."""

import argparse
import csv
import json
import math
import subprocess
from pathlib import Path
from datetime import datetime, timezone, timedelta

from isaaclab.app import AppLauncher


def lift_fraction(frame):
    return max(0.0, min(1.0, (frame - 395) / 35, (615 - frame) / 55))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--left-cm", type=float, default=-4.5)
    parser.add_argument("--forward-cm", type=float, default=21.0)
    parser.add_argument("--bowl-depth-cm", type=float, choices=(6.3, 5.8), default=6.3)
    parser.add_argument("--lift-cm", type=float, default=5.0, choices=(4.0, 5.0, 6.0))
    parser.add_argument("--camera-eye", type=float, nargs=3, default=[-0.07469109101400224, -0.4252120859954013, 0.6], metavar=("X", "Y", "Z"))
    parser.add_argument("--camera-target", type=float, nargs=3, default=[0.0, -0.22, 0.0], metavar=("X", "Y", "Z"))
    parser.add_argument("--focal-length", type=float, default=30.46153846153846)
    parser.add_argument("--tag", default="visual_aligned_replay")
    parser.add_argument("--approach-left-cm", type=float, default=1.0)
    parser.add_argument("--place-x-cm", type=float, default=-2.9)
    parser.add_argument("--place-y-cm", type=float, default=2.5)
    args = parser.parse_args()
    if not args.tag or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in args.tag):
        parser.error("tag must contain only letters, digits, underscores, or hyphens")
    if args.focal_length <= 0 or args.camera_eye == args.camera_target:
        parser.error("invalid camera parameters")

    directory = Path(__file__).resolve().parent
    data = json.loads((directory / "take02_states.json").read_text(encoding="utf-8"))
    frames = data["frames"]
    fps = data["fps"]
    if not frames or [row["frame_index"] for row in frames] != list(range(len(frames))):
        raise ValueError("Expected consecutive recorded frames starting at zero")

    run_id = datetime.now(timezone(timedelta(hours=9))).strftime("%Y%m%dT%H%M%S_%f_JST")
    result_dir = directory / "results" / "take02" / "camera_alignment" / f"{args.tag}_{run_id}"
    result_dir.mkdir(parents=True, exist_ok=False)
    print(f"RESULT_DIR: {result_dir}", flush=True)

    app = AppLauncher(headless=True, enable_cameras=True).app
    try:
        from PIL import Image
        import torch
        import omni.usd
        from pxr import Usd, UsdPhysics, UsdGeom, UsdShade, Gf, Sdf

        import isaaclab.sim as sim_utils
        from isaaclab.assets import Articulation
        from isaaclab.sensors import Camera, CameraCfg
        from isaaclab.utils.math import quat_apply
        from isaaclab_assets.robots.so101 import SO101_CFG
        from scene_take02_visual_candidate import spawn_workspace

        substeps = 4
        dt = 1 / (fps * substeps)
        sim = sim_utils.SimulationContext(
            sim_utils.SimulationCfg(dt=dt, device="cuda:0")
        )
        robot = Articulation(cfg=SO101_CFG.replace(prim_path="/World/SO101"))
        workpiece = spawn_workspace(
            sim_utils, left_cm=args.left_cm, forward_cm=args.forward_cm,
            bowl_depth_cm=args.bowl_depth_cm,
        )
        print(
            f"WORKPIECE_PLACEMENT left_cm={args.left_cm:+g} forward_cm={args.forward_cm:g}",
            flush=True,
        )
        light = sim_utils.DomeLightCfg(intensity=900.0)
        light.func("/World/Light", light)
        camera = Camera(
            CameraCfg(
                prim_path="/World/ReviewCamera",
                width=640,
                height=480,
                data_types=["rgb"],
                spawn=sim_utils.PinholeCameraCfg(focal_length=args.focal_length, horizontal_aperture=20.955),
            )
        )
        stage = omni.usd.get_context().get_stage()
        # Instance proxies cannot receive local material overrides. Expand only
        # instance roots under this robot in this in-memory stage; never save USD.
        robot_root = stage.GetPrimAtPath("/World/SO101")
        expanded = []
        for _ in range(16):
            instances = [prim for prim in Usd.PrimRange(robot_root) if prim.IsInstance()]
            if not instances:
                break
            for prim in instances:
                expanded.append(str(prim.GetPath()))
                prim.SetInstanceable(False)
        appearance_changes = []
        appearance_inspection = []
        mesh_count = 0
        modified_materials = {}
        for prim in Usd.PrimRange(robot_root):
            if not prim.IsA(UsdGeom.Mesh):
                continue
            mesh_count += 1
            entry = {"mesh": str(prim.GetPath()), "colors": {}, "sources": []}
            appearance_inspection.append(entry)
            material, _ = UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial()
            if material:
                entry["material"] = str(material.GetPath())
                for context in ("", "mdl", "glslfx"):
                    surface = material.ComputeSurfaceSource(context)
                    source = surface[0] if surface else None
                    if not source:
                        continue
                    entry["sources"].append({"context": context, "shader": str(source.GetPath())})
                    for inp in source.GetInputs():
                        name = str(inp.GetBaseName())
                        if not any(word in name.lower() for word in ("color", "albedo", "diffuse")):
                            continue
                        value = inp.Get()
                        if value is not None and not isinstance(value, str) and hasattr(value, "__len__") and len(value) in (3, 4):
                            try:
                                entry["colors"][context + ":" + name] = [float(v) for v in value[:3]]
                            except (ValueError, TypeError):
                                pass
            display = UsdGeom.Gprim(prim).GetDisplayColorAttr().Get()
            if display is not None and len(display):
                entry["display_color"] = [float(v) for v in display[0]]
                if not material:
                    entry["colors"]["displayColor"] = entry["display_color"]
            base_colors = [v for k,v in entry["colors"].items()
                           if any(n in k.lower() for n in ("diffuse", "base", "albedo", "displaycolor"))]
            material_path = str(material.GetPath()) if material else ""
            yellow = any(r > 0.25 and g > 0.20 and b < min(r,g) * 0.65 for r,g,b in base_colors)
            if material_path in modified_materials:
                appearance_changes.append(str(prim.GetPath()))
            elif yellow and material:
                edits = []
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
                        r, g, b = [float(v) for v in value]
                        if r > 0.25 and g > 0.20 and b < min(r,g) * 0.65:
                            inp.Set(Gf.Vec3f(0.78, 0.78, 0.74))
                            edits.append({"input": str(inp.GetAttr().GetPath()), "before": [r,g,b],
                                          "after": [float(v) for v in inp.Get()]})
                if edits:
                    modified_materials[material_path] = edits
                    appearance_changes.append(str(prim.GetPath()))
        print(f"ROBOT_MESH_COUNT={mesh_count} EXPANDED_INSTANCES={len(expanded)}", flush=True)
        print(f"WHITE_MESH_COUNT={len(appearance_changes)}", flush=True)
        (result_dir / "appearance_changes.json").write_text(
            json.dumps({"expanded_instances": expanded, "mesh_count": mesh_count,
                        "modified_materials": modified_materials, "changed_meshes": appearance_changes, "inspected": appearance_inspection}, indent=2), encoding="utf-8")
        sim.reset()
        wrist_joint = next(
            UsdPhysics.Joint(prim)
            for prim in Usd.PrimRange(stage.GetPrimAtPath("/World/SO101"))
            if prim.GetName() == "wrist_roll" and prim.IsA(UsdPhysics.Joint)
        )
        wrist_body = wrist_joint.GetBody1Rel().GetTargets()[0].name
        body_index = robot.body_names.index(wrist_body)
        lift_joints = [robot.joint_names.index(name)
                       for name in ("shoulder_lift", "elbow_flex", "wrist_flex")]
        print(f"LIFT_BODY={wrist_body} LIFT_TARGET_CM={args.lift_cm:g}", flush=True)

        default_pos = robot.data.default_joint_pos
        if hasattr(default_pos, "torch"):
            default_pos = default_pos.torch
        target = default_pos.clone()
        zero_velocity = torch.zeros_like(target)
        columns = {name: index for index, name in enumerate(data["joint_names"])}
        mapping = [
            (index, columns[f"{name}.pos"],
             -90 if name == "wrist_roll" else 0)
            for index, name in enumerate(robot.joint_names)
            if name != "gripper"
        ]
        jaw_index = robot.joint_names.index("gripper")
        jaw_column = columns["gripper.pos"]
        limits = robot.data.soft_joint_pos_limits
        if hasattr(limits, "torch"):
            limits = limits.torch
        jaw_min, jaw_max = limits[0, jaw_index].tolist()
        hold_jaw = frames[420]["observation.state"][jaw_column]
        rim_z = 0.003 + args.bowl_depth_cm / 100

        center = args.camera_target
        eye = args.camera_eye
        camera.set_world_poses_from_view(
            torch.tensor([eye], device=sim.device),
            torch.tensor([center], device=sim.device),
        )

        stem = f"take02_rim_clearance_corrected_lift{args.lift_cm:g}_depth{args.bowl_depth_cm:g}"
        stem += f"_{args.tag}"
        settings = {
            "eye_m": eye, "target_m": center,
            "focal_length_mm": args.focal_length, "horizontal_aperture_mm": 20.955,
            "width": 640, "height": 480,
            "purpose": "Camera alignment candidate, not calibrated training data",
            "motion_source": "test_take02_rim_clearance_verified.py",
            "scene_source": "scene_take02_visual_candidate.py",
            "workpiece_yaw_deg": -35.0,
            "replay_arguments": vars(args),
        }
        (result_dir / f"{stem}_camera.json").write_text(json.dumps(settings, indent=2), encoding="utf-8")
        output = result_dir / f"{stem}.mp4"
        partial = result_dir / f"{stem}.partial.mp4"
        command = [
            args.ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", "640x480",
            "-framerate", str(fps), "-i", "pipe:0", "-c:v", "libx264",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(partial),
        ]
        approach_joints = [robot.joint_names.index(n) for n in
                           ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex")]
        trace = []
        local_corners = target.new_tensor([
            [x, y, z]
            for x in (-0.022, 0.022)
            for y in (-0.0435, 0.0435)
            for z in (-0.0125, 0.0125)
        ])
        release_frame = None
        stop_reason = "release position was not reached"
        joint_names = list(robot.joint_names)
        checkpoints = {210, 261, 338, 360, 370, 420}
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            for frame in frames:
                values = frame["observation.state"]
                for joint, column, offset in mapping:
                    target[0, joint] = math.radians(values[column] + offset)
                number = frame["frame_index"]
                # Trial: +world X is follower-left. Ramp before contact, then hold.
                approach = args.approach_left_cm / 100 * max(0.0, min(1.0, (number - 60) / 60))
                # Gradually shift the transport endpoint; freeze the shift at release.
                placement_frame = number if release_frame is None else min(number, release_frame)
                place_fraction = max(0.0, min(1.0, (placement_frame - 470) / 50))
                place_x = args.place_x_cm / 100 * place_fraction
                place_y = args.place_y_cm / 100 * place_fraction
                if approach or place_fraction:
                    jacobians = robot.data.body_link_jacobian_w
                    if hasattr(jacobians, "torch"):
                        jacobians = jacobians.torch
                    row_index = body_index if jacobians.shape[1] == len(robot.body_names) else body_index - 1
                    jacobian = jacobians[0, row_index][:, approach_joints].clone()
                    jacobian[3:] *= 0.12
                    delta = jacobian.new_tensor([approach + place_x, place_y, 0, 0, 0, 0])
                    reg = 0.005**2 * torch.eye(len(approach_joints), device=jacobian.device, dtype=jacobian.dtype)
                    correction = torch.linalg.solve(jacobian.T @ jacobian + reg, jacobian.T @ delta)
                    adjusted = target[0, approach_joints] + correction.clamp(-0.15, 0.15)
                    target[0, approach_joints] = adjusted.clamp(limits[0, approach_joints, 0], limits[0, approach_joints, 1])
                lift = args.lift_cm / 100 * lift_fraction(number)
                if lift > 0:
                    jacobians = robot.data.body_link_jacobian_w
                    if hasattr(jacobians, "torch"):
                        jacobians = jacobians.torch
                    row_index = body_index if jacobians.shape[1] == len(robot.body_names) else body_index - 1
                    jacobian = jacobians[0, row_index][:, lift_joints].clone()
                    # Scale orientation rows so translation and pitch have comparable weight.
                    jacobian[3:] *= 0.12
                    delta = jacobian.new_tensor([0, 0, lift, 0, 0, 0])
                    regularizer = 0.005**2 * torch.eye(3, device=jacobian.device, dtype=jacobian.dtype)
                    correction = torch.linalg.solve(
                        jacobian.T @ jacobian + regularizer, jacobian.T @ delta
                    )
                    adjusted = target[0, lift_joints] + correction.clamp(-0.45, 0.45)
                    target[0, lift_joints] = adjusted.clamp(
                        limits[0, lift_joints, 0], limits[0, lift_joints, 1]
                    )
                hold_fraction = max(0.0, min(1.0, (number - 410) / 10))
                if release_frame is not None:
                    hold_fraction *= max(0.0, 1.0 - (number - release_frame) / 15)
                jaw = values[jaw_column]
                fraction = (jaw + hold_fraction * (min(jaw, hold_jaw) - jaw)) / 100.0
                target[0, jaw_index] = jaw_min + fraction * (jaw_max - jaw_min)
                if frame["frame_index"] == 0:
                    robot.write_joint_position_to_sim_index(position=target)
                    robot.write_joint_velocity_to_sim_index(velocity=zero_velocity)
                robot.set_joint_position_target(target)
                for _ in range(substeps):
                    robot.write_data_to_sim()
                    sim.step(render=False)
                    robot.update(dt)
                    workpiece.update(dt)
                for _ in range(3 if frame["frame_index"] == 0 else 1):
                    sim.render()
                camera.update(substeps * dt)
                pose = workpiece.data.root_link_pose_w
                if hasattr(pose, "torch"):
                    pose = pose.torch
                position = pose[0, :3]
                x, y, z = position.tolist()
                rotation = pose[0, 3:].expand(len(local_corners), -1)
                corners = (quat_apply(rotation, local_corners) + position).tolist()
                lowest = min(corner[2] for corner in corners)
                clearance = lowest - rim_z
                center_distance = math.hypot(x - 0.12, y + 0.22)
                outer_corner = max(math.hypot(px - 0.12, py + 0.22)
                                   for px, py, _ in corners)
                if release_frame is None and number >= 395:
                    if center_distance < 0.087 + 0.050 + 0.008 and clearance < 0.005:
                        stop_reason = f"insufficient clearance near rim at frame {number}"
                    elif number >= 490 and clearance >= 0.005 and outer_corner <= 0.080:
                        release_frame = number
                        stop_reason = "release enabled with workpiece above and inside opening"
                        print(f"RELEASE_FRAME={number} CLEARANCE_CM={100 * clearance:.2f}", flush=True)
                    elif number >= 560:
                        stop_reason = f"opening alignment not reached at frame {number}"
                if number in (440, 450, 465, 480, 500, 520):
                    print(f"RIM_CLEARANCE_CM frame={number} value={100 * clearance:+.2f}", flush=True)
                actual = robot.data.joint_pos
                if hasattr(actual, "torch"):
                    actual = actual.torch
                target_deg = [math.degrees(value) for value in target[0].tolist()]
                actual_deg = [math.degrees(value) for value in actual[0].tolist()]
                errors = [value - goal for goal, value in zip(target_deg, actual_deg, strict=True)]
                number = frame["frame_index"]
                trace.append([
                    number, frame["timestamp"], x, y, z, clearance, center_distance,
                    outer_corner, int(release_frame is not None),
                    *target_deg, *actual_deg, *errors,
                ])
                if number in checkpoints:
                    summary = ", ".join(
                        f"{name}={error:+.2f}"
                        for name, error in zip(joint_names, errors, strict=True)
                    )
                    print(f"TRACKING_DEG frame={number} | {summary}", flush=True)
                rgb = camera.data.output["rgb"]
                if hasattr(rgb, "torch"):
                    rgb = rgb.torch
                pixels = rgb[0, ..., :3].cpu().numpy()
                encoder.stdin.write(pixels.tobytes())
                if number in (0, 180, 240, 285, 360, 420, 450, 490, 544, 779):
                    snapshot = result_dir / f"{stem}_frame{number:03d}.png"
                    Image.fromarray(pixels).save(snapshot)
                    print(f"SNAPSHOT: {snapshot}", flush=True)
                if frame["frame_index"] % 120 == 0:
                    print(f"Rendered {frame['frame_index'] + 1}/{len(frames)}", flush=True)
                if stop_reason.startswith(("insufficient", "opening alignment")):
                    print(f"RIM_STOP frame={number} clearance_cm={100 * clearance:+.2f}", flush=True)
                    break
            encoder.stdin.close()
            if encoder.wait() != 0:
                raise RuntimeError("FFmpeg encoding failed")
        partial.replace(output)
        csv_path = result_dir / f"{stem}.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow([
                "frame", "timestamp_s", "x_m", "y_m", "z_m", "lowest_corner_minus_rim_m",
                "bowl_center_distance_m", "farthest_corner_from_bowl_center_m",
                "release_enabled",
                *(f"{name}_target_deg" for name in joint_names),
                *(f"{name}_actual_deg" for name in joint_names),
                *(f"{name}_error_deg" for name in joint_names),
            ])
            writer.writerows(trace)
        highest = max(trace, key=lambda row: row[4])
        print(f"WORKPIECE_START_Z_CM={trace[0][4] * 100:.2f}", flush=True)
        print(f"WORKPIECE_MAX_Z_CM={highest[4] * 100:.2f} FRAME={highest[0]}", flush=True)
        print(f"TRACE: {csv_path}", flush=True)
        print(f"RIM_TRIAL_RESULT: {stop_reason}", flush=True)
        print(f"SAVED: {output} ({len(trace)} frames at {fps} fps)", flush=True)
    finally:
        app.close()


if __name__ == "__main__":
    main()
