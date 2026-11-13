# Phase 5B-3 — 右目の外周リング・支持部追加試作

開始HEADは指定の `e039fde0ae77c98258f1168a31d747d004e07e3f`、ブランチは `feature/phase3-full-head`。Phase 5B-2の承認済み装甲を読み込み、**3装甲を固定したまま右側の外周リングと薄い環状支持部だけ**を追加し、新しいBlenderに保存した。

## 成果物

- [右リング追加Blender試作](../artifacts/phase5b3-right-eye/zard-phase5b3-right-eye-trial.blend)
- [正面・斜め・右側面の一覧](../artifacts/phase5b3-right-eye/three-view-overview.png)
- [参考5資料の比較一覧](../artifacts/phase5b3-right-eye/reference-comparisons.png)
- [2D輪郭点と3D制御点区間の対応表](../artifacts/phase5b3-right-eye/rim-correspondence.md) / [全対応CSV](../artifacts/phase5b3-right-eye/rim-observation-correspondence.csv)
- [実際の3D外周制御点CSV](../artifacts/phase5b3-right-eye/outer-rim-controls.csv)
- [位置・向き・突出量・元の観測・支持接触点JSON](../design/phase5b3/eye-placement.json)
- [装甲不変・共有辺・対称性・接触の検証](../artifacts/phase5b3-right-eye/validation.json)

|資料|装甲を含む比較|眼の拡大比較|原寸輪郭オーバーレイ|
|---|---|---|---|
|red-front|[比較](../artifacts/phase5b3-right-eye/red-front-comparison.png)|[拡大](../artifacts/phase5b3-right-eye/red-front-eye-detail.png)|[原寸](../artifacts/phase5b3-right-eye/red-front-contour-overlay.png)|
|silver-side|[比較](../artifacts/phase5b3-right-eye/silver-side-comparison.png)|[拡大](../artifacts/phase5b3-right-eye/silver-side-eye-detail.png)|[原寸](../artifacts/phase5b3-right-eye/silver-side-contour-overlay.png)|
|7030|[比較](../artifacts/phase5b3-right-eye/7030-comparison.png)|[拡大](../artifacts/phase5b3-right-eye/7030-eye-detail.png)|[原寸](../artifacts/phase5b3-right-eye/7030-contour-overlay.png)|
|7032|[比較](../artifacts/phase5b3-right-eye/7032-comparison.png)|[拡大](../artifacts/phase5b3-right-eye/7032-eye-detail.png)|[原寸](../artifacts/phase5b3-right-eye/7032-contour-overlay.png)|
|7034|[比較](../artifacts/phase5b3-right-eye/7034-comparison.png)|[拡大](../artifacts/phase5b3-right-eye/7034-eye-detail.png)|[原寸](../artifacts/phase5b3-right-eye/7034-contour-overlay.png)|

比較図は原画、試作、投影重ね合わせを同じ原画座標・切出し・倍率で並べた。橙はPhase 5Aの眼外周サンプルとその間の折線、シアンは保存モデルの実際の外周、白線は観測点から対応候補区間への残差。観測点間の折線は外周の近似で、画像の連続エッジそのものではない。

## 追加したものと変更していないもの

新しいメッシュは `EyeR_OuterRing` と `EyeR_AnnularSupport` の2つ。全体は元の3装甲と合わせて5メッシュ。リングは青い静的発光色の材質を用いた。発光LED素子・内側の光源配列・電子回路・レンズ・アニメーションは実装していない。

リングの中央に見える青い面は、元からある右側面装甲である。レンズや円盤を追加したものではない。装甲に眼孔を開ける、面を押し込む、削る、ブーリアンを使う処理は一切していない。

中央・右・左装甲の頂点、面順序、法線、オブジェクト変換、モディファイアは追加前後で完全一致。既存材質も編集していない。左目、口、顎、トゲ、後頭部を追加・変更していない。元のPhase 5B-2 blend、Concept A、Phase 5A、参考原本を上書きしていない。

## 形状の判断：円形を基準にした装甲追従リング

既存装甲は眼の後方で大きく折れる。平面の真円リングをそのまま置く試算では、後端で約0.26相対単位の支持厚みが必要になった。今回、装甲を削ることはできず、大きな支持台も追加しないため、**円形の基準曲線を既存表面へ沿わせる非平面リング**を採用した。

具体的には、支持三角形F02R/S04R/F03R上の中心と仮の円面の向き・半径を少数パラメータとして求めた。その円の各角度から、元の装甲の三角形へ支持面法線方向にレイを飛ばして接触点を得る。接触点から薄い表示用オフセットを与え、外周・内周・支持部を作成した。中央装甲と右側面の実際の三角形を参照するだけで、元の頂点は動かしていない。

