
# SO-101実演データの収集　　2026/11/5-11/13

## カメラアーム、カメラ設置パーツ、購入を申込

## カメラアーム、カメラ設置パーツ等、到着
<table>
  <tr>
    <td align="center">
      <img src="images/camera_arm_parts.jfif" width="33%">
      <br><b> カメラアーム、カメラ設置パーツ等 </b>
    </td>
  </tr>
</table>

## カメラアーム、組み立て
<table>
  <tr>
    <td align="center">
      <img src="images/arm_camera_setting_completed_1.png" width="33%">
      <br><b> 組み立て後、全体 </b>
    </td>
    <td align="center">
      <img src="images/arm_camera_setting_completed_2.png" width="33%">
      <br><b> 組み立て後、カメラ部 </b>
    </td>
  </tr>
</table>

## 作業環境、完成
<table>
  <tr>
    <td align="center">
      <img src="images/all_character_completed.png" width="33%">
      <br><b> 作業環境 </b>
    </td>
  </tr>
</table>

## 02-1. カメラの接続・映像確認 
付属USBカメラを接続。Ubuntuで白い爪と作業対象が同じ画面に映る位置に固定する。

### A. Windows用の撮影環境を作る
　・Windows用Pythonを準備 / 撮影環境を作る / Windowsでライブ映像を表示する / Ubuntuへの映像受け渡しを確認する <br>

### B. カメラの仮置き・撮影位置の決定
　・白い爪と作業対象(ワークと入れ物)が同じ画面に映る位置に固定する。

<table>
  <tr>
    <td align="center">
      <img src="images/image_from_camera.jpg" width="33%">
      <br><b> カメラからの画像 </b>
    </td>
  </tr>
</table>
      
## 02-2. 作業を決めて試し撮り 
例：ブロックをA地点からB地点へ移す。1回記録し、映像・関節位置・操作指令を確認する。

### A. 作業内容
　・黒いリーダーで白いフォロワーを操作し、黄緑のワークをつかみ、持ち上げて赤い入れ物へ移し、爪を開いて置く。 <br>

### B. 動作確認・調整
　- 記録前にリーダーとフォロワーの姿勢を近づけ、追従を確認した。 <br>
　- 肩・肘の上方向への追従が止まる症状に対し、現在位置から目標位置までの差の制限を調整した。 <br>
　- 肩の上下・肘は4度、その他の関節は設定値3で試行し、ワークを入れ物へ置くまでの動作を確認した。 <br>
　- 制御・記録の設定は30fpsとした。 <br>
　- 終了時の脱力による落下を防ぐため、プログラム終了後もフォロワーの保持トルクを残す設定を使用した。<br>
 　　電源を切る際は、アームを支えてから切る。 <br>

### C. 試し撮りの結果
　・試行 `retry04` で、黄色いワークを赤い入れ物へ置く作業に成功した。記録処理と動画のエンコードはエラーなく終了した。 <br>

| 項目 | 記録内容 |
| --- | --- |
| データセット名 | `so101_yellow_pick_place_retry04_20261112_154246` |
| エピソード数 | 1 |
| 記録時間の設定 | 60秒 |
| 保存フレーム数 | 1,789 |
| データセットの設定fps | 30 |
| 映像 | 640 × 480、AV1形式のMP4 |
| 関節位置 | `observation.state`：6関節 |
| 操作指令 | `action`：6関節 |
| 数値データ | Parquet形式 |
| 収集時の保存先 | ローカルPC（自動アップロードなし） |

カメラはWindowsで撮影し、共有フォルダーの画像をUbuntu側で読み取る方式を使用した。事前確認での画像更新は約8.1枚／秒だったため、30fpsの保存映像には同じ画像が繰り返し含まれる。

### D. 保存ファイル

- 数値データ：`data/chunk-000/file-000.parquet`
- 動画：`videos/observation.images.workspace/chunk-000/file-000.mp4` --->  [動画](video/so101_retry04.mp4)
- メタデータ：`meta/info.json`

### E. 検証結果と今後の改善

　・関節位置・操作指令は各1,789行×6関節で、NaN・無限大がないことを確認した。動画は全1,789フレームを読み取れ、数値データとフレーム数が一致した。<br>
 　　目視でも黒い帯・画像の欠け・長い映像停止は見られなかった。<br>
　・把持の瞬間はフォロワー自身に隠れるため、爪とワークの接触状態を映像で直接確認できない。<br>
 　　今回は試し撮りの成果物として保存し、今後の学習用実演の収集に向けて、把持が見えるようカメラ位置を調整する。<br>

