# Phase 5B-2 — 右側基準の左右対称装甲

L-NzardによるPhase 5B-1の外観方向性承認を引き継ぎ、右側面装甲を固定して左側面を追加した。開始HEADは指定の `5769edc89ae237a2cd9cd5e36f137b06043d385e`、ブランチは `feature/phase3-full-head`。開始時のremote branchとPR #3 head refも一致した。

## 成果物

- [中央・左右側面装甲のBlender試作](../artifacts/phase5b2-symmetric-armor/zard-phase5b2-symmetric-armor.blend)
- [正面・左右斜め・左右側面の一覧](../artifacts/phase5b2-symmetric-armor/five-view-overview.png)
- 個別画像：[正面](../artifacts/phase5b2-symmetric-armor/front-render.png) / [右斜め](../artifacts/phase5b2-symmetric-armor/oblique-right-render.png) / [左斜め](../artifacts/phase5b2-symmetric-armor/oblique-left-render.png) / [右側面](../artifacts/phase5b2-symmetric-armor/right-render.png) / [左側面](../artifacts/phase5b2-symmetric-armor/left-render.png)
- [7034・旧試作・対称試作・右側投影の比較](../artifacts/phase5b2-symmetric-armor/7034-comparison.png)
- [正面の対称軸・制御点](../artifacts/phase5b2-symmetric-armor/front-symmetry-overlay.png) / [原寸7034の投影重ね合わせ](../artifacts/phase5b2-symmetric-armor/7034-right-projection-overlay.png)
- [制御点の出典・ミラー推定分類](../design/phase5b2/symmetry-provenance.json) / [オブジェクト・頂点index対応CSV](../artifacts/phase5b2-symmetric-armor/control-point-map.csv)
- [左右対称性・共有辺・法線・交差の検証結果](../artifacts/phase5b2-symmetric-armor/validation.json)

## 実際に変更した形状

Phase 5B-1の保存済みBlenderを読み込み、別名で新しいファイルへ保存した。右側面の頂点座標・頂点順序・面構成と、中央の右側・中心線の制御点は完全に維持した。再フィッティング、スケール変更、右側の曲率変更は実施していない。

1. `RightWedgeArmor` の各頂点を `(-x,y,z)` に写し、`LeftWedgeArmor` を追加した。基準面はX=0。Y/Zはそのままコピーした。
2. 左の各面の頂点順序を右の逆順にした。鏡像変換による向きの反転を打ち消し、法線がX成分だけ反転するようにした。
3. `CentralArmor` はF02LとF03Lだけを、それぞれF02R・F03Rの鏡像へ置換した。中央の面接続と頂点順序は既に鏡像関係を満たしているため、維持した。
4. 中央と右はF02R→F03R→F04、中央と左はF02L→F03L→F04の共有辺を持つ。別オブジェクトの対応頂点は同座標であり、隙間や面のオフセットを設けていない。製造用の結合ソリッドにはしていない。

|中央の変更点|Phase 5B-1の保存値XYZ（概数）|今回のXYZ（概数）|根拠|
|---|---|---|---|
|F02L|(-1.110780, -0.001940, 0.904002)|(-1.113974, 0.553990, 1.032920)|保存済みF02RのX符号だけ反転|
|F03L|(-0.492331, -0.540992, -0.151614)|(-0.474705, -0.368041, -0.115005)|保存済みF03RのX符号だけ反転|

旧中央装甲の左側推定値や旧ファイルは保護した。座標の正確な保存値と変更前後は[build-proof.json](../artifacts/phase5b2-symmetric-armor/build-proof.json)に記録した。

## 実測観測とミラー推定の区別

右側の根拠はPhase 5Aの**画像上の2D観測**と、それを使ったPhase 5B-1の3D推定。右側も、奥行きまで実測された3D座標ではない。Phase 5B-1の対応がtentativeである点や、カメラ・奥行きの不確定性は引き継ぐ。

左側のF02L/F03L/S02L/S03L/S04Lは、今回のモデルでは右側制御点のミラー推定。対応する左側写真を新たに測定・フィッティングした点ではない。データに `mirror_estimate_not_left_observation` を付け、出典を右側の制御点と元の2D観測へ遡れるようにした。Phase 5Aに存在する左側の観測値も変更していない。対称化した左側がそれらの投影へ完全一致するとは主張しない。

F01/F03C/F04はX=0の既存推定点。左右共通の中心点として維持した。単位は引き続き相対単位であり、製造寸法や板厚ではない。

## 検証結果

別Blenderプロセスで新ファイルを再読込し、保存時の座標・面・ID・法線が一致することを確認した。同じ形状署名のまま5方向と7034方向を描画した。