リングは周方向96区間、径方向8分割。径方向も表面へ再投影し、幅のある四角面が折れ目を横切って装甲へ食い込むことを抑えた。この分割は表示形状の追従用で、製造分割や固定構造の決定ではない。

この案は**厳密な平面真円ではない**。元の基準円からの最大変位は約0.1075相対単位で、特に後端が装甲の折れへ沿って曲がる。正面の縦長さと後端の折れは参考との不一致として残っている。自然な接触と円形の見え方の配分はレビュー対象であり、最終合格とは判断していない。

## 取り付け位置・向き・突出量

単位は既存試作と同じ無次元の相対単位。以下は外観の仮パラメータで、板厚・材料・実寸・製造公差ではない。

|項目|仮値・扱い|
|---|---|
|装甲上の配置中心|約(1.06929, 0.24293, -0.05505)|
|支持面|右装甲のF02R/S04R/F03R三角形、法線約(0.69778, -0.69578, 0.17027)|
|基準円の外半径／内半径|0.55592 / 0.50092|
|基準円面の仮の向き|方位約52.90°、仰角約1.80°。実際のリング面の法線は装甲の各面へ追従し、一つの平面法線では表せない|
|リングの表面／裏面|装甲接触点から支持面法線方向へ+0.045 / +0.020|
|支持部の上面／底面|同方向へ+0.022 / -0.0015。底面の微小な埋め込みは表示上の接触用|
|支持部の基準外／内半径|0.57392 / 0.49092。リング外に大きく張り出す装飾は設けていない|

接触座標・参照装甲・三角形indexはJSONの `contacts`、実際の外周頂点はCSVの `ER_OUT_000…095` に保存。Blenderの右リングの頂点index 0…95がこの外周に対応する。全て推定のモデル点であり、原画で直接測定された3D頂点ではない。

## 観測点との対応・配置方法

Phase 5Aのred-front 8点、silver 9点、7030 9点、7032 9点、7034 10点の計45個のERサンプルを使用した。画像ごとのER番号は視点依存の輪郭サンプルであり、同じ番号を同じ実物頂点へ拘束していない。

各観測点に対して、投影したリング外周の最近接区間を求め、2つの3D制御点ID・補間率・仮の円パラメータ角・3D位置・投影位置・残差を記録した。この対応は**投影曲線上の候補**で、物理的な同一頂点の確定や三角測量ではない。

中心の支持面内位置、半径、基準円面の向きを、固定した既存カメラの下でロバスト損失 `soft_l1` により調整した。画像重みは7034=3、red=1.5、silver/7030/7032=1。支持面法線からの傾きを弱く抑制した。全画像への等式拘束や、原画を変形して合わせる処理はしていない。

基準円面の方位は探索上限に近く、仰角は下限に達している。これは最適な現物角度を測定できたという意味ではなく、固定装甲・固定カメラ・異なる画像の眼形状を同時に満たせないことを示す注意点として残す。

## カメラ・画像比較条件と残る不一致

5資料のカメラはPhase 5B-1から継承したものを一切再調整していない。未校正の正投影候補で、実際の撮影角・焦点距離・遠近を確定する値ではない。方位／仰角／ロール／px倍率／原画内平行移動は[eye-placement.json](../design/phase5b3/eye-placement.json)の `cameras` に全て保存した。元の画角やAI画像間の形状差を一意に分離できない。

原画と同じ解像度で描画し、事後の個別の位置合わせやスケーリングを行っていない。比較用の共通cropと表示倍率は[comparison-layout.json](../artifacts/phase5b3-right-eye/comparison-layout.json)に記録した。正面・斜め・右側面の一覧はPhase 5B-2の標準カメラで、原画への一致画像ではない。全8視点で同じ保存形状署名を確認した。

|資料|平均／最大輪郭残差px|外観上の残る差|
|---|---:|---|
|red-front|13.89 / 25.23|基準画像より縦方向へ大きく、後端の曲がりが出る。円形の見え方と正面サイズは未一致|
|silver-side|11.03 / 17.58|上側・横幅・傾きに差。支持面の折れに従う輪郭は滑らかな円投影と異なる|
|7030|6.46 / 14.15|大きさと周縁の一部に差。資料中の反射や輪郭サンプル選択幅も含む|
|7032|5.02 / 11.69|横寄りの可視性は確認できるが、上端・後端の連続曲率は一致しない|
|7034|6.40 / 14.38|側面から見える外周は存在する。後上部の膨らみと前下側の輪郭差が残る|

