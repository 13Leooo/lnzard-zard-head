# Phase 3 — 表面造形改良レビュー

基準: `bd19b645fb9959b121ba08970685f2b592988df6` / `feature/phase3-full-head` / Draft PR #3。
丸いヘルメットの全体案を維持し、顔面境界とトゲ基部を局所的に改良した。
L-NzardとChatGPTの外観レビュー待ちで停止する。製造用CADには進まない。

- [改良モデル](../artifacts/phase3-surface-refinement/zard-surface-refined.blend)
- [全7方向](../artifacts/phase3-surface-refinement/after-overview.png)
- [全方向Before/After](../artifacts/phase3-surface-refinement/before-after-overview.png)
- [原解像度の正面比較](../artifacts/phase3-surface-refinement/before-after-front.png)
- [トゲ拡大](../artifacts/phase3-surface-refinement/spike-closeup.png)
- [頬拡大](../artifacts/phase3-surface-refinement/cheek-closeup.png)
- [額・こめかみ・境界拡大](../artifacts/phase3-surface-refinement/boundary-closeup.png)
- [幾何検証](../artifacts/phase3-surface-refinement/validation.json) / [描画輪郭の比較](../artifacts/phase3-surface-refinement/render-validation.json)

## 変更と保護範囲

入力は `artifacts/integrated-helmet-trial/zard-integrated-helmet-trial.blend`。
入力モデル、既存成果物、原本、旧設計JSONを上書きしていない。
新モデルに旧3シーンを保持し、比較用の `Surface_Before` と改良用の `Surface_After` を追加した。
保存後、別プロセスで入力モデルを開いて旧シーンと比較した。

|箇所|今回の変更|維持したもの|
|---|---|---|
|顔面と外装の境界|頬・顎の仮プリズムの裏面・側壁を除き、前縁と外装の重複を整理|正面側の全頂点位置、外周、口・眼の配置|
|額・こめかみ・頬から側面|外装の前から2〜4列目だけを上限0.001旧単位で均し、面分割を左右鏡像に統一|前縁49点、その他の外装頂点、額の意図した稜線、丸い頭頂・後頭の外周|
|上段トゲ|埋まる旧背面の1頂点を廃し、実外装面上の3点へ接続する開いた基部へ変更|先端・正面三角の全3頂点と正面の面|
|中段・下段トゲ|外装に届く根元面を追加し、浮きを埋める|先端、正面輪郭、本数と配置|

眼、V字口、鼻・額の稜線、表示材、光源を変更していない。人物・蛇腹・装飾は追加していない。
頬・顎は左側の既存前面の三角形分割を使用し、右側を厳密な鏡像として生成した。
非平面の多角形は左右で自動分割の対角線が異なる場合があるため、頂点だけでなく描画面も揃えた。
外装も鏡像の三角形分割に変更している。頭頂・後頭の元頂点は固定だが、非平面四角形の対角線による微小な面・陰影差はあり得る。

前面の厚い側壁は除去したため、新パネルは厚みゼロの外観面。板厚や接合を決めたものではない。
トゲ基部も外観の開いた面であり、部品強度・固定方法を表していない。

## 比較条件

正面、左側面、右側面、右斜め、左斜め、背面、上面の7方向。
left/rightはカメラのX負側/正側。Beforeは今回の丸い外装の基準モデルであり、古い箱型外装ではない。
各ペアは同一の正投影カメラ、光源、材質、描画設定を使用した。
正面1195×1536、その他960×960、Cycles CPU / 32 samples / デノイズ無効。
原解像度PNGはすべて保存。一覧・拡大画像は同一の切出し範囲と倍率で組み、切出し条件を `review-layout.json` に記録した。
色や照明の見え方を写真への一致率とは解釈しない。

## 検証結果

Blender 4.3.2 / Python 3.12.14 / Pillow 13.0.0。
既存26件＋今回3件の単体テスト、計29件成功。失敗0、スキップ0。
3必須原本と登録済み追加資料のハッシュ検査も成功。
生成・保存・別プロセスでの再読込と7方向ペアのカメラ一致を確認した。

