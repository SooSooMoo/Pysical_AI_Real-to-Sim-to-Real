
## Trial Schedule and Results

■Try1: Purpose: complete one end-to-end run. [Demonstrations] Teleoperation was performed with the workpiece at a single position, <br>
　　　　　　　　　　　　　　　　　　　　　　and 20 demonstrations were recorded for data collection.<br>
　　　　　　　　　　　　　　　　　　　　　　In simulation, we also tried data augmentation by varying the workpiece position.

- **[English — Try1_ROADMAP_ENG.md](Try1_ROADMAP_ENG.md)**

- **[Remaining issues]**

　[Data and demonstrations]<br>
　①　Demonstrations at one position only<br>
　　　All 20 demonstrations had the workpiece at one position. *This was intended for this try.<br>
　　　On the real robot, the policy handled position offsets of only about 1 cm.<br>
　　　(Phase 5: Sim-to-Real Try 1-B: 12 of 20 succeeded; 8 of 8 at the demonstration position)<br>
　②　The grasp is not visible<br>
　　　With one fixed camera, the follower itself hides the moment of grasping.<br>
　　　Contact between the gripper and the workpiece cannot be checked in the video.<br>
　　　(Phase 2: Demonstration data collection)<br>
　③　Slow camera image updates<br>
　　　Images update at about 8 frames/s.<br>
　　　The 30 fps recordings contain the same image repeated.<br>
　　　(Phase 2: Demonstration data collection)<br>
　④　Lighting varies<br>
　　　Demonstrations were collected in the daytime and evaluated at night, under different lighting.<br>
　　　(Phase 3: Imitation learning and hardware evaluation)<br>
　[Work environment]<br>
　⑤　Fix the work environment<br>
　　　The camera moved after the demonstrations,<br>
　　　and the setup relies on a software image correction (a rotation of about −15.5°).<br>
　　　Fix and record the camera, workpiece, and bowl positions with jigs or marks.<br>
　　　(Phase 5: Sim-to-Real Try 1-B)<br>
　⑥　Calibration<br>
　　　Mismatches occurred repeatedly.<br>
　　　Whether calibration survives a power cycle is not yet confirmed.<br>
　　　(Phase 3: Imitation learning and hardware evaluation)<br>
　[Simulation]<br>
　⑦　Visual gap (Sim-to-Real gap)<br>
　　　A policy trained only on simulation data could not grasp on the real robot.<br>
　　　(Phase 5: Sim-to-Real Try 1-A)<br>
　⑧　Cause not yet isolated<br>
　　　In Phase 5 Sim-to-Real Try 1-B, the cause of the failure to handle position offsets<br>
　　　has not been checked:<br>
　　　the visual gap, or the single demonstration position (issue ①).<br>
　⑨　Physical and shape values are still placeholders<br>
　　　The workpiece mass (30 g), the bowl bottom diameter, the −90° wrist roll offset,<br>
　　　and the gripper opening mapping are placeholder values.<br>
　　　(Phase 4: Real-to-Sim)<br>
　　　The opening at which the gripper stops on the workpiece also differs:<br>
　　　about 30% in simulation versus about 26% on the real robot.<br>
　　　(Phase 5: Sim-to-Real Try 1-B)<br>
　⑩　The reproduced scene exists in two versions<br>
　　　The Phase 4 Real-to-Sim numbers come from a scene with the workpiece at about 15°.<br>
　　　The video matched to the real appearance uses a scene at about 35°.<br>
　　　Unify them into one scene from measurements.<br>
　⑪　Remaining differences between the teacher and the demonstrations<br>
　　　Shoulder height when opening the gripper (demo −12.5°, teacher −28.9°),<br>
　　　and gripper opening at release (demo 19.7%, teacher 33.7%).<br>
　　　(Phase 5: Sim-to-Real Try 1-B)<br>
　⑫　The teacher data range is asymmetric<br>
　　　The workpiece was spread 2 cm toward the bowl and 4 cm to the other side.<br>
　　　At 4 cm toward the bowl, the teacher itself failed.<br>
　　　(Phase 5: Sim-to-Real Try 1-B)<br>
　[Training and evaluation]<br>
　⑬　Check the data before training<br>
　　　With teacher v2, mixing in teacher data that did the task differently from the demonstrations caused failure.<br>
　　　Add a comparison with the demonstrations (order, timing, posture) to the steps before training.<br>
　　　(Phase 5: Sim-to-Real Try 1-B)<br>
　⑭　Saving the model<br>
　　　The checkpoint with the lowest evaluation loss (8,000 steps)<br>
　　　was not kept.<br>
　　　(Phase 3: Imitation learning and hardware evaluation)<br>
　⑮　Number and conditions of evaluations<br>
　　　Phase 3 Imitation learning and hardware evaluation changed conditions during evaluation,<br>
　　　so no success rate was calculated.<br>
　　　Phase 5 Sim-to-Real Try 1-B tested each offset position only once,<br>
　　　which is too few runs for a success rate.<br>
　⑯　Control cycle<br>
　　　Warnings showed the loop running below the 30 fps setting.<br>
　　　The actual cycle and camera update rate are not yet confirmed.<br>
　　　(Phase 3: Imitation learning and hardware evaluation)<br>

