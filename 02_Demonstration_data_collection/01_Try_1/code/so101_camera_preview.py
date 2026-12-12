"""Preview Windows cameras. N selects the next camera; Q exits."""
import cv2


def main():
    print("Close the Windows Camera app before starting.", flush=True)
    for index in range(4):
        cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        title = f"SO-101 Camera {index} | N: next | Q: quit"
        try:
            if not cap.isOpened():
                continue
            print(f"Camera {index}: N = next camera, Q = quit", flush=True)
            while True:
                ok, frame = cap.read()
                if not ok:
                    print(f"Camera {index}: no frame", flush=True)
                    break
                cv2.imshow(title, frame)
                key = cv2.waitKey(30) & 0xFF
                if key in (ord('q'), ord('Q'), 27):
                    return
                if key in (ord('n'), ord('N')):
                    break
                if cv2.getWindowProperty(title, cv2.WND_PROP_VISIBLE) < 1:
                    return
        finally:
            cap.release()
            cv2.destroyAllWindows()
    print("Finished checking camera numbers 0-3.", flush=True)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped.")
