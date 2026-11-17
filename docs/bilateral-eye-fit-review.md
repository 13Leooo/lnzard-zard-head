# 左右目リング・支持部の試作 — 右は承認済み、左はレビュー待ち

> 2026-11-17: 左右目リング・支持部にユーザーの正式な完成承認が出た。現在の状態は [統合承認記録](head-front-complete-approved.md) を正とする。以下の「左はレビュー待ち」は制作当時の履歴。形状・原本は変更していない。

基点: `feature/face-armor-prototype-v2` / `affae0d4720c45db0a69b709ac5fc80cdbf423dd`。ユーザーの指示に従い、右の案Cを承認記録へ固定した後、その鏡像となる左目を**別の [左右目試作Blenderファイル](../artifacts/bilateral-eye-fit/zard-bilateral-eye-fit.blend)** に追加した。

**中央V字・左右顔面装甲・中央上端の尖りと、承認済み右目リング/支持部は変更していない。** 新規オブジェクトは `EyeL_OuterRing` と `EyeL_AnnularSupport` の2点のみ。既存の試作03・案C原本・過去の承認記録を上書きしていない。PR #3の変更・マージは行わない。

## STEP 1 — 右目の承認・保護

[右目承認記録](right-eye-approved-design.md)と [形状マニフェスト](../design/approved/right-eye-fit-c.json)に、案C原本のSHA-256、右リング/支持部のメッシュ・変換・評価後形状のハッシュ、承認コミットを保存した。

新しい左右目ファイルにも `verify_approved_right_eye.py` と既存の `verify_approved_face_armor.py` を適用し、両検査に合格。右の原本と候補内の右形状が一致し、装甲も承認基準と一致している。実物の固定方法・強度・製造公差・実寸は未検証として明記した。左は今回作成した試作であり、今回の右承認を左の完成承認と取り違えない。

## STEP 2 — 厳密な鏡像制作

世界座標の中央対称面 **X=0** を使用。右の各頂点 `(x,y,z)` を `(-x,y,z)` とし、各面の頂点順を反転して左の外向き法線を維持した。右側を再生成・移動・再フィットしていない。左もその後の独立変形は行っていない。

|検査|結果|
|---|---|
|リングの対応頂点|左右各1,860点、鏡像位置誤差 **0**|
|支持部の対応頂点|左右各1,890点、鏡像位置誤差 **0**|
|面の対応|全ポリゴンで頂点順が厳密に逆順|
|装甲の対称性|左右側装甲の鏡像誤差0、中央装甲は面集合も鏡像不変|
|リングの正面投影の鏡像差|最大約 **0.00002980 px**（1000×1000）|
|支持部の正面投影の鏡像差|最大約 **0.00002980 px**|
|左右の別組立間の交差|リング/支持部の左右4組すべて0|

全点・全ポリゴンが等距離の鏡像なので、直径・厚み・位置・角度も対応する。以下は相対単位による具体値。

|基準寸法・姿勢|右|左|
|---|---:|---:|
|リングの面内外径範囲 u / v|1.10151649 / 1.10097058|同一|
|リングの支持法線方向厚み|0.02499992〜0.02500005|同一|
|支持部の面内範囲 u / v|1.13718193 / 1.13661834|同一|
|支持部の支持法線方向厚み|0.01999993〜0.02000007|同一|
|基準支持法線の方位角|+45.08243°|−45.08243°|
|基準支持法線の仰角|+9.80352°|+9.80352°|

リングは案Cと同じ非平面形状であり、上記のu/v寸法は支持法線に直交する足場の範囲。完全な平面円や単一のリング面法線を仮定した実寸の直径ではない。左右リングの頂点重心は `(±1.10162003, 0.22969283, −0.05364705)`。世界座標の外接寸法も左右同一。

頂点・面の幾何は厳密鏡像だが、Blenderが頂点順から再計算するポリゴン法線にはベクトル差で最大約1.31e−5の丸め差がある。投影差も浮動小数点演算による。これらを隠して「計算結果も全てビット単位一致」とはしていない。形状の左右合わせのために承認済み右側を変更していない。

## 両側の干渉・着座・接触検査

**新しい保存ファイルを再読込し、右と左それぞれで検査**した。左の検査方向・UV基準も右の厳密な鏡像。数値精度の判定境界は案Cと同じ **3e−6相対単位**で、製造公差ではない。

|検査|右|左|
|---|---:|---:|
|リング/装甲 最小符号距離|+0.01999903|+0.01999927|
|リング/装甲 表面三角形交差組|0|0|
|支持底面/装甲の着座距離範囲|−7.153e−7〜+7.153e−7|−9.537e−7〜+7.153e−7|
|リング底/支持上面の接触距離範囲|−9.537e−7〜+4.769e−7|同範囲|
|リング底の支持上面被覆率|0.999999999951 ≈100%|0.999999999966 ≈100%|
|連続接触面全域の隙間・食い込み範囲|−1.592e−7〜+1.716e−7|−1.592e−7〜+1.727e−7|
|欠落レイ|0|0|
|3e−6を超える食い込み・接触隙間|検出0|検出0|

