# Pysical_AI_Real-to-Sim_and_Sim-to-Real

・ロボットから実機データを収集して、模倣学習でモデル作成し、実機評価する。<br>
・シミュレーションを通じて学習・検証された制御モデルから、実際のロボットで行動にする。

## イントラダクション

・ここまでissac-labにてシミュレーションでVLAを実現してきたが、実際のロボットで行動させたいと考えた。<br>
　今、Real-to-Sim / Sim-to-Realパイプラインの構想を練っています。<br>
・構想をスケジュール化しました。下記スケジュールを確認してください。<br>

・スケジュールを元に、ロボットアーム(SO-101)購入、カメラアーム購入＆組み立てを進め、テレオペレーション環境を構築しました。<br>
・まずは、Pick and Placeで進めることにしました。<br>
・SO-101をテレオペレーションして実機データを収集し、模倣学習でモデル作成し、実機で評価しました。<br>

## スケジュール
■Try1：目的：一本通す。 [実演]ワーク位置は同じでテレオペレーションは20回実演してデータ収集した。

- **[Japanese — Try1_ROADMAP_JPN.md](Try1_ROADMAP_JPN.md)**

## 実タスクイメージ

① [SO-101実機セットアップ](01_SO-101_hardware_setup/README_JPN.md) <br>

<table>
  <tr>
    <td align="center">
      <img src="01_SO-101_hardware_setup/images/20261103_leader_and_follower.png" width="33%">
      <br><b> follower and leader </b>
    </td>
  </tr>
</table>

② [実演データの収集](02_Demonstration_data_collection/01_Try_1/README_JPN.md)  <br>

<table>
  <tr>
    <td align="center">
      <img src="02_Demonstration_data_collection/01_Try_1/images/all_character_completed.png" width="33%">
      <br><b> 作業環境 </b>
    </td>
  </tr>
</table>

　　テレオペレーション( [様子の動画:teleoperation.mp4](02_Demonstration_data_collection/01_Try_1/video/) )を実施し、<br>
　　20回の成功データを保存した<br>
  　　　　⇒　[収集した動画データ](02_Demonstration_data_collection/01_Try_1/datasets/video/)

③ [模倣学習と実機評価](03_Imitation_learning_and_hardware_evaluation/01_Try_1/README_JPN.md)  <br>

　　モデルに、今の作業環境の動画を与えて、実機で評価した <br>
　　　　　⇒　[評価の成功動画](03_Imitation_learning_and_hardware_evaluation/01_Try_1/video_evaluation/) 

④ [Real-to-Sim](04_Real_to_Sim/01_Try_1/README_JPN.md)  <br>

<table>
  <tr>
    <td align="center">
      <img src="04_Real_to_Sim/01_Try_1/images/take02_real_vs_sim.jpg" width="66%">
      <br><b> 実演（上）と仮想環境での再現（下） </b>
    </td>
  </tr>
</table>

　　作業環境をIsaac Labで再現し、実演take02の関節の動きで、つかんで入れる作業を再生した<br>
　　　　⇒　[再現の動画](04_Real_to_Sim/01_Try_1/results/task02/)

⑤ [Sim-to-Real](05_Sim_to_Real/02_Try_1-B_from_04_try_1/README_JPN.md)  <br>

<table>
  <tr>
    <td align="center">
      <img src="05_Sim_to_Real/02_Try_1-B_from_04_try_1/images/sim_vs_real_phases.jpg" width="90%">
      <br><b> シミュレーションの教師（上）と実機での評価（下） </b>
    </td>
  </tr>
</table>

　　[Try 1-A](05_Sim_to_Real/01_Try_1-A/README_JPN.md)：シミュレーションのデータだけで学習したモデルは、実機では箱に近づいたが、つかめなかった<br>
　　[Try 1-B](05_Sim_to_Real/02_Try_1-B_from_04_try_1/README_JPN.md)：シミュレーションのデータ100本と実演20本で学習し、実機で20回中12回成功（実演と同じ位置では8回中8回）<br>
　　　　⇒　[実機評価の動画](05_Sim_to_Real/02_Try_1-B_from_04_try_1/video/)

 
