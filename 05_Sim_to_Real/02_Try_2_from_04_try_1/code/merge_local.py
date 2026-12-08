"""Merge the real 20-episode dataset (repeated N times) with a converted sim dataset, on this PC (lerobot 0.6.1).

usage: ~/venvs/lerobot/bin/python merge_local.py --sim-root <sim_realunits dir> [--real-repeat 4] [--name so101_cotrain_v1]
"""
import argparse
import json
import shutil
from pathlib import Path

from lerobot.datasets.aggregate import aggregate_datasets
from lerobot.datasets.lerobot_dataset import LeRobotDataset

BASE = Path.home() / ".cache/huggingface/lerobot/local"
REAL = BASE / "so101_yellow_pick_place_20_trimmed_v1"

ap = argparse.ArgumentParser()
ap.add_argument("--sim-root", required=True)
ap.add_argument("--real-repeat", type=int, default=4)
ap.add_argument("--name", default="so101_cotrain_v1")
ap.add_argument("--overwrite", action="store_true")
a = ap.parse_args()

out = BASE / a.name
if out.exists():
    if not a.overwrite:
        raise SystemExit(f"{out} exists (use --overwrite)")
    shutil.rmtree(out)
sim_root = Path(a.sim_root).expanduser()
roots = [REAL] * a.real_repeat + [sim_root]
aggregate_datasets(repo_ids=[f"local/real_{i}" for i in range(a.real_repeat)] + ["local/sim"],
                   aggr_repo_id=f"local/{a.name}", roots=roots, aggr_root=out)
m = LeRobotDataset(f"local/{a.name}", root=out)
real_frames = json.loads((REAL / "meta/info.json").read_text())["total_frames"] * a.real_repeat
sim_info = json.loads((sim_root / "meta/info.json").read_text())
summary = {"dataset": str(out), "episodes": m.meta.total_episodes, "frames": m.meta.total_frames,
           "real_repeat": a.real_repeat, "sim_episodes": sim_info["total_episodes"], "sim_frames": sim_info["total_frames"],
           "real_share_of_frames": round(real_frames / m.meta.total_frames, 3)}
(out / "cotrain_summary.json").write_text(json.dumps(summary, indent=1))
print("MERGED", json.dumps(summary))
