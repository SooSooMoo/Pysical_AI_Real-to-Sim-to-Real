"""Register the shared-JPEG camera before parsing LeRobot recording options."""
import so101_shared_camera  # noqa: F401
from lerobot.scripts.lerobot_record import main

if __name__ == "__main__":
    main()
