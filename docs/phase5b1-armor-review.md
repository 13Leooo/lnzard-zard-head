# Phase 5B-1 — 中央・右側面装甲の再構築試作

開始基準・作業開始HEAD：`7ca2844c32a8ec8a840df0b5e16f78a1b2368c5c`。ブランチは `feature/phase3-full-head`。開始時のremote branchとPR #3 head refも同一だった。

Phase 5Aの2D観測を投影拘束として、**中央装甲と右側面装甲の2パーツだけ**を新しいBlenderファイルに作成した。Concept Aを変形・上書きしていない。参考原本、Phase 5Aの点・辺・欠測値も変更していない。

## レビュー入口

- [中央・右側面装甲のみのBlender試作](../artifacts/phase5b1-armor-reconstruction/zard-phase5b1-two-armor-trial.blend)
- [5資料の比較一覧](../artifacts/phase5b1-armor-reconstruction/comparison-overview.png)
- [red-front：正面比較](../artifacts/phase5b1-armor-reconstruction/red-front-comparison.png)
- [silver-side：斜め比較](../artifacts/phase5b1-armor-reconstruction/silver-side-comparison.png)
- [7034：側面比較](../artifacts/phase5b1-armor-reconstruction/7034-comparison.png)
- [7030比較](../artifacts/phase5b1-armor-reconstruction/7030-comparison.png) / [7032比較](../artifacts/phase5b1-armor-reconstruction/7032-comparison.png)
- [2D特徴点と3D制御点の対応表](../artifacts/phase5b1-armor-reconstruction/control-point-correspondence.md) / [CSV](../artifacts/phase5b1-armor-reconstruction/control-point-correspondence.csv)
- [Blenderオブジェクト名・頂点indexとの対応](../artifacts/phase5b1-armor-reconstruction/mesh-vertex-map.json)
- [仮XYZ・面・全観測対応・カメラ・拘束重み・上下限](../design/phase5b1/reconstruction.json)

比較図は左が原画上の観測、中央が同じ試作モデルの描画、右が原画への投影重ね合わせ。橙は観測点と既存の輪郭線、シアンはモデル投影、ピンクは仮の接続辺、白い短線は特徴点の投影残差。後方楔の四辺と赤正面の中央特徴が同じモデルに存在することを確認できる。ヘルメット全体の完成像ではない。

## 今回作った形状と根拠

|対象|使用した根拠|3Dでの扱い|
|---|---|---|
|中央の上端|F01、F02L/R：red-front。F01/F02Rはsilver/7030/7032も参照|額の横幅・上端の傾き・前後位置を投影から推定。redの画素をX/Zに直接転記していない|
|中央の折点|F03L/C/R：red、silver、7030の観測可能な点|上部と鼻先の間に折点と中央稜線を置いた。見えない7034のF03や7032のF03Rは拘束に追加しない|
|鼻先|F04：全5資料|前下方へ傾斜する中心形状の下端。対応は設計仮説で、厳密な同一物理点と断定しない|
|長い後方楔|F02R、S02R、S03R、S04R：7034最優先、silver/7030/7032で補助|4点で囲む側面支持領域を2三角形で表現。内部の対角線は数値的な面分割で、参考に新しいパネル線があるとはしない|
|中央との接続|中央のF02R→F03R→F04と側面前端S04R|中央と右側面で同じ制御点座標を使う共有辺を明示。S04Rへ渡す2枚の三角形は補間面の仮説。写真から接合線や実際の部品境界を確定したものではない|

中央はF01/F02L/F02R/F03L/F03C/F03R/F04、右側面はF02R/F03R/F04/S02R/S03R/S04Rを参照する。各メッシュの `control_ids` カスタム属性は頂点index順のID配列で、外部対応表へ追跡できる。

+Xはred-frontの画像R側、+Yは後方、+Zは上。側面近側をRとする対応自体も暫定。全XYZは**無次元の推定値**で、実測3D座標ではない。例えばF02Rは約(1.114, 0.554, 1.033)、F04は(0, -1, -1)、S02Rは約(1.287, 2.427, -0.056)。額上端から鼻先への傾斜と、額外端から後方へ伸びる楔が実際の3D面として存在する。これらの奥行き数値を製造寸法には使わない。