## 02-3. 実演データを集める 
同じ作業を繰り返して記録し、成功した実演データを学習用にまとめる。

SO-101のリーダーを操作し、フォロワーによる「黄緑のワークをつかみ、持ち上げ、赤い入れ物へ運んで置く」実演を収集した。<br>
成功実演20件を採用し、模倣学習用データセットを作成した。<br>

 [テレオペレーション：実演データ収集の動画](video/) teleoperation.mp4

#### 収集方法

- 白いフォロワーと黒いリーダーを使用し、保存済みのキャリブレーションを再利用した。
- 作業領域をロボットの向かい側から1台のカメラで撮影した。
- 試し撮りで画角を調整した後、同じ画角・制御設定で収集した。
- 5件ずつ4回に分けて収集した。
- 各回は操作者のEnter入力を開始の合図とし、保存完了後に成功・失敗を記録した。次の実演前に黄緑のワークとアームを戻した。
- 通算8件目は撮り直し、元の8件目を除いて撮り直した実演データを採用した。

| 項目 | 内容 |
|---|---|
| 採用実演数 | [20エピソード](datasets/video/) |
| カメラ画像 | 640 × 480、RGB |
| 記録の設定fps | 30 |
| 数値データ | `observation.state`、`action`、それぞれ6要素 |
| 対象関節 | 土台回転、肩、肘、手首曲げ、手首回転、グリッパー |
| データ形式 | LeRobot Dataset v3.0 |

#### データ検査と統合

5件ごとに数値データと動画を検査し、撮り直した8件目も同様に確認した。

- メタデータと数値データの行数が一致すること。
- `observation.state`と`action`が6要素で、NaN・無限大がないこと。
- フレーム番号が0から連続し、時刻が単調増加して設定fpsと一致すること。
- 動画を全フレーム読み取れ、解像度が640 × 480であること。
- 動画と数値データのフレーム数が一致すること。

終了後の待機区間を実演ごとに整理し、元データを変更せずに別の学習用データセットへ統合した。<br>
採用元データは合計20,650フレーム、整理・統合後は20エピソード、15,540フレームとなった。

統合後も、数値データが保持されていることと、動画のフレーム数が一致することを確認した。<br>
動画はH.264で再エンコードしたため、元動画とのバイト単位の一致を意味するものではない。

今回の検査はファイル構造・数値・時刻の整合性を確認するものであり、全画像が異なることや、カメラと関節データの実時間での同期精度まで保証するものではない。

**結果：成功実演20件を採用し、学習用データセットの準備を完了した。**

## コード

テレオペレーションと記録に使ったコードを [code/](code/) に置いた。

| ファイル | 実行場所 | 内容 |
| --- | --- | --- |
| [so101_camera_preview.py](code/so101_camera_preview.py) | Windows | カメラ番号を切り替えてライブ映像を表示する（02-1 A） |
| [so101_camera_share.py](code/so101_camera_share.py) | Windows | カメラ映像を `so101-camera-share/latest.jpg` に書き出し続ける。記録中は起動したままにする |
| [so101_camera_receive_check.py](code/so101_camera_receive_check.py) | Ubuntu（WSL） | 共有された画像が更新されて届くかを10秒間確認する |
| [so101_shared_camera.py](code/so101_shared_camera.py) | Ubuntu（WSL） | 共有画像をLeRobotのカメラ（`so101_shared_jpeg`）として読み込む。③の [code/](../../03_Imitation_learning_and_hardware_evaluation/01_Try_1/code/) と同じもの |
| [record_shared_camera.py](code/record_shared_camera.py) | Ubuntu（WSL） | `so101_shared_camera.py` を登録してから、LeRobotの記録（`lerobot_record`）を起動する |
| [collect_so101_demos.sh](code/collect_so101_demos.sh) | Ubuntu（WSL） | 02-3の収集手順。1件ごとに35秒記録し、結果を入力した後、録画なしのテレオペ30秒でアームを開始姿勢へ戻す |

`collect_so101_demos.sh` は、収集時にターミナルへ直接入力したコマンドを1つのファイルにまとめ直したもの。LeRobotの設定は収集時と同じで、シリアルポートとカメラの共有フォルダーだけを環境変数で指定する。

```bash
export SO101_ROBOT_PORT=/dev/serial/by-id/<follower-port>
export SO101_LEADER_PORT=/dev/serial/by-id/<leader-port>
export SO101_CAMERA_SHARE=/mnt/c/Users/<windows-user>/so101-camera-share
bash collect_so101_demos.sh 1 5   # 通算1〜5件目
```
