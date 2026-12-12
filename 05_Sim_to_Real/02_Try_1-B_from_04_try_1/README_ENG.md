# 05　SO-101 Sim-to-Real Experiment — Try 1-B (from the ④ Try 1 scene)

[日本語](README_JPN.md) · [Project overview](../../) · [Try 1-A](../01_Try_1-A/README_ENG.md)

**As of December 8, 2026.** ACT was trained on a mix of the 20 real demonstrations and 100 demonstrations produced by a scripted teacher in the virtual scene reproduced in ④ (co-training), then evaluated 20 times on the real robot. **In all 8 trials with the box at the demonstration spot, the robot grasped the box and dropped it into the bowl.** With the box shifted by 1–3 cm, 4 of 12 trials succeeded, for a total of **12 of 20**. Although the simulation spread the box position by up to 4 cm, on the real robot the model coped with position changes of only about 1 cm.

![Real robot and simulation teacher, phase by phase](images/real_vs_sim_phases.jpg)

Top: the first real-robot evaluation trial (the trained ACT running autonomously). Bottom: a simulation-teacher demonstration. Both follow the same order: open the jaws above the box → descend and grasp → lift and swing → release above the bowl → return near the start pose.

## What changed from Try 1-A

In [Try 1-A](../01_Try_1-A/README_ENG.md), an ACT trained only on simulation images approached the box on the real robot but did not grasp it. The main cause was judged to be the **difference in appearance between simulation and real images**.

Try 1-B changed two things.

| Item | Try 1-A | Try 1-B |
|---|---|---|
| Training data | Simulation demonstrations only | **20 real demonstrations + simulation demonstrations**, mixed (co-training) |
| Simulation demonstrations | A few demonstrations based on replaying take02 | An **IK-driven teacher** in the scene reproduced in ④ Try 1 generates demonstrations automatically while varying box position, orientation, lighting and colors |

The aim is to learn from real images while the simulation supplies "how to move when the box is somewhere else".

## Timeline

| Date | Work | Result |
|---|---|---|
| 12/5 | Teacher v2 produced 86 demonstrations; trained on them mixed with the 20 real demonstrations (repeated 4 times) | Training done |
| 12/7 | Evaluated the teacher-v2 model on the real robot | **No grasp.** Investigated the cause (below) |
| 12/7–8 | Rebuilt the teacher to match the real demonstrations (teacher v3). After 7 trial runs, produced 100 demonstrations and retrained | Training done |
| 12/8 | Evaluated the teacher-v3 model 20 times on the real robot | **12 of 20 succeeded** (8 of 8 at the demonstration spot) |

### Why the teacher-v2 model could not grasp

In the 12/7 evaluation the arm reached the box but did not open the jaws enough and stopped on top of the box. Three issues overlapped.

1. **The camera had moved since the demonstrations.** Because the box was placed to match the camera image, it ended up 3–4 cm farther than the original floor mark. To continue without re-recording the demonstrations, the box and bowl were put back on the original marks, and the camera image was rotated and shifted in software to match the demonstration view (about −15.5° of rotation). The evaluation feeds this corrected image to the model.
2. **Box orientation.** In most of the 20 demonstrations the box sat at about 15°. The evaluation placed it the same way.
3. **The teacher moved differently from the demonstrations.** The operator "arrives above the box, then opens the jaws" (opening starts at about 7.8 s), while teacher v2 "opens the jaws on the way" (about 3.4 s). Posture, release and ending also differed. The model learned two conflicting strategies at once and ended up following neither.

Issue 3 should have been caught by checking the data for consistency before training. Teacher v3 was built in response.

## Teacher v3: a simulation teacher matched to the demonstrations

Three demonstrations (episodes 1, 5 and 12) were split into phases and their joint angles read out; the teacher was matched to them.

