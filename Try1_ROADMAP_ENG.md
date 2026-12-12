# SO-101 Project Roadmap

　　* Camera and other settings/parameters are listed at the bottom.

| Phase | Task | Steps and completion criteria | Status |
| --- | --- | --- | --- |
| 1. [SO-101 hardware setup](01_SO-101_hardware_setup/README_ENG.md)  | 1-1 Prepare the PC | Set up Ubuntu and LeRobot. Verify USB connectivity and serial port permissions. | Completed |
| 1. SO-101 hardware setup | 1-2 Prepare both arms | Clamp both bases to the table. Check wiring, power supplies, and motor communication. Save the calibration data for each arm. | Completed |
| 1. SO-101 hardware setup | 1-3 Test teleoperation | Move the black leader arm and confirm that the white follower tracks all six joints. | Completed |
| 2. [Demonstration data collection](02_Demonstration_data_collection/01_Try_1/README_ENG.md) | 2-1 Connect the camera and check the video| Connect the supplied USB camera and view its feed in Ubuntu. Mount it so the white follower’s gripper and the target object are both visible in the frame. | Completed |
| 2. Demonstration data collection | 2-2 Choose a task and record a trial <br> **"MimicAndCapture"** | For example, move a block from point A to point B. Record one demonstration and check the video, joint positions, and commands. | Completed |
| 2. Demonstration data collection | 2-3 Collect demonstrations | Repeat the task and assemble the successful demonstrations into a training dataset. | Completed |
| 3. [Imitation learning and hardware evaluation](03_Imitation_learning_and_hardware_evaluation/01_Try_1/README_ENG.md)  | 3-1 Check the training environment | Verify GPU operation in PyTorch, then choose between the local PC and an external GPU for training. | Completed |
| 3. Imitation learning and hardware evaluation | 3-2 Train and evaluate a policy | Train on the demonstrations. Run the same task on the white follower, count successful trials, and record common failure patterns. | Completed |
| 4. [Real-to-Sim](04_Real_to_Sim/01_Try_1/README_ENG.md)  | 4-1 Recreate the workspace | Reproduce the dimensions and placement of the white follower, table, target object, and camera in simulation. |  Completed  |
| 4. Real-to-Sim | 4-2 Compare simulated and physical motion | Replay the recorded motion on the simulated arm. Compare the gripper tip’s path and the object’s motion with the physical recording. |  Complete  |
| 5. [Sim-to-Real](05_Sim_to_Real/02_Try_1-B_from_04_try_1/README_ENG.md)  | **5-1 Train and refine the policy in simulation** | Vary conditions such as object position and lighting while training and evaluating the policy on the same task. | **Completed** |
| 5. Sim-to-Real | **5-2 Validate on hardware** | Test the refined policy on the white follower and compare its success rate with the baseline from Phase 3. | **Completed** |

**"MimicAndCapture"**: Mimic and Capture — the “Hello World” of robot data collection.Follow the motion. Record the scene. Save the data.<br>I came up with the name.

## Camera settings record (Try1)

Exposure, white balance, and focus were left on automatic, and their values were not recorded. In Try2 they will be switched to manual, fixed, and recorded here.

| Item | Try1 value | Source |
| --- | --- | --- |
| Resolution | 640 × 480 (camera default) | [so101_shared_camera.py](02_Demonstration_data_collection/01_Try_1/code/so101_shared_camera.py) |
| Exposure, white balance, focus | Automatic (not set) | [so101_camera_share.py](02_Demonstration_data_collection/01_Try_1/code/so101_camera_share.py) |
| Image save interval | Every 0.1 s (measured about 8 frames/s) | so101_camera_share.py, Phase 2 README |
| Image format | JPEG (OpenCV default quality) | so101_camera_share.py |
| Recording and control rate | 30 fps (the same image is reused) | Phase 3 evaluation script |
| Camera height | 35 cm (as of Sim-to-Real Try 1-B) | [Try 1-B README](05_Sim_to_Real/02_Try_1-B_from_04_try_1/README_ENG.md) |
| Image correction | Rotation of about −15.5° plus a shift (Try 1-B evaluation) | [rollout_warp.py](05_Sim_to_Real/02_Try_1-B_from_04_try_1/code/rollout_warp.py) |
| Lighting | Daytime for demo collection, nighttime for evaluation (room lights) | [Phase 3 README](03_Imitation_learning_and_hardware_evaluation/01_Try_1/README_ENG.md) |

## Workspace layout record (Try1)

The reference point is the follower base's rotation axis (`shoulder_pan`) projected onto the tabletop. Directions are as seen from behind the follower looking at the workspace (left is the bowl side, near is the base side). The tabletop is height 0.

| Item | Try1 value | Source |
| --- | --- | --- |
| Follower (white) | Base clamped to the table. The leader (black) is clamped the same way | [Phase 1 README](01_SO-101_hardware_setup/README_ENG.md) |
| Workpiece (yellow box) | 8.7 cm long, 4.4 cm wide, 2.5 cm high. Mass not measured (30 g assumed in simulation) | [Phase 4 README](04_Real_to_Sim/01_Try_1/README_ENG.md) |
| Workpiece position (measured) | 22 cm forward, 8 cm right | Phase 4 README |
| Workpiece position (tuned in simulation) | 21 cm forward, 4.5 cm right, rotated about 15° in the plane | Phase 4 README |
| Workpiece orientation (Try 1-B evaluation) | About 15° at an angle, as in most of the 20 demonstrations | [Try 1-B README](05_Sim_to_Real/02_Try_1-B_from_04_try_1/README_ENG.md) |
| Bowl (dark red) | Inner diameter 17.0 cm, outer diameter 17.4 cm, depth 6.3 cm. Bottom outer diameter not measured (10.8 cm assumed in simulation) | Phase 4 README |
| Bowl position (measured) | 22 cm forward, 8 cm left | Phase 4 README |
| Bowl position (tuned in simulation) | 22 cm forward, 12 cm left | Phase 4 README |
| Position marks (Try 1-B evaluation) | Demonstration positions marked with cellophane tape; objects placed there every time | Try 1-B README |
| Camera | Mounted on a camera arm, viewing the workspace from the side opposite the robot. Height 35 cm (as of Try 1-B) | [Phase 2 README](02_Demonstration_data_collection/01_Try_1/README_ENG.md), Try 1-B README |
| Table surface | White cloth | Try 1-B comparison image |

The differences between measured and simulation values come from tuning in Phase 4 by video comparison and grasp tests. The camera's horizontal position and direction, and its height during the demonstrations, were not recorded. In Try2, the camera's position, height, and direction will also be measured and recorded.