F01=(0,0,1)、F04=(0,-1,-1)は座標系・縮尺を選ぶためのゲージ固定で、参考から得られた絶対寸法ではない。他の座標もカメラ・弱い初期形状事前分布に依存する。F02L/F03Lは独立に推定し、右の鏡像へ固定していない。今回の中央に残る左右差も画像・カメラ仮説の影響を含む未承認の推定であり、確定デザインではない。左側面メッシュや測定済みと見なした鏡像は作っていない。

眼、眼孔、眼窩、V字口、顎、トゲ、後頭部は今回の試作に存在しない。右側面の前方補間面は将来の眼領域を含む未加工の支持面であり、眼を塞ぐ完成装甲という決定ではない。その領域の切抜き・眼の取り付け構造を作る作業には進んでいない。

## 拘束方法と未確定の対応

Phase 5Aで座標のあるF/S点だけを使用した。原本は側面7034、斜めsilver・7030・7032、正面redの役割順で扱う。画像優先係数は7034=3、silver=1.3、7030/7032/red=1。対応信頼度mediumの係数を1、tentativeを0.18とし、画素選択幅で規格化した残差へ重みを与える。`soft_l1` のロバスト損失と弱い形状事前分布を使用し、どの画像点も等式のハード拘束にしていない。

同じIDを一つの制御点へ投影することは今回の**対応仮説**である。tentativeを同一物理点と確定して三角測量したのではない。実測でない奥行きをすべて推定として記録し、別の対応やカメラでも形状が変わり得ることを残した。

特にred-frontにS02Rの観測を追加していない。正面に見えるシアンの側面装甲端はモデル予測であり、参考画像上の実測点ではない。7034のF01/F03L/C/Rにも架空の観測点を作っていない。画像固有の額輪郭O点は原画の比較線に表示するが、固定3D頂点との対応拘束にしていない。

## 仮カメラと画像合わせ

全5方向は同じ保存済みモデルから描画した。各画像の元解像度でレンダリングし、モデルと原画の間に事後の個別リサイズ・平行移動を入れていない。投影は正投影という仮説。下表の数値はカメラ校正結果や実際の撮影角ではない。

|資料|方位°|仰角°|画像ロール°|px/相対単位|原画内の平行移動(cx,cy) px|
|---|---:|---:|---:|---:|---|
|red-front|-0.45|-12.00|0.29|207.13|(599.13,684.77)|
|silver-side|49.24|-7.65|7.15|278.39|(540.45,735.87)|
|7030|48.48|-8.88|7.63|118.12|(231.70,694.62)|
|7032|66.13|-5.83|10.38|107.67|(217.64,686.41)|
|7034|83.42|-2.59|-3.28|105.48|(205.65,585.35)|

完全な投影式・仮パラメータは再構築JSONとfitスクリプトに保存した。右・上のカメラ基底へ投影し、画像ロール、px/単位の一様スケール、(cx,cy)の平行移動を適用する。(cx,cy)は合わせ込みの値で、光学的主点の測定ではない。Blenderのカメラへ同じ式を移し、ネイティブ投影との画素差は最大0.00021px未満だった。

比較図の3列は同じ原画座標の切出しを同じ倍率で表示する。各原画の切出し基準はPhase 5A JSONのdetail範囲を上下左右10px広げたもの。原寸の `*-projection-overlay.png` と `*-reference-points.png` も保存した。

[redカメラ感度](../artifacts/phase5b1-armor-reconstruction/red-front-camera-sensitivity.png)、[silver感度](../artifacts/phase5b1-armor-reconstruction/silver-side-camera-sensitivity.png)、[7034感度](../artifacts/phase5b1-armor-reconstruction/7034-camera-sensitivity.png)は、形状・スケール・位置合わせを固定して方位だけ±7°変えた投影端点。白線と紫の端点は視点由来の動きを示す。統計的な信頼区間でも別の形状候補でもない。

## 比較で確認できることと残差

|資料|確認できる特徴／残る差|観測点の平均／最大残差 px|
|---|---|---:|
|red-front|上端、鼻上部の折点、中央下端の配置を投影できる。中央の立体深度や左右差の正しさは正面だけでは証明できない|0.75 / 1.49|
|silver-side|中央から共有辺を介して後方楔へ続く。参考の眼周囲の分割・S01Rの稜線は今回のモデルに含めていない|2.43 / 4.78|
|7030|中央斜面と長い後方形状を同一試作で確認できる。細かい面の向きや曲率は未復元|1.68 / 4.30|
|7032|横寄りの楔を維持する。欠測のF03Rは強制一致していない|1.90 / 3.52|
|7034|F02R/S02R/S03R/S04Rの横長の四辺と鼻先投影を確認できる。額の曲がった外輪郭は直線的な試作と異なる|0.68 / 1.17|