| Phase | Real demonstration | Teacher v3 |
|---|---|---|
| Approach | Moves above the box with the jaws unchanged (about 4 s) | Same. The arm shape comes from IK seeded with the demonstration's "above the box" joint angles |
| Open | Stops above the box and opens to 33–38% over about 2 s | Opens to 33–38% in the same order |
| Descend and grasp | Descends and closes (the jaws stop on the box at about 26% measured) | Close command set to 23–26% so the jaws press into the box as deep as on the real robot |
| Lift and carry | Raises the shoulder, then only the base rotates toward the bowl | Same |
| Release | Pauses above the bowl, then opens | Lowers until the box bottom is 2 cm below the bowl rim, then opens |
| Return | Returns near the start pose; jaws end at 3–35% | Same; jaws end at 3–12% |
| Wrist roll | Not used | Not used (fixed) |

Findings from the trial runs:

- In simulation the jaws stopped on the box at about 30%, not at the real 26%. With the real close command of 18–22%, the box was squeezed too hard and popped out or twisted.
- Because the wrist does not roll, the box orientation has to match the direction the jaws face at that position. Before each episode, an unrecorded dry run measured the jaw heading and the box was turned to match it.
- Two arm shapes (elbow up and elbow down) reach the same point, and the IK sometimes switched between them mid-motion. Starting the IK from the demonstration joint angles kept the demonstrated arm shape.
- Episodes where the box slipped more than 15 mm in the jaws during the carry were treated as failures and dropped.

Production used **100 successful demonstrations** out of 149 attempts (46 of 79 in the first run and 54 of 70 in the follow-up run; attempts stopped by the RunPod storage quota are not counted).

### Real demonstrations vs. teacher v3

| Measure | Real (20 episodes) | Teacher v3 (100 episodes) |
|---|---|---|
| Time the jaws start opening | 7.8 ± 1.5 s | 7.3 ± 0.5 s |
| Time the jaws close | 13.7 ± 2.4 s | 12.7 ± 0.7 s |
| Wrist flex when opening | 26.9° | 27.7° |
| Elbow flex when opening | 51.0° | 59.3° |
| Range of wrist roll | 0° | 1.2° |
| Final jaw opening | 5.9% | 7.1% |

Remaining differences: shoulder height when opening (real −12.5°, teacher −28.9°) and jaw opening at release (real 19.7%, teacher 33.7%). The order and structure of the phases match, so the data was used as is.

## Training

| Item | Setting |
|---|---|
| Data | 20 real demonstrations × 4 repeats (62,160 frames) + 100 teacher-v3 demonstrations (88,430 frames) = 180 episodes, 150,590 frames. Real share 41% |
| Model | ACT (ResNet-18). `chunk_size` / `n_action_steps` = 100 / 100 |
| Training | 20,000 steps, batch size 8, learning rate `1e-5`, FP32, random image transforms (color, brightness, position) |
| Validation split | None (the real demonstrations are repeated, so a split would put the same demonstration on both sides; judged on the real robot) |
| Environment | Local WSL2 / Ubuntu, LeRobot 0.6.1, NVIDIA GeForce RTX 2060 (6 GB). About 1 h 29 min |
| Model used | The 20,000-step checkpoint |

The final loss was 0.145. It is not compared with the teacher-v2 model (0.104) because the training data differs.

## Real-robot evaluation

### Conditions

| Item | Condition |
|---|---|
| Start pose | Joint angles of the first frame of demonstration take02, restored by a script before every trial |
| Box and bowl | Demonstration positions marked with cellophane tape and used every time. Box at about 15° |
| Camera | Height 35 cm, with the software correction to the demonstration view |
| Trial length | 45 s (60 s for trial 1 only). The demonstrations last 22–28 s |
| Box position | 8 trials at the demonstration spot; 3 trials each shifted left, right, far and near by 1, 2 and 3 cm |
| Success | The box is grasped and dropped into the bowl |

As in ④, directions are given **as seen from behind the follower, looking at the workspace**. Left is the bowl side; near is the robot-base side.

### Results

![Result for each box position](images/eval_positions.jpg)

| Box position | 1 cm | 2 cm | 3 cm |
|---|---|---|---|
| Demonstration spot | 8 of 8 succeeded | | |
| Left (bowl side) | Success | Fail | Fail |
| Right | Success (missed the first grasp, re-grasped and succeeded) | Fail | Fail |
| Far | Fail | Fail | Fail |
| Near (base side) | Success | Fail | Success |

**Total: 12 of 20 succeeded.** The blue frame in the figure is the range in which teacher v3 placed the box (2 cm left, 4 cm right, 4 cm far and near).