残差は原画上の観測サンプルから投影曲線までの距離。対応を求めた同じ点での値であり、独立評価や物理的な形状誤差ではない。少ない点だけで曲線全体の一致を断定しない。原画自体を厳密な同一物体の多視点として扱わず、外観の合否を数値だけで決めない。

## 保護と接触の検証

[build-proof.json](../artifacts/phase5b3-right-eye/build-proof.json)に追加前後の装甲スナップショット、[render-proof.json](../artifacts/phase5b3-right-eye/render-proof.json)に再読込・投影・接触記録を保存した。

- 元の3装甲の頂点・面・法線・変換・モディファイアは完全一致。装甲だけの左右鏡像誤差、中央鏡像誤差、共有辺の隙間はすべて0。右目だけを追加したため、モデル全体の見た目が左右非対称なのは意図通り。
- red/silver/7030/7032/7034の全カメラで、元の3装甲の全頂点投影の変化は0px。カメラ行列も一致する。リングによる遮蔽や静的な発光材質の照り返しは画像に加わるが、装甲の輪郭座標を変更していない。
- リング・支持部それぞれについて、保存メッシュの実際の三角形の頂点・辺中点・重心を24,192回サンプルし、不変の装甲の三角形へレイ照合した。支持先の欠測は0。
- リング本体の装甲からの符号付き距離は支持面法線方向で+0.01402〜+0.04500。サンプルでは食い込みなし。局所法線方向成分の最小値は約+0.00910。
- 支持部の距離は-0.00960〜+0.02200。底面の設定値は-0.0015だが、三角形で折れ目を近似する箇所では最大約0.00960の埋め込みがサンプルで検出された。これをゼロ接触や製造クリアランスと表現しない。外観上の接触として記録し、残る局所交差を隠していない。
- [リング裏面と支持上面の照合](../artifacts/phase5b3-right-eye/support-contact.json)は2,400点。支持先欠測0、符号付き距離は約-0.00339〜+0.000062。薄い支持部に接触する配置であり、別の大きな台座を設けていない。
- これらは離散サンプルの外観検証であり、全体積の厳密な干渉証明、固定強度、製造用接合の検証ではない。
- [開始コミットの385追跡ファイル](../artifacts/phase5b3-right-eye/protected-baseline.json)のSHA-256を照合し、原本・Concept A・Phase 5A・5B-1・5B-2を含む既存資料が不変であることを確認した。

新blend SHA-256：`e5ab0cea4fe1db837d01269a06bbb0652e5eb9369d2b0443898cba1f058bc5cc`。

## 次の判断と停止

レビューでは、(1)装甲に沿わせる非平面リングを採るか、(2)正面での大きさ・縦長さをどう扱うか、(3)後端の折れと薄い支持部の見え方が許容できるか、を確認する必要がある。厳密な平面真円を優先する場合は、固定装甲に対する支持厚み・浮きとのトレードオフが未解決。今回、装甲を変更して解決する処理はしていない。

左目へ複製する判断や、眼孔・レンズ・内部の制作は行っていない。**ここで停止し、L-NzardとChatGPTの外観レビューを待つ。Phase 5B-4には進まない。**

GitHubでは既存PR #3のheadブランチのみを更新する。Draft解除・新PR作成・マージは行わない。今回もGitHub APIがForbiddenを返したため、Draft属性の独立再確認は未了。状態変更操作は行っていない。

## 再生成

Blender 4.3.2、既存Python/NumPy/SciPy/Pillowを使用。依存追加なし。Cycles CPU・20 samples、denoise無効。既存結果を保護するため新規出力先を使う。

```sh
blender -b --threads 4 --python-exit-code 1 --python scripts/blender/phase5b3_right_eye.py -- build outputs/phase5b3-review-new
blender -b --threads 4 --python-exit-code 1 --python scripts/blender/phase5b3_right_eye.py -- render outputs/phase5b3-review-new
blender -b --threads 4 --python-exit-code 1 --python scripts/blender/phase5b3_right_eye.py -- contact outputs/phase5b3-review-new
python scripts/references/review_phase5b3_eye.py --output-dir outputs/phase5b3-review-new
```

上記は固定した推定データから再生成する。配置計算の追試は `python scripts/references/fit_phase5b3_eye.py --output-dir outputs/phase5b3-fit-new`。追試結果は承認対象のJSONへ自動採用しない。
