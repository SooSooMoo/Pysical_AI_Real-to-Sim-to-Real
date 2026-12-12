# SO-101 全体スケジュール

**2026年11月13日時点** ｜ 3-2 模倣学習と評価を完了。4.Real-to-Simの検討に入りたいが、VLMはリポジトリ[isaac-lab-vla-cube-lift]で実施済みのため、現時点で全体を一本通したことになります。今後については検討します。

目標：実機で集めた実演をもとに、仮想環境で学習・改善した動作を実機で検証する。

| 大項目 | 中項目 | 小項目・完了の目安 | 状態 |
| --- | --- | --- | --- |
| ① [SO-101実機セットアップ](01_SO-101_hardware_setup/README_JPN.md)  | 1-1 PC環境の準備 | Ubuntu・LeRobotを準備し、USB接続とアクセス権を確認する。 | 完了 |
| ① SO-101実機セットアップ | 1-2 両アームの準備 | 台座を固定し、配線・電源・モーター通信を確認。両アームの校正データを保存する。 | 完了 |
| ① SO-101実機セットアップ | 1-3 テレオペレーション | 黒いリーダーで操作し、白いフォロワーの全6関節の追従を確認する。 | 完了 |
| ② [実演データの収集](02_Demonstration_data_collection/01_Try_1/README_JPN.md) | 2-1 カメラの接続・映像確認 | 付属USBカメラを接続。Ubuntuで白い爪と作業対象が同じ画面に映る位置に固定する。 | 完了 |
| ② 実演データの収集 | 2-2 作業を決めて試し撮り <br> **"MimicAndCapture"** | 例：ブロックをA地点からB地点へ移す。1回記録し、映像・関節位置・操作指令を確認する。 | 完了 |
| ② 実演データの収集 | 2-3 実演データを集める | 同じ作業を繰り返して記録し、成功した実演データを学習用にまとめる。 | 完了 |
| ③ [模倣学習と実機評価](03_Imitation_learning_and_hardware_evaluation/01_Try_1/README_JPN.md) | 3-1 学習環境の確認 | PyTorchでGPUの動作を確認し、手元のPCと外部GPUのどちらを使うか決める。 | 完了 |
| ③ 模倣学習と実機評価 | 3-2 模倣学習と評価 | 実演データでモデルを学習。白いフォロワーで同じ作業を試し、成功回数と失敗の傾向を記録する。 | 完了 |
| ④ [Real-to-Sim](04_Real_to_Sim/01_Try_1/README_JPN.md)  | 4-1 作業環境の再現 | 白いアーム、机、対象物、カメラの位置と寸法をシミュレーションで再現する。 | 完了 |
| ④ Real-to-Sim | 4-2 実機との比較 | 記録した動きを仮想アームで再生し、爪先の軌跡と対象物の動きを実機と比較する。 | 完了 |
| ⑤ [Sim-to-Real](05_Sim_to_Real/02_Try_1-B_from_04_try_1/README_JPN.md)  | **5-1 仮想環境での学習・改善** | 対象物の位置や照明を変え、同じ作業を仮想環境で練習・評価する。 | **完了** |
| ⑤ Sim-to-Real | **5-2 実機での検証** | 改善したモデルを白いフォロワーで試し、③で記録した成功率と比較する。 | **完了** |

**MimicAndCapture**（動きのまねとデータ記録）――これはロボットのデータ収集における「Hello World」のようなものです。動きを模倣し、場面を記録し、データを保存する。この名前は私が考案しました。

## カメラ設定の記録（Try1）

露出・ホワイトバランス・ピントは自動のままで、値は記録していない。Try2では手動に切り替えて値を固定し、ここに記録する。

| 項目 | Try1の値 | 出典 |
| --- | --- | --- |
| 解像度 | 640 × 480（カメラの既定値） | [so101_shared_camera.py](02_Demonstration_data_collection/01_Try_1/code/so101_shared_camera.py) |
| 露出・ホワイトバランス・ピント | 自動（設定していない） | [so101_camera_share.py](02_Demonstration_data_collection/01_Try_1/code/so101_camera_share.py) |
| 画像の保存間隔 | 0.1秒ごと（実測で約8枚/秒） | so101_camera_share.py、②のREADME |
| 画像の形式 | JPEG（OpenCVの既定の画質） | so101_camera_share.py |
| 記録・制御の周期 | 30 fps（同じ画像が繰り返し使われる） | ③の評価スクリプト |
| カメラの高さ | 35 cm（⑤ Try 1-Bの時点） | [⑤ Try 1-BのREADME](05_Sim_to_Real/02_Try_1-B_from_04_try_1/README_JPN.md) |
| 画像の補正 | 約−15.5°の回転と平行移動（⑤ Try 1-Bの評価時） | [rollout_warp.py](05_Sim_to_Real/02_Try_1-B_from_04_try_1/code/rollout_warp.py) |
| 照明 | 実演の収集は日中、評価は夜間（部屋の照明） | [③のREADME](03_Imitation_learning_and_hardware_evaluation/01_Try_1/README_JPN.md) |