- In the failed trials whose videos were checked (trials 10, 11, 13 and 15), the arm reached the box and lowered the jaws but could not close on the box or lift it. The jaws tended to come down near the demonstration spot even when the box had moved.
- For near 2 cm, the operator felt the box had been placed slightly off and re-ran the trial once; the re-run also failed. The re-run is not counted.
- Per-trial records: [eval_record_simv3_020000.csv](eval_record_simv3_020000.csv), including the box center measured in the first camera frame.

### Videos

The robot's camera during evaluation (corrected image, top view).

- [Trial 1: demonstration spot, success](video/simv3_020000_trial01_success.mp4)
- [Trial 12: 1 cm right. Missed the first grasp, re-grasped and succeeded](video/simv3_020000_trial12_right1cm_success_regrasp.mp4)
- [Trial 18: 1 cm near. Success](video/simv3_020000_trial18_near1cm_success.mp4)
- [Trial 10: 2 cm left. Could not close on the box, fail](video/simv3_020000_trial10_left2cm_fail.mp4)

## Findings

1. **Under the demonstration conditions, the co-trained model completes the task reliably.** In ③ the first success came on the 10th trial; here it succeeded 8 of 8 times at the same spot.
2. **The "adjust to the box position" behavior learned in simulation is hardly used on the real robot.** Teacher v3 demonstrated over a range of up to 4 cm, but on the real robot a 2 cm shift failed even inside that range.
3. **The simulation teacher must move the same way as the demonstrations.** With teacher v2, mixing two different strategies left the model able to follow neither.

## Next steps

1. **Separate the causes.** Feed the trained model simulation images with the box shifted and check whether the hand follows the box. If it follows in simulation images but not on the real robot, the main cause is the image appearance gap; if it does not follow even in simulation images, the main cause is the data mix (the real demonstrations cover only one box position).
2. **Fix the workspace.** Mark and record the camera position and height and the box and bowl positions. This time the camera had moved since the demonstrations and needed a software correction. Current setup: camera height 35 cm; box and bowl positions marked with cellophane tape.
3. **Check the data before training.** After building a simulation teacher, compare its phase order, timing and posture with the demonstrations numerically before training.
4. **Check the generation range.** Teacher v3's box-position range was asymmetric left/right (2 cm toward the bowl, 4 cm on the other side). It was inherited from teacher v2, where the teacher itself failed about 4 cm toward the bowl and that side was excluded. As a departure from the usual setting, it should have been stated before generating the data.

## Environment

| Item | Details |
|---|---|
| Simulation | Isaac Sim / Isaac Lab on Runpod (NVIDIA GeForce RTX 4090), same as ④ |
| Training and real-robot evaluation | Local WSL2 / Ubuntu, LeRobot 0.6.1, NVIDIA GeForce RTX 2060 |
| Camera | Windows writes the USB camera image to a file; the evaluation script in WSL reads it |

### Main scripts ([code](code/))

| File | Runs on | Purpose |
|---|---|---|
| `teacher_v3.py` | Runpod (Isaac Lab) | Simulation teacher v3. Moves through the demonstration-matched phases and records images, joint states and commands |
| `teacher_v2.py` | Runpod (Isaac Lab) | Teacher v2. `teacher_v3.py` imports its scene setup and shared constants |
| `convert_teacher_v2.py` | Runpod | Converts successful teacher demonstrations to real-robot units as a LeRobot dataset (also used for v3) |
| `merge_local.py` | Local | Merges the real demonstrations (repeated a given number of times) with the simulation data |
| `train_cotrain.sh` | Local | ACT training |
| `run_act_eval.sh` | Local | Runs one real-robot evaluation trial; calls `rollout_warp.py` |
| `rollout_warp.py` | Local | Applies the camera correction, then runs the LeRobot evaluation |
| `return_to_start.py` | Local | Slowly moves the follower back to the start pose (first frame of take02) |

Set the robot's serial port with the environment variable `SO101_ROBOT_PORT`, and the folder of the camera adapter `so101_shared_camera.py` ([③ code](../../03_Imitation_learning_and_hardware_evaluation/01_Try_1/code/)) with `SO101_CAMERA_DIR`.
