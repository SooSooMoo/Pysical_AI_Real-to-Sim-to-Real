"""Check fresh Windows camera frames from Ubuntu without GUI dependencies.

Set SO101_CAMERA_SHARE to the WSL path of the folder that
so101_camera_share.py writes to, e.g. /mnt/c/Users/<windows-user>/so101-camera-share.
The last received frame is saved to the current folder.
"""
import os
import time
from pathlib import Path
import cv2

source = Path(os.environ.get('SO101_CAMERA_SHARE', '<camera-share-folder>')) / 'latest.jpg'
output = Path('so101_camera_from_ubuntu.jpg')
previous = source.stat().st_mtime_ns if source.exists() else None
count = 0
frame = None
deadline = time.monotonic() + 10
print('Checking for NEW frames for 10 seconds...', flush=True)
while time.monotonic() < deadline:
    try:
        stamp = source.stat().st_mtime_ns
        if stamp != previous:
            img = cv2.imread(str(source))
            if img is not None:
                previous = stamp
                frame = img
                count += 1
    except (FileNotFoundError, PermissionError):
        pass
    time.sleep(0.05)
if count < 2 or frame is None:
    raise RuntimeError(f'Continuous reception not confirmed: {count} new frames. Keep the Windows sender running.')
if not cv2.imwrite(str(output), frame):
    raise RuntimeError('Could not save received image.')
print(f'Reception OK: {count} new frames / 10 seconds', flush=True)
print(f'Image size: {frame.shape[1]} x {frame.shape[0]}')
print(f'Saved: {output}')
