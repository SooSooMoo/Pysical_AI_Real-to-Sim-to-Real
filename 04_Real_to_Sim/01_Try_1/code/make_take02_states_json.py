"""Export the take02 joint states from the LeRobot dataset to take02_states.json.

take02 is episode_index 1 of so101_yellow_pick_place_20_trimmed_v1
(780 frames at 30 fps). The replay scripts read take02_states.json from
their own folder, so run this in /workspace/step10.

Usage (on Runpod):
    cd /workspace/step10
    unzip -n so101_yellow_pick_place_20_trimmed_v1.zip
    /isaac-sim/python.sh -m pip install --target "$PWD/.data-deps" pyarrow
    PYTHONPATH="$PWD/.data-deps${PYTHONPATH:+:$PYTHONPATH}" \
        /isaac-sim/python.sh make_take02_states_json.py
"""

import argparse
import json
from pathlib import Path

import pyarrow.parquet as pq


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", default="so101_yellow_pick_place_20_trimmed_v1",
                        help="Folder of the unzipped LeRobot dataset")
    parser.add_argument("--output", default="take02_states.json")
    args = parser.parse_args()

    root = Path(args.dataset)
    info = json.loads((root / "meta/info.json").read_text(encoding="utf-8"))
    table = pq.read_table(
        root / "data/chunk-000/file-000.parquet",
        columns=["frame_index", "timestamp", "observation.state"],
        filters=[("episode_index", "=", 1)],
    )
    frames = sorted(table.to_pylist(), key=lambda row: row["frame_index"])
    assert len(frames) == 780, f"expected 780 frames for take02, got {len(frames)}"
    names = info["features"]["observation.state"]["names"]
    payload = {
        "episode_index": 1,
        "fps": info["fps"],
        "joint_names": names,
        "units": ["range_0_100" if name == "gripper.pos" else "deg" for name in names],
        "frames": frames,
    }
    Path(args.output).write_text(json.dumps(payload, allow_nan=False), encoding="utf-8")
    print(f"SAVED: {args.output} ({len(frames)} frames at {info['fps']} fps)")


if __name__ == "__main__":
    main()
