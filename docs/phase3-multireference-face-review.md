# Phase 3 — Multi-Reference Face Reconstruction（レビュー待ち）

開始基準: 3dd6ab22df09b6799f57ebece65bd29ee47f5a7b。
丸い外装をそのまま保ち、額・鼻・頬・顎の奥行きと、装甲に埋め込む眼部の関係を新しい試作シーンで再構築した。
前回の境界均しやトゲ根元処理の再実行ではない。外観の最終判断はL-Nzardに委ね、ChatGPTとのレビュー待ちで停止する。

## 成果物

- [6領域の複数資料比較・差分分析（Step A）](phase3-multireference-analysis.md)
- [試作Blender](../artifacts/phase3-multireference-face/zard-multireference-face-trial.blend)
- [正面比較](../artifacts/phase3-multireference-face/before-after-front.png) / [斜め比較](../artifacts/phase3-multireference-face/before-after-oblique.png) / [真横比較](../artifacts/phase3-multireference-face/before-after-side.png)
- [全7方向](../artifacts/phase3-multireference-face/after-overview.png) / [全方向比較](../artifacts/phase3-multireference-face/before-after-overview.png)
- [眼](../artifacts/phase3-multireference-face/eye-closeup.png) / [鼻筋](../artifacts/phase3-multireference-face/nose-closeup.png) / [頬](../artifacts/phase3-multireference-face/cheek-closeup.png) / [顎](../artifacts/phase3-multireference-face/jaw-closeup.png) / [トゲ](../artifacts/phase3-multireference-face/spike-closeup.png)の拡大比較
- [根拠画像一覧](../artifacts/phase3-multireference-face/reference-evidence.png)
- [頂点差分](../artifacts/phase3-multireference-face/geometry-diff.json) / [生成記録](../artifacts/phase3-multireference-face/build-report.json) / [幾何検証](../artifacts/phase3-multireference-face/validation.json)

## お面に見える原因と幾何変更

旧モデルは上端中央・眉中央・頬中央が同じ深度0.065に集まり、眼は穴のない浅い頬の前に載っていた。
今回は顔面全体の前後関係を変更した。前方は深度正（Blender Y負）。
数値はすべて未校正の旧単位で、実寸・板厚・製造用寸法ではない。

|根拠画像で読み取った特徴|今回の幾何変更|実装／確認画像|
|---|---|---|
|赤正面の中心稜線、銀斜め・7030/7032の長い額斜面|上端・眉・頬中央・鼻先を別深度にする。広い額2面は側辺深度を計算して平面性を保ち、余計な対角の折れを防ぐ|Recon_ForeheadUpper/Lower、Recon_Nose。斜め・真横比較|
|銀斜め・7030の装甲縁の内側に収まる円形眼|頬に96点の実眼孔と眼窩壁を作る。眼前端を装甲縁より0.018奥へ配置。閉じた頬＋前貼りハウジングを置換|Recon_CheekSocket、Recon_EyeWell、既存眼部の深度変更。眼拡大|
|赤正面の中央尖端、銀斜め・7032の前へ出た鼻筋|鼻先0.115→0.245。尖端X/Zと左右斜面を保護|Recon_Nose頂点2、中心稜線。鼻拡大|
|銀斜め・7030/7032/7034の眼後方へ続く広い頬面|眼孔周囲を再三角形化し、頬だけスムーズ表示。顔面外周から固定外装49点まで側頭への返し面を追加|Recon_CheekSocket、Recon_TempleAndJawReturn。頬・側面・上面|
|赤正面のV字口、銀斜め・7030/7032の口下に回る顎|V字X/Zを保ち、口中心・V先端・顎外側に異なる深度。枠・網・裏面は共有の区分線形深度場で追従|Recon_MouthSeam、Recon_Jaw、MouthFrame/Lattice/DarkBackingコピー。顎拡大|
|全資料で片側3本、断面は不一致|トゲ6本の頂点・面・位置・表示材は保持。円錐化・突出量変更は保留し、新しい側頭面との接触だけ検査|既存Spike_*コピー、トゲ拡大と接触候補|

