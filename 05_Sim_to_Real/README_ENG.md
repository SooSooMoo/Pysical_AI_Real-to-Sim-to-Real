# 05 · Sim-to-real experiments with the SO-101

[日本語](README_JPN.md) · [Project overview](../)

**Status as of December 2, 2026.** The goal is for an ACT (Action Chunking Transformer) policy trained in simulation to use natural camera images and joint readings from the physical robot to grasp a yellow box, carry it to a bowl, and release it inside. The physical arm approached the box, but its left jaw remained over the top face and the arm moved back. **This policy has yet to grasp, carry, and deposit the box on hardware.** An earlier policy completed the task after training on physical demonstrations, a different training condition.

## Experimental setup

We recreated the SO-101, box, bowl, and work camera in Isaac Sim and Isaac Lab on Runpod. We recorded images and joint states synchronized with teacher commands. We fine-tuned ACT and compared predictions on saved images using a local Ubuntu environment. On hardware, we used the laterally offset pose from frame 47 of successful demonstration EP10 as the starting reference. The policy takes a camera image and joint state and outputs a chunk of 30 joint targets. We limited speed and command displacement on hardware, and an operator confirmed continuation between chunks.

## Training and evaluation

| Model or controller | Conditions and observations |
|---|---|
| 18,000 → 18,100 steps | The 18,000-step policy approached through chunk 4 on hardware and retreated during chunks 5 and 6. After 100 more training steps, the predicted shoulder changes on saved images of those two scenes shifted from −1.33° to +0.011° and from −1.29° to +0.187°. This comparison measured policy predictions. |
| STEP 90 | We tuned this candidate while evaluating both alignment and descent. At frame 107 of its own simulation rollout, the horizontal image coordinate of the box center fell between the fingertips. At frame 137 the lowest points of the jaws were still 26.1 mm and 27.3 mm above the table, higher than the 25 mm box top. |
| Simulation teacher | Starting from frame 137, the teacher opened the jaws, raised the hand for clearance, shifted laterally, lowered, closed, and lifted. The box rose about 11.1 mm above its initial position and was held for one second. This single successful demonstration yielded 528 consecutive frames. |
| balanced20 | We fine-tuned this candidate using the teacher data and executed 21 chunks on hardware, totaling 630 policy targets. The arm approached and the gripper changed its opening, but the jaws did not reach a pose from which they could straddle the box. |

![Physical camera view at target 20 of chunk 21](media/real-alignment.jpg)

Chunk 21, target 20. The left fingertip still overlaps the yellow box, with clearance on the right.

[Watch the 21-chunk approach from the physical camera (MP4, 17 seconds)](media/real-rollout.mp4) — A time-lapse assembled from 85 camera images saved during the trial, in capture order at five frames per second. Playback does not represent real-time robot speed.

[Viewing the approach maneuver for Section 21 via the onboard camera (real-rollout.mp4, 17 seconds)] — A time-lapse reconstructed from 85 images captured during the test, played back in the order they were taken at a rate of 5 frames per second. The speed shown does not reflect the actual operational speed.
▲ We have not yet succeeded in grasping the target object with the actual hardware.

## Where the physical grasp failed

At targets 10–20 of chunk 21, the **horizontal image coordinate** of the box center lay between the fingertips. The left fingertip still overlapped the top face, while a gap remained between the right jaw and the right edge of the box. The center coordinate alone cannot establish that both jaws have room to descend along the sides.

| Chunk 21 measurement | Policy target | Hardware reading |
|---|---:|---:|
| Opening at target 10 (initial opening 27.01%) | 23.45% | 23.82% |
| Opening at target 20 | 23.52% | 23.27% |
| Shoulder pan change from target 20 to 30 | −1.55° | −1.49° |

Gripper readings were taken just before the final transmission of each target. The jaws narrowed during alignment. Late in the chunk, even the fixed jaw moved back to the right in the image. The reversal was present in the raw shoulder command, and the joint followed it. Why the policy selected that motion at this point remains unresolved.

## Did visual differences affect the policy?

- **Real versus simulated images.** Holding the 18,100-step policy's joint input at the measured hardware state, we changed only the image. In chunks 5 and 6, the predicted endpoint height changes were +4.1 and +8.4 mm with real images, and −26.3 and −25.8 mm with simulated images. The image change reversed the predicted vertical direction.
- **Printing on the box.** Filling printed regions in saved real images with surrounding box colors changed the predicted horizontal hand position by up to 4.54 mm in chunk 1 and 1.64 mm in chunk 5. The edits did not consistently improve approach toward the box center. These tests do not establish printing as the main cause of failure.

## Next experiments and success criteria

1. **Reproduce the failure pose.** Use the real image and measured joints at target 20 of chunk 21 to reproduce the left fingertip over the box and the clearance on the right in simulation. In the existing 528 frames, the left jaw is already near the left edge before the lateral shift. A recovery demonstration from the observed offset still needs to be recorded.
2. **Teach lateral recovery.** Record a teacher demonstration that maintains the opening while shifting laterally. Immediately before descent, use images and simulated geometry and position measurements to verify that the inner surface of each jaw clears its respective box edge and that the hand has not pushed the box.
3. **Re-evaluate the policy acting alone.** After fine-tuning, test alignment and previously learned descent motions. In an earlier alignment-focused experiment, the predicted motion in a scene requiring an 18.1 mm teacher descent changed from a 19.9 mm descent to an 11.0 mm rise.
4. **Evaluate the complete task on hardware.** From the same offset start, use natural camera images and record bilateral clearance, descent, closure, lift, transport, and release into the bowl. Count successful physical policy rollouts separately from improvements on saved images and teacher-controlled trials.