片側ごとに支持底面11,788サンプル、リング底面11,592サンプルで検査。全表面でも、リング26,040点、支持部26,460点を装甲へ投射した。点検査に加え、支持底面が対応する固定装甲面内にあることと、面全体の平面高さ差を確認した。左の装甲が右の厳密鏡像であることも、座標と面の対応から確認した。

リング底/支持上面については実三角形同士のUV重なりを分割し、面積被覆と、各重なり領域の一次関数の隙間極値を検証した。投影接触面積は左右それぞれ約0.1790339274相対単位²。単に部品を浮かせて交差を0にした結果ではない。

### 意図した接触と生の交差数

支持部は装甲に、リング底は支持上面に接するため、共面接触と接触縁もBVHの交差判定に現れる。

|生の表面接触・交差組数|右|左|
|---|---:|---:|
|支持部/装甲|1,046|904|
|リング/支持部|2,848|2,873|

左右の数字の違いは、鏡像時の頂点順反転による内部三角形分割・共面の浮動小数点判定の違いを含む。生の組数だけを対称性や侵入量の判定に使っていない。厳密な鏡像形状、正負の距離、面全体の被覆・高さ差で評価し、上記の微小残差を記録した。

4つの眼部品は境界辺・非多様体辺0、Euler特性0、正の体積を持つ閉じた環状メッシュ。接触は数値精度内で成立したという判定であり、数学的な残差ゼロや物理的な締結完了を意味しない。材料強度・固定方法・製造公差は引き続き未検証。

## 画像と正面バランス

- [正面・左右側面・左右斜めの5方向画像](../artifacts/bilateral-eye-fit/five-view-review.png)
- 個別PNG: [正面](../artifacts/bilateral-eye-fit/front.png) / [左側面](../artifacts/bilateral-eye-fit/left.png) / [右側面](../artifacts/bilateral-eye-fit/right.png) / [左斜め](../artifacts/bilateral-eye-fit/oblique-left.png) / [右斜め](../artifacts/bilateral-eye-fit/oblique-right.png)
- [正面の寸法・中央線確認](../artifacts/bilateral-eye-fit/front-balance.png)
- [右目のみの承認モデルとの正面比較](../artifacts/bilateral-eye-fit/front-before-after.png)

全て実メッシュのレンダリング。既存の対称なカメラ・照明と材質を継承し、各1000×1000、Cycles CPU、32 samples、denoise off。比較ボードのみ表示用縮小あり。画像を反転して左側に貼り付けたものではない。正面の両リングは投影幅・高さ・中央からの距離が数値精度内で一致する。照明とレンダリングノイズの差を幾何学的な非対称とは扱わない。

## 保護結果・再現

- [数値検証レポート](../artifacts/bilateral-eye-fit/validation.json)
- [承認形状保護検査結果](../artifacts/bilateral-eye-fit/approval-protection.json)
- [基点ファイル保護一覧](../artifacts/bilateral-eye-fit/protected-baseline.json)

基点の594ファイルのうち、承認済み右目の固定条件を追加するために `AGENTS.md` だけを意図的に更新した。残る**593ファイルはGitオブジェクトとバイト単位で一致**。試作03・案C原本・既存の承認記録はこの不変対象に含まれる。新しい左右目ファイルでも装甲保護検査・右目保護検査に合格した。新しい保護検査が未承認の旧右目形状を拒否することも確認した。

別の出力先で再制作し、形状と5方向の描画像素が一致することを確認した。リポジトリ直下で再現する場合は未使用の出力先を指定する。

```sh
export BLENDER_USER_CONFIG=/workspace/.cache/lnzard-blender/config
export XDG_CACHE_HOME=/workspace/.cache/lnzard-blender/cache
blender -b --disable-autoexec --threads 2 --python-exit-code 1 --python scripts/blender/build_bilateral_eye_fit.py -- --output-dir outputs/bilateral-eye-fit-repro
blender -b --disable-autoexec --threads 2 --python-exit-code 1 --python scripts/blender/verify_bilateral_eye_fit.py
blender -b --disable-autoexec --threads 2 --python-exit-code 1 --python scripts/blender/verify_approved_face_armor.py -- --candidate /workspace/lnzard-zard-head/artifacts/bilateral-eye-fit/zard-bilateral-eye-fit.blend
blender -b --disable-autoexec --threads 2 --python-exit-code 1 --python scripts/blender/verify_approved_right_eye.py -- --candidate /workspace/lnzard-zard-head/artifacts/bilateral-eye-fit/zard-bilateral-eye-fit.blend
python3 scripts/references/review_bilateral_eye_fit.py
```

右目の承認状態と、今回の左目試作のレビュー待ちを区別する。PR #3の変更・マージはせず、完成後は**ユーザーレビュー待ちで停止**する。