赤正面はX/Z配置とデザインの基準で、奥行きの唯一の基準ではない。
銀斜めは校正された真横図ではなく、703xはAI生成の補助資料。奥行き値を画像から測定したとはしない。
内周発光色、顎長、側面後端、トゲ断面の矛盾はStep Aに記録し、色変更・尖った後頭・円錐トゲを採用していない。

## 変更した頂点と仮深度

左側を記載。右側はX反転の完全鏡像。旧/new XYZと添字はgeometry-diff.jsonへ保存。
頬の添字変更と眼孔の96点はbuild-report.jsonのnew_landmark_geometry.CheekSocketへ記録した。

|新メッシュ／頂点|ランドマーク|旧深度|新深度|
|---|---|---|---|
|ForeheadUpper / 0|top_left|0|0.070|
|ForeheadUpper / 1|top_center|0.065|0.125|
|ForeheadUpper / 2|brow_center|0.065|0.190|
|ForeheadUpper / 3|brow_left|0.025|0.160709…（平面条件から算出）|
|ForeheadLower / 2|cheek_center|0.065|0.195|
|ForeheadLower / 3|cheek_left|0.025|0.176903…（平面条件から算出）|
|Nose / 2|nose|0.115|0.245|
|MouthSeam / 0,1,2|mouth_left / mouth_center / jaw_left|0 / 0.065 / 0.020|0.090 / 0.175 / 0.085|
|Jaw / 0,1,2,3|jaw_left / v_tip / chin_left / lower_left|0.024 / 0.094 / 0.004 / 0.004|0.085 / 0.205 / 0.100 / 0.060|
|CheekSocket / temple_left対応点|temple_left|0.004|0.110|
|EyeOuterRing / 前面96点|眼のX/Zは固定|0.055|0.137|
|EyeDarkDish / 前面96点|暗い眼底|0.042|0.120|
|EyeInnerSegment / 前面|既存12分節／側|0.052|0.134|
|EyeWell / 前後96点ずつ|新規眼窩壁|対応なし|開口0.155→奥0.110|

旧頬・顎の0.004仮スキンオフセットは面ごとに異なるため、旧深度は対応する実メッシュから照合。
鼻と額の意図した稜線を残し、眼孔周囲の頬のみスムーズ表示にした。表示の平滑化と実深度変更は別の処理。
眼孔は前面装甲の開口であり、人体の眼位置や視界を設計したものではない。

## 保護と比較条件

入力: artifacts/phase3-surface-refinement/zard-surface-refined.blend。
原本・既存派生・旧モデル・旧画像・旧設計JSONは変更していない。
新Blender内に旧5シーンを保ち、Reconstruction_BeforeとMultiReference_Face_Trialを追加。
旧顔面のコピーも消去せず、新シーンの置換対象だけ非表示にした。

新旧は同じ正投影カメラ、光源、露出、倍率、Cycles CPU / 32 samples / デノイズ無効。
正面1195×1536、その他960×960。left/rightはカメラX負側/正側。
Beforeは基準モデルの検証済みafter画像を再利用し、入力blendと各PNGを既存ハッシュ一覧に照合。
再利用元とSHAは生成記録に保存。両シーンの形状・カメラ・光源も再読込で照合した。
拡大は新旧両方を含む共通切出し。detail-bounds.jsonとreview-layout.jsonに条件を保存した。

## 検証と外観の評価

Blender 4.3.2 / Python 3.12.14 / Pillow 13.0.0。
既存29件＋今回4件、計33件成功。失敗0、スキップ0。
追加テストは新しい深度差とX/Z保護、眼の前後関係、口の共有深度場、額の平面性に限定。
登録資料6点のハッシュ、保存、別プロセス再読込も成功。