|項目|結果|確認方法|
|---|---|---|
|左右側面の鏡像誤差|0|全対応頂点の(-x,y,z)と左側保存値を比較|
|中央装甲の鏡像誤差|0|中心点と左右対応点、面の鏡像接続を比較|
|中央と左右の共有辺|隙間0|左右各F02/F03/F04の全対応頂点を比較|
|面の向き|正常|左面の頂点順序が右の逆順、共有辺の巡回方向が互いに逆であることを確認|
|法線の鏡像誤差|側面0・中央0|法線のX成分だけ反転した値と相手の法線を比較。中央は前方、側面は各外側を向くことも確認|
|予期しない交差|検出なし|保存モデルの実際の14三角形について全91組を3Dで確認。自己交差・共面の面積重複も対象。意図した共有辺・共有頂点の接触は許容|
|正面の左右対称性|幾何形状は完全対称|正面投影の鏡像差は最大約0.000029px。浮動小数点演算の丸め幅で、3D鏡像誤差は0|
|7034の右装甲投影|変化0px|Phase 5B-1と同じカメラで右装甲の全制御点を比較。右の面・座標も不変なので、面の投影も維持|
|既存資料の保護|363ファイル不変|開始コミットの追跡ファイルをハッシュ照合。Concept A、Phase 5A、Phase 5B-1、原本と既存資料を含む|

交差検査は2D投影の重なりだけで判定していない。側面の斜めの面は投影上で重なることがあるため、Blenderの三角形分割を[evaluated-triangles.json](../artifacts/phase5b2-symmetric-armor/evaluated-triangles.json)へ読み出し、3Dの交差点・共面重複を検査した。位置許容幅は相対単位1e-6、共面の面積重複判定は1e-9。薄い開いた表面の検査で、板厚を持つ物体同士のクリアランス検証ではない。

[保存・描画証跡](../artifacts/phase5b2-symmetric-armor/render-proof.json)と[保護対象のSHA-256一覧](../artifacts/phase5b2-symmetric-armor/protected-baseline.json)を保存した。新blendのSHA-256は `22ca6509c1725ab548c6e30a23eab02c4850161e17e49fea08d6a83dc3a63d03`。

## レンダリング条件と7034比較の読み方

通常5方向は正投影、960×960、同一ortho_scale=4.6、注視基準(0,0.7,0)。方位は正面0°、左右斜め±45°、左右真横±90°。仰角は斜め8°、正面・真横0°。左右同条件の照明で、同じ保存形状を描画した。赤が中央、青が左右装甲。

7034方向はPhase 5B-1のRef_7034カメラをそのまま使用し、658×1536の原寸、元の照明で描画した。比較は全列共通の原画crop (85,395,510,810) と表示倍率を使用。後から個別の位置合わせや変形は行っていない。描画はCycles CPU、16 samples、denoise無効。旧比較画像は保存済み12 samplesを再利用している。

7034の比較図では原本、承認済みPhase 5B-1、新試作、原画上の右側投影を並べた。橙が旧投影、シアンが新投影で完全に重なる。緑の丸は元の画像観測点で、モデル投影との既存の微小残差はそのまま。

新しい左装甲が右装甲の下端の奥へ少し見えるため、**フルモデルの描画全体ではシルエットの一部や陰影が変わる**。これは追加した左側面の可視部分であり、右側面装甲を修正した結果ではない。右装甲単体の頂点・面・投影は維持されている。

## 残る未確定事項と停止点

- 左側形状は承認済み右側のミラー推定であり、未観測部分を実測済みにしたものではない。今回、左右の異なる参考画像を再び一致させる処理はしていない。
- Phase 5B-1の奥行き・仮カメラ・接続面の仮説を保持している。中央と側面の共有辺は連続だが、現物の部品境界を確定したものではない。
- 額の直線的な外輪郭と参考画像との差、粗い面分割、眼領域を含む未加工の支持面は残る。今回の対称化のために独自の装飾や分割線を追加していない。
- メッシュは中央・左右側面の3つの開いた表面だけ。眼、口、顎、トゲ、後頭部を追加・修正していない。製造用メッシュや板厚の工程へ進んでいない。

GitHub APIは今回もForbiddenとなり、Draft属性の独立再確認はできなかった。既存PR #3のheadブランチだけを更新し、Draft解除・新PR作成・マージの操作は行わない。

**Phase 5B-2で停止する。L-NzardとChatGPTの外観レビューと承認を待ち、Phase 5B-3には進まない。**

## 再生成

既存成果物を保護するため、新規出力先を使う。Blender 4.3.2、Pythonの既存NumPy/Pillowを使用し、依存追加はしていない。

```sh
blender -b --threads 4 --python-exit-code 1 --python scripts/blender/phase5b2_symmetry.py -- build outputs/phase5b2-review-new
blender -b --threads 4 --python-exit-code 1 --python scripts/blender/phase5b2_symmetry.py -- render outputs/phase5b2-review-new
blender -b --threads 4 --python-exit-code 1 --python scripts/blender/phase5b2_symmetry.py -- triangles outputs/phase5b2-review-new
python scripts/references/review_phase5b2.py --output-dir outputs/phase5b2-review-new
```
