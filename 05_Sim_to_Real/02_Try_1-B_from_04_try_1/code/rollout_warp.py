"""Same rollout as rollout_current_start.py (2026-11-13), plus an optional software camera correction.

If the environment variable SO101_CAM_WARP names a cam_warp.json (from warp_from_points.py), every camera
frame is rotated/shifted with that 2x3 matrix before the policy sees it, so the current camera view looks
like the take02 training view. Without the variable the camera is unchanged.
  python rollout_warp.py <same lerobot-rollout arguments as rollout_current_start.py>
  python rollout_warp.py --check-camera <out.jpg>     # save one corrected frame, no robot
"""
import json
import math
import os
import sys
from pathlib import Path

import cv2
import numpy as np

# Folder that contains so101_shared_camera.py (see 03_Imitation_learning_and_hardware_evaluation/01_Try_1/code)
CAMERA_DIR = Path(os.environ.get('SO101_CAMERA_DIR', '<folder-with-so101_shared_camera.py>'))
sys.path.insert(0, str(CAMERA_DIR))
import so101_shared_camera  # noqa: E402

warp_path = os.environ.get('SO101_CAM_WARP')
if warp_path:
    M = np.array(json.loads(Path(warp_path).read_text())['matrix_live_to_ref'], dtype=np.float64)
    original_load = so101_shared_camera.SharedJpegCamera._load

    def warped_load(self, max_age_ms=1000):
        stamp, rgb = original_load(self, max_age_ms)
        if getattr(self, '_warp_stamp', None) != stamp:
            self._warp_rgb = cv2.warpAffine(rgb, M, (rgb.shape[1], rgb.shape[0]), flags=cv2.INTER_LINEAR,
                                            borderMode=cv2.BORDER_REPLICATE)
            self._warp_stamp = stamp
        return stamp, self._warp_rgb

    so101_shared_camera.SharedJpegCamera._load = warped_load
    print(f'CAMERA WARP ON: {warp_path}', flush=True)
else:
    print('CAMERA WARP OFF', flush=True)

if len(sys.argv) == 3 and sys.argv[1] == '--check-camera':
    from lerobot.cameras.utils import make_cameras_from_configs
    cam = make_cameras_from_configs({'w': so101_shared_camera.SharedJpegCameraConfig(fps=30, width=640, height=480)})['w']
    cam.connect()
    frame = cam.read()
    cam.disconnect()
    cv2.imwrite(sys.argv[2], cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
    print('saved', sys.argv[2])
    raise SystemExit(0)

from lerobot.robots.so_follower.so_follower import SOFollower  # noqa: E402
from lerobot.scripts.lerobot_rollout import main  # noqa: E402

original_configure = SOFollower.configure


def configure_from_current(self):
    if not self.bus.is_calibrated:
        raise RuntimeError('Calibration mismatch before setup')
    pose = self.bus.sync_read('Present_Position', num_retry=2)
    if set(pose) != set(self.bus.motors) or not all(math.isfinite(v) for v in pose.values()):
        raise RuntimeError('Invalid starting position')
    print('Measured starting pose (no automatic alignment):', pose, flush=True)
    self.bus.sync_write('Goal_Position', pose)
    original_configure(self)


SOFollower.configure = configure_from_current

if __name__ == '__main__':
    main()