|検証|結果|
|---|---|
|旧5シーン|形状・保存変換・表示材・可視状態・カメラ・主要描画設定が入力と一致|
|丸い外装|頂点・面・表示材・変換が完全一致。頭頂・後頭の再設計なし|
|トゲ|6本すべて同一の頂点・面・保存変換・表示材|
|左右対称性|可視形状4534点、最大鏡像距離0。面接続も鏡像一致|
|負例|片側0.001相当のずれを検出。許容値1e-7|
|顔面のX/Z|額・鼻・頬・口脇・顎の実保存ランドマークで最大誤差0|
|眼・口の既存頂点X/Z|最大誤差0。奥行きだけ変更|
|頬の眼孔|左右の眼中心レイは通過。旧頬の負例では命中|
|眼の埋込み|装甲縁0.155、外輪前端約0.137、差約0.018|
|返し面と既存外装|前縁49点の最大距離0|
|比較カメラ|新旧7ペアが一致|
|正面輪郭マスクの変更|0.199%（合併面積比）。参考原本への一致率ではない|
|真横輪郭マスクの変更|18.773%。顔面前進の意図した変化。丸い外装の変更ではない|
|背面輪郭マスクの変更|0.255%。外装メッシュ自体は厳密同一|

新顔面パーツ対外装本体のBVH表面交差候補は未検出。返し面終端の位置一致は別途確認。
既存トゲ対外装の候補は引継ぎ、新返し面対トゲは上段左右各12ペア、中段左右各10ペア。
意図した根元接触を含む候補で、体積交差量や製造合否ではない。
方向別PNGの画素差も保存し、斜め・真横・上面への深度変更の反映を確認した。


目視では斜め・真横で額から鼻へ長い傾斜面が現れ、旧モデルより前に出た顔面と顎が確認できる。
眼拡大では装甲縁と眼窩の影が現れ、表面へ載せた旧ハウジングとの違いが見える。
正面の円形眼・V字口・中央三角・トゲ配置は保持。テスト成功を外観の合格判定とはしていない。

## 未解決事項・レビュー対象

1. 鼻0.245、口中央0.175、V先端0.205の突出量。画像から一意に復元した値ではなく比較用の仮説。
2. 眼の埋込み0.018と上側の影。真横から眼が見えにくいのは装甲が前へ回った結果。取付角や見せ方は次の候補で、正面円形を変える調整は未採用。
3. 側頭返しは既存外装へ位置連続だが、接線連続・溶接は未実施。上面の額の棚状面と真横の頬の硬い切替はレビュー対象。外装全体を削って合わせていない。
4. 新返し面と上段・中段トゲに接触・交差候補がある。根元が側面へ重なる表示として記録し、体積干渉解消や製造接合の成立とはしない。大きな正面輪郭変更やトゲ移動は保留。
5. 前回の下段トゲ対外装の局所交差は引継ぎ。両方の形状が完全同一なので無目的にやり直していない。下段対新顔面の新規交差候補は未検出だが、連続的な全領域無干渉の保証ではない。
6. 首側開口、未実測頭部ガイドと後頭部の位置関係は引継ぎ。実寸・装着性・視界・通気・強度・重量は未検証。板厚・材料・製造分割・固定機構・LED・電子回路は決めていない。

## 再生成

既存の隔離チェックアウトを使用し、追加worktreeは不要。空の新しいoutputs/配下へ出力する。

~~~sh
cd /workspace/lnzard-zard-head
export XDG_CONFIG_HOME="$PWD/.blender-cache/config"
export XDG_CACHE_HOME="$PWD/.blender-cache/cache"
mkdir -p "$XDG_CONFIG_HOME" "$XDG_CACHE_HOME"
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/blender/references.py --require-all
blender --background --disable-autoexec --threads 4 --python-exit-code 1 --python scripts/blender/build_multireference_face.py -- --output-dir outputs/multireference-new
blender --background --disable-autoexec outputs/multireference-new/zard-multireference-face-trial.blend --threads 4 --python-exit-code 1 --python scripts/blender/check_multireference_face.py
.venv/bin/python scripts/blender/review_multireference_face.py --output-dir outputs/multireference-new
~~~

--skip-renderは幾何調査用で画像検証を代替しない。
PR #3の既存ブランチのみ更新し、Ready for Review変更・mainへのマージ・新PR作成はしない。
Draft属性の独立確認はGitHub API制限で未了。ユーザーが指定したDraft PRとして扱い、状態変更操作は行っていない。