- **[Candidates for the next try]**

　Candidate 1: Re-collect demonstrations at spread-out positions<br>
　　　Place the workpiece at several positions (for example ±3 cm forward, back, left, and right)<br>
　　　and re-collect demonstrations by teleoperation.<br>
　　　Teach position handling directly with real-robot data.<br>
　　　Compare with the same 20-run evaluation as Phase 5 Sim-to-Real Try 1-B.<br>
　　　(Issue ①)<br>
　Candidate 2: Narrow the visual gap to make use of simulation data augmentation<br>
　　　The "visual gap" is the difference in how the whole camera image looks to the policy.<br>
　　　It includes the workpiece (the real one has a printed pattern and text), the bowl (the real one is near-black and glossy),<br>
　　　the table surface (wrinkles and shadows of the white cloth), the robot (cables, LEDs),<br>
　　　lighting and shadows, and camera rendering (distortion, noise, JPEG compression, update delay).<br>
　　　First, isolate the cause (issue ⑧).<br>
　　　If the visual gap is the cause,<br>
　　　bring the simulation's colors, lighting, and camera appearance closer to the real robot.<br>
　　　Compare with the same evaluation as Phase 5 Sim-to-Real Try 1-B.<br>
　　　(Issues ⑦⑧⑨⑩)<br>
　Candidate 3: Rework the work environment and camera setup<br>
　　　Fix the camera, workpiece, and bowl with jigs.<br>
　　　Add a wrist camera so the grasp is visible.<br>
　　　Match the lighting.<br>
　　　(Issues ②–⑥)<br>
　　　Try a 3D camera in the stage after that.<br>
　Candidate 4: Physical AI that follows spoken or written instructions<br>
　　　For example, it acts on instructions such as "Put the yellow box in the bowl" or "Move the red object to the right."<br>
　　　Add language as an input so that one model can switch between several tasks<br>
　　　(VLA: a model that handles images, language, and actions together).<br>
　　　Bring the VLA tried in an earlier repository (isaac-lab-vla-cube-lift) to the real robot.<br>

- **[Toward future tries]**

　Idea 1: Physical AI that washes dishes<br>
　　　New difficulties: water, wet and slippery objects, and scrubbing motions.<br>
　Idea 2: Physical AI that tidies up a desk<br>
　　　Recognize several objects scattered on a desk and put each in its place<br>
　　　(pens in the pen holder, blocks in the box, and so on).<br>
　　　New difficulties: telling several objects apart and sorting them.<br>
　Idea 3: Physical AI that folds laundry<br>
　　　Spread out a towel or shirt and fold it into a set shape.<br>
　　　New difficulty: soft objects that change shape with every grasp.<br>
　　　Cloth is hard to reproduce in simulation, which makes it a test of how far Real-to-Sim-to-Real can go.<br>