[全残差CSV](../artifacts/phase5b1-armor-reconstruction/reprojection-residuals.csv)。これは合わせ込みに使った点の**再投影残差**であり、独立した評価値でも物理的な形状誤差でもない。少数点のモデルとカメラを同時に動かすと小さくできるため、数値だけで外観合格とはしない。点の間の輪郭や面の内部は同じ誤差で評価できない。

## 未解決事項・次の判断

1. **奥行きは一意に決まらない。** 正投影仮説、原画の未校正、AI資料の相互矛盾、ID対応、形状事前分布による影響を分離できていない。全XYZは設計候補のまま。
2. **探索範囲の端に達したパラメータがある。** redの仰角は下限-12°、S04RのXは上限1.6。これらを測定結果として採用しない。低残差でもカメラ・幅・奥行きの相互補償がある。見た目を合わせるために際限なく探索範囲を広げる処理は行っていない。
3. **中央と側面の面構成は暫定。** 共有辺はF02R/F03R/F04、S04Rへ至る補間は数学的に連続だが、参考がその物理的な接合位置を支持しているとは限らない。将来の眼周辺の面構成は別途判断が必要。
4. **7034の額外周に不一致が残る。** O点の曲線的な外周に対して低ポリ試作は直線的。今回の観測点残差にはこの輪郭差を含めていない。
5. **左右差は未承認。** 中央左右の深度差は独立推定の結果で、左右の実物形状が異なる証拠ではない。未観測の左側面を作る・測定済みと扱う作業はしていない。
6. **薄い開いた表面だけ。** 板厚、取付、製造用の閉じたソリッド、クリアランスは未設計。眼などがない状態での外観レビューに限定する。

## 検証・保護

[保存時記録](../artifacts/phase5b1-armor-reconstruction/build-proof.json)、[再読込・全方向同一形状の描画記録](../artifacts/phase5b1-armor-reconstruction/render-proof.json)、[検証結果](../artifacts/phase5b1-armor-reconstruction/validation.json)を保存した。

- 別Blenderプロセスで保存したファイルを開き、制御点・面・ID配列が保存前と一致した。メッシュオブジェクトは中央と右側面の2つだけ。5方向で同じ形状署名と同じblendハッシュを記録した。
- 共有辺に属する両オブジェクトの頂点差は0。2パーツ間のXZ投影の三角形内部に重なりがなく、この試作表面間の内部交差がないことを確認した。共有辺上の接触は意図的。厚みや内部空間の干渉検査ではない。
- [開始時の323追跡ファイルのハッシュ](../design/phase5b1/protected-baseline.json)を照合し、Concept A、参考原本、Phase 5Aと既存成果物の保護を確認した。
- 現在の試作blend SHA-256：`d4e2d288aa1b87e140c35ff0a0cfab0f2afa86c8b7d7ad17e030f2537ed3e0df`。

## 再生成

Python 3.12.14、NumPy 2.3.5、SciPy 1.17.0、Pillow、Blender 4.3.2を使用。追加インストールなし。Cycles CPU・12 samples。環境にOpenImageDenoiseがないためdenoiseを無効にして描画した。

固定した推定データから再描画する場合は、以下のように新しい出力先を使う。

```sh
blender -b --threads 4 --python-exit-code 1 --python scripts/blender/phase5b1_armor.py -- build outputs/phase5b1-review-new
blender -b --threads 4 --python-exit-code 1 --python scripts/blender/phase5b1_armor.py -- render outputs/phase5b1-review-new
python scripts/references/review_phase5b1.py --output-dir outputs/phase5b1-review-new
```

フィッティング自体を追試する場合は `python scripts/references/fit_phase5b1.py --output-dir outputs/phase5b1-fit-new`。既存の推定データは上書きしない。通常のBlender再生成は承認対象の固定JSONを使用し、この追試出力を自動採用しない。

GitHub APIの `gh pr view 3` はForbiddenのためDraft属性を独立に再確認できない。既存PR #3のheadブランチへのpushだけを行い、Draft解除・新PR作成・マージは行わない。

**Phase 5B-1の試作・比較資料で停止する。L-NzardとChatGPTの外観レビューと承認を待ち、Phase 5B-2へ進まない。**
