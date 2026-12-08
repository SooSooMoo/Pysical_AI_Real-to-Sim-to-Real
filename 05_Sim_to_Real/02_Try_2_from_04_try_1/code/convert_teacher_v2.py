"""Convert successful teacher_v2 episodes to a LeRobot dataset in REAL SO-101 units, optionally merge with real data.

Run with the ACT environment python (not Isaac's), e.g.
  /workspace/step10/envs/act_clean_*/bin/python convert_teacher_v2.py --runs results/teacher_v2/<run> ... \
      --real-root /workspace/step10/so101_yellow_pick_place_20_trimmed_v1 --merge

Mapping (validated on 2026-12-05 against report.json, max error < 0.01):
  pan, lift, elbow, wrist_flex : deg = rad2deg(rad)
  wrist_roll                   : deg = rad2deg(rad) + 90
  gripper                      : pct = (rad - GRIP_LO) / (GRIP_HI - GRIP_LO) * 100
"""
import argparse
import json
import os
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")

import numpy as np
import pyarrow.parquet as pq
from PIL import Image

from lerobot.datasets.lerobot_dataset import LeRobotDataset

GRIP_LO, GRIP_HI = -0.17453300952911377, 1.7453298568725586
SIM_ORDER = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]
CAM = "observation.images.workspace"


def sim_to_real(v):
    v = np.asarray(v, dtype=np.float64)
    out = np.rad2deg(v)
    out[..., 4] += 90.0
    out[..., 5] = (v[..., 5] - GRIP_LO) / (GRIP_HI - GRIP_LO) * 100.0
    return out.astype(np.float32)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs", nargs="+", required=True, help="teacher_v2 result directories")
    ap.add_argument("--real-root", required=True, help="real LeRobot dataset (template for features, task, robot_type)")
    ap.add_argument("--out-dir", default="/workspace/step10/results/cotrain_datasets")
    ap.add_argument("--name", default="teacher_v2")
    ap.add_argument("--merge", action="store_true", help="also build real + sim merged dataset")
    ap.add_argument("--real-repeat", type=int, default=1,
                    help="include the real dataset this many times in the merge (oversampling real data)")
    args = ap.parse_args()

    # self-check of the mapping (report.json pair)
    real_ref = np.array([13.5824, -10.1099, 45.8901, 33.0110, -0.5714, 23.2687])
    sim_ref = np.array([0.2370579, -0.1764509, 0.8009335, 0.5761505, -1.5807697, 0.2721940])
    assert np.abs(sim_to_real(sim_ref) - real_ref).max() < 0.01

    real_root = Path(args.real_root)
    info = json.loads((real_root / "meta/info.json").read_text())
    task = pq.read_table(real_root / "meta/tasks.parquet").to_pandas().index[0]
    rf = info["features"]
    features = {"observation.state": rf["observation.state"], "action": rf["action"],
                CAM: {"dtype": "video", "shape": rf[CAM]["shape"], "names": rf[CAM]["names"]}}

    episodes = []
    for run in args.runs:
        for folder in sorted(Path(run).glob("episode_*")):
            res = json.loads((folder / "result.json").read_text())
            if res.get("success") and (folder / "episode.npz").exists():
                episodes.append(folder)
    if not episodes:
        raise SystemExit("no successful episodes found")
    stamp = datetime.now(timezone(timedelta(hours=9))).strftime("%Y%m%dT%H%M%S_JST")
    out = Path(args.out_dir) / f"{args.name}_{len(episodes)}ep_{stamp}"
    sim_root = out / "sim_realunits"
    # Encode with the same video settings as the real dataset so the two can be merged.
    v = rf[CAM]["info"]
    extra = {}
    try:
        from lerobot.configs.video import RGBEncoderConfig
        extra["rgb_encoder"] = RGBEncoderConfig(vcodec=v["video.codec"], pix_fmt=v["video.pix_fmt"], g=v["video.g"],
                                                crf=v["video.crf"], preset=v["video.preset"])
    except ImportError:
        print("WARNING: RGBEncoderConfig not available; using default video encoder", flush=True)
    ds = LeRobotDataset.create(repo_id=f"local/{args.name}_sim", fps=info["fps"], features=features,
                               root=sim_root, robot_type=info["robot_type"], use_videos=True, **extra)
    for i, folder in enumerate(episodes):
        z = np.load(folder / "episode.npz")
        names = [str(n) for n in z["joint_names"]]
        order = [names.index(n) for n in SIM_ORDER]
        state = sim_to_real(z["state_rad"][:, order])
        action = sim_to_real(z["action_rad"][:, order])
        n = len(state)
        assert len(action) == n
        for k in range(n):
            img = np.asarray(Image.open(folder / "images" / f"{k:06d}.jpg").convert("RGB"))
            ds.add_frame({"observation.state": state[k], "action": action[k], CAM: img, "task": task})
        ds.save_episode()
        print(f"EPISODE {i}: {folder.name} frames={n} start={state[0].round(1).tolist()}", flush=True)
    ds.finalize()
    print("SIM_DATASET", sim_root, "episodes", len(episodes), flush=True)

    if args.merge:
        from lerobot.datasets.aggregate import aggregate_datasets
        merged = out / f"real_x{args.real_repeat}_plus_sim"
        repo_ids = [f"local/so101_real_{i}" for i in range(args.real_repeat)] + [f"local/{args.name}_sim"]
        roots = [real_root] * args.real_repeat + [sim_root]
        aggregate_datasets(repo_ids=repo_ids, aggr_repo_id=f"local/{args.name}_cotrain",
                           roots=roots, aggr_root=merged)
        m = LeRobotDataset(f"local/{args.name}_cotrain", root=merged)
        real_frames = json.loads((real_root / "meta/info.json").read_text())["total_frames"] * args.real_repeat
        print("MERGED_DATASET", merged, "episodes", m.meta.total_episodes, "frames", m.meta.total_frames,
              f"real_share={real_frames / m.meta.total_frames:.2f}", flush=True)
    (out / "sources.json").write_text(json.dumps([str(e) for e in episodes], indent=1))
    print("DONE", out, flush=True)


if __name__ == "__main__":
    main()
