# Pysical_AI_Real-to-Sim_and_Sim-to-Real

・Collect data from the actual robot, build a model using imitation learning, and evaluate it on the physical robot.<br>
・Control models, learned and verified through simulation, are translated into actions performed by an actual robot.

## Introduction
・Having implemented VLA through simulations in Isaac Lab, I now want to deploy it on an actual robot.<br>
　I am currently developing a concept for Real-to-Sim and Sim-to-Real pipeline.<br>
・I have mapped out the concept into a schedule. Please review the schedule below.<br><br>

・Based on the schedule, we proceeded with the purchase of a robot arm and a camera arm—including the assembly of the latter—and established a teleoperation environment.<br>
・First of all, I decided to proceed with Pick and Place. <br>
・We teleoperated the SO-101 to collect actual machine data, created a model using imitation learning, and evaluated it on the actual machine. <br>

## Schedule
■Try1: Purpose: complete one end-to-end run. [Demonstrations] The workpiece was kept in the same position, and 20 teleoperated demonstrations were recorded for data collection.

- **[English — Try1_ROADMAP_ENG.md](Try1_ROADMAP_ENG.md)**

## Actual Tasks Image

① [SO-101 hardware setup](01_SO-101_hardware_setup/README_ENG.md) <br>

<table>
  <tr>
    <td align="center">
      <img src="01_SO-101_hardware_setup/images/20261103_leader_and_follower.png" width="33%">
      <br><b> follower and leader </b>
    </td>
  </tr>
</table>

② [Demonstration data collection](02_Demonstration_data_collection/01_Try_1/README_ENG.md)  <br>

<table>
  <tr>
    <td align="center">
      <img src="02_Demonstration_data_collection/01_Try_1/images/all_character_completed.png" width="33%">
      <br><b> work environment </b>
    </td>
  </tr>
</table>

　　Performed teleoperation ( [video of the process: teleoperation.mp4](02_Demonstration_data_collection/01_Try_1/video/) )<br>
　　and saved data from 20 successful trials<br>
　　　　⇒　[Collected video data](02_Demonstration_data_collection/01_Try_1/datasets/video/)

③ [Imitation learning and hardware evaluation](03_Imitation_learning_and_hardware_evaluation/01_Try_1/README_ENG.md)  <br>

　　We provided the model with video of the current operating environment and evaluated its performance on the actual hardware. <br>
　　　　⇒　[Video of successful evaluation](03_Imitation_learning_and_hardware_evaluation/01_Try_1/video_evaluation/)

④ [Real-to-Sim](04_Real_to_Sim/01_Try_1/README_ENG.md)  <br>

<table>
  <tr>
    <td align="center">
      <img src="04_Real_to_Sim/01_Try_1/images/take02_real_vs_sim.jpg" width="66%">
      <br><b> demonstration (top) and its reproduction in simulation (bottom) </b>
    </td>
  </tr>
</table>

　　Recreated the workspace in Isaac Lab and replayed the grasp-and-place task with the joint motion of demonstration take02<br>
　　　　⇒　[Videos of the reproduction](04_Real_to_Sim/01_Try_1/results/task02/)

⑤ [Sim-to-Real](05_Sim_to_Real/02_Try_1-B_from_04_try_1/README_ENG.md)  <br>

<table>
  <tr>
    <td align="center">
      <img src="05_Sim_to_Real/02_Try_1-B_from_04_try_1/images/real_vs_sim_phases.jpg" width="90%">
      <br><b> evaluation on the real robot (top) and the simulation teacher (bottom) </b>
    </td>
  </tr>
</table>

　　[Try 1-A](05_Sim_to_Real/01_Try_1-A/README_ENG.md): A model trained only on simulation data approached the box on the real robot but did not grasp it<br>
　　[Try 1-B](05_Sim_to_Real/02_Try_1-B_from_04_try_1/README_ENG.md): Trained on 100 simulation episodes and 20 demonstrations, it succeeded in 12 of 20 trials on the real robot (8 of 8 at the demonstration position)<br>
　　　　⇒　[Videos of the real-robot evaluation](05_Sim_to_Real/02_Try_1-B_from_04_try_1/video/)