|項目|結果|
|---|---|
|保護した旧シーン|Before_Phase3 / After_Face3D / Integrated_Helmet_Trial。オブジェクトの頂点・面・保存変換・表示材・非表示状態を入力と照合|
|改良シーン内の無変更オブジェクト|93個。眼・口・光源・ガイドなどを照合|
|顔面側の保護|頬・顎の全前面頂点、トゲ先端と正面三角形、外装前縁49点が入力と一致|
|外装頂点の最大変位|0.001000011旧単位。0.001上限に対する差はfloat32丸め。前縁と5列目以降は移動なし|
|可視形状の左右鏡像|世界座標4111点、最大距離0.0。面接続も鏡像一致|
|対称検査の負例|片側0.001旧単位相当のずれを検出。許容値1e-7|
|全トゲの新基部頂点と実外装面の距離|最大2.98e-08旧単位。許容値1e-6|
|Before/Afterのカメラ一致|7組成功|
|正面輪郭マスクの変更割合|0.310%（2画像の合併面積に対する差分）|
|全方向の輪郭マスク変更割合|最大0.814%。写真への形状一致率ではない|

干渉確認にはBVH表面交差候補と、各三角形45サンプルの正面方向レイ照合を使った。
正面側から見た最初の外装面より後ろにあるサンプルの深度差を記録し、かすめる面（法線Yの絶対値0.05以下）は除外した。
外装が開いたサーフェスなので、縁の法線を空の顔面領域へ外挿した内外判定は用いない。
これは方向を限定したサンプル検査で、連続的な体積干渉検証ではない。

|箇所|Beforeの最大サンプル深度差（左/右）|After（左/右）|解釈|
|---|---|---|---|
|頬|0.0290001 / 0.0290001|6.75209e-08 / 6.75209e-08|旧側壁の重なりを除去|
|顎|0.0290001 / 0.0290001|6.75209e-08 / 6.75209e-08|旧側壁の重なりを除去|
|上段トゲ|0.00311401 / 0.00366297|7.25668e-05 / 7.25668e-05|入り込みを減らした。微小な継ぎ目候補は残る|
|中段トゲ|0 / 0|9.31323e-08 / 9.31323e-08|旧基部の浮きを埋めた|
|下段トゲ|0 / 0|0.00307912 / 0.00307918|浮きを埋めた代わりに局所的な継ぎ目交差候補が発生。未解決としてレビュー|

数値はすべて旧Blender単位。mm換算や製造合否には使わない。BVHの接触候補数は意図した継ぎ目接触も数えるため、候補数のゼロを目標や合格条件にはしていない。


## 未解決事項とレビュー対象

1. 額から頭頂、頬からこめかみへの切替は、硬い顔面と丸い外装の稜線を残している。接線連続や頂点溶接はしていない。さらに丸める案は顔面デザインへの影響が大きいため、候補として保留。
2. トゲ基部の3点は外装面へ一致するが、直線の継ぎ目と曲面の間に局所的な接触・交差候補が残る。特に下段の根元は拡大画像で判断する。面全体の交差ゼロや一体ソリッド化を達成したとはしない。
3. 基部の幅や盛り上がりを大きく変える案、トゲの断面を円錐に変える案、頬の輪郭を移す案は未採用。赤い正面デザインと既存の丸いシルエットの保護を優先した。
4. 首側開口・下面縁の小さな角、未実測の頭部ガイドと後頭部の位置関係は基準案から継続。ガイドを縮めたり動かして適合扱いにしていない。
5. 実寸、装着性、視界、通気、強度、重量、板厚、製造分割、材料、固定方法は未確定。旧単位の数値は相対的な外観パラメータで、製造用mm値へ確定しない。

## 再生成

既存チェックアウトを利用し、既存成果物を上書きしない。新しい空の `outputs/` 配下で実行する。

```sh
cd /workspace/lnzard-zard-head
export XDG_CONFIG_HOME="$PWD/.blender-cache/config"
export XDG_CACHE_HOME="$PWD/.blender-cache/cache"
mkdir -p "$XDG_CONFIG_HOME" "$XDG_CACHE_HOME"
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/blender/references.py --require-all
blender --background --disable-autoexec --threads 4 --python-exit-code 1 --python scripts/blender/build_surface_refinement.py -- --output-dir outputs/surface-review-new
blender --background --disable-autoexec outputs/surface-review-new/zard-surface-refined.blend --threads 4 --python-exit-code 1 --python scripts/blender/check_surface_refinement.py
.venv/bin/python scripts/blender/review_surface_refinement.py --output-dir outputs/surface-review-new
```

`--skip-render` は幾何を調査するためのオプション。全方向画像の検証を代替しない。
本成果物のハッシュは `artifact-hashes.json` に保存。元の基準モデルのSHAも記録した。
PR #3だけを更新し、mainへマージしない。レビュー後の次工程は別途決める。
