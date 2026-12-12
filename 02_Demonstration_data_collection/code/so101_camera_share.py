"""Capture on Windows and publish an atomic JPEG for a WSL reader."""
import os
import time
from pathlib import Path
import cv2

folder = Path.home() / 'so101-camera-share'
folder.mkdir(exist_ok=True)
target = folder / 'latest.jpg'
temporary = folder / 'latest.tmp.jpg'
def open_camera(start):
    for offset in range(4):
        index = (start + offset) % 4
        candidate = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if candidate.isOpened():
            ok, frame = candidate.read()
            if ok:
                print(f'Camera {index}: N = next camera / Q = stop', flush=True)
                return candidate, index
        candidate.release()
    raise RuntimeError('No camera available. Close other camera apps.')


cap = None
try:
    cap, index = open_camera(1)
    print(f'Sharing to {target}', flush=True)
    print('Click the video window. N: switch camera / Q: stop.', flush=True)
    last_saved = 0.0
    while True:
        ok, frame = cap.read()
        if not ok:
            raise RuntimeError('Camera did not return a frame.')
        now = time.monotonic()
        if now - last_saved >= 0.1:
            if not cv2.imwrite(str(temporary), frame):
                raise RuntimeError('Could not save image.')
            try:
                os.replace(temporary, target)
                last_saved = now
            except PermissionError:
                pass
        title = f'SO-101 shared camera {index} - N: next / Q: stop'
        cv2.imshow(title, frame)
        key = cv2.waitKey(1) & 0xFF
        if key in (ord('q'), ord('Q'), 27):
            break
        if key in (ord('n'), ord('N')):
            cap.release()
            cap = None
            cv2.destroyAllWindows()
            cap, index = open_camera(index + 1)
            last_saved = 0.0
            continue
        if cv2.getWindowProperty(title, cv2.WND_PROP_VISIBLE) < 1:
            break
finally:
    if cap is not None:
        cap.release()
    cv2.destroyAllWindows()
    temporary.unlink(missing_ok=True)
