# Phase 5A — 参考画像の頂点・輪郭抽出（レビュー候補）

Concept Aの方向性承認を引き継ぎ、画像分析と設計データの作成だけを行った。3Dモデルを開く・変更する処理は実施していない。開始ブランチは `feature/phase3-full-head`、開始HEADは `f05e224963f926276b7c9c940105dfafde7cdf87`。開始時に同ブランチのremoteとPR #3のhead refも一致した。

- [5資料のオーバーレイ一覧](../artifacts/phase5a-reference-annotations/overview.png)
- [red-front ↔ 7034の装甲パーツ対応図](../artifacts/phase5a-reference-annotations/red-front-7034-part-map.png)
- [パーツ別・共通特徴点対応表](../artifacts/phase5a-reference-annotations/correspondence.md)
- [全パーツ対応CSV](../artifacts/phase5a-reference-annotations/part-correspondence.csv) / [特徴点対応CSV](../artifacts/phase5a-reference-annotations/correspondence.csv) / [全観測座標CSV](../artifacts/phase5a-reference-annotations/observations.csv)
- [座標・辺・画像領域のJSON](../design/phase5a/annotations.json) / [矛盾候補とConcept A差分JSON](../design/phase5a/review-findings.json)

|原本／解像度|原寸オーバーレイ|全ID付き拡大|原画パッチ・各点の根拠|
|---|---|---|---|
|red-front / 1195×1536|[画像](../artifacts/phase5a-reference-annotations/red-front-overlay.png)|[拡大](../artifacts/phase5a-reference-annotations/red-front-detail.png)|[根拠](../artifacts/phase5a-reference-annotations/red-front-evidence.png)|
|silver-side / 1528×1536|[画像](../artifacts/phase5a-reference-annotations/silver-side-overlay.png)|[拡大](../artifacts/phase5a-reference-annotations/silver-side-detail.png)|[根拠](../artifacts/phase5a-reference-annotations/silver-side-evidence.png)|
|7030 / 658×1536|[画像](../artifacts/phase5a-reference-annotations/7030-overlay.png)|[拡大](../artifacts/phase5a-reference-annotations/7030-detail.png)|[根拠](../artifacts/phase5a-reference-annotations/7030-evidence.png)|
|7032 / 658×1536|[画像](../artifacts/phase5a-reference-annotations/7032-overlay.png)|[拡大](../artifacts/phase5a-reference-annotations/7032-detail.png)|[根拠](../artifacts/phase5a-reference-annotations/7032-evidence.png)|
|7034 / 658×1536|[画像](../artifacts/phase5a-reference-annotations/7034-overlay.png)|[拡大](../artifacts/phase5a-reference-annotations/7034-detail.png)|[根拠](../artifacts/phase5a-reference-annotations/7034-evidence.png)|

## 点・線・面の意味と抽出方法

原本の実際に見える輪郭の角、装甲の明暗境界の交点、V字の可視線端、青い眼外周を手動で読み取った。自動検出は使用していない。旧CAD頂点、旧切抜きマスクの多角形、左右対称化、隠れた点の補間も使用していない。既存manifestで原本の対応とハッシュを確認し、原本から直接注釈画像を作成した。7034を側面の主要資料とするPhase 4方針を継承し、manifestは変更していない。

最終データは手動観測194点、未観測72レコード、輪郭ポリライン68本。これは画素上の注釈候補であり、3D頂点数でも設計の正確さを示す数値でもない。全点に `evidence`、原画パッチ範囲、座標信頼度、画素単位の選択幅、対応信頼度を記録した。選択幅は手動読取りの目安で、統計的な誤差保証ではない。拡大パッチは左が原画、右が同じ原画に十字を重ねたもの。

- 原点は原本左上、xは右、yは下、単位px。JSONの幅・高さ・SHA-256が参照元を特定する。
- 共通特徴IDは `F`（額・中央装甲）、`S`（側面装甲）、`M`（V口）、`J`（顎）、`TL/TR`（トゲ）。個々の観測IDは `画像名:特徴ID`。同じ特徴IDでも対応がtentativeなら同じ3D頂点と断定しない。
- `画像名:ELnn/ERnn` は眼外周の画像固有サンプル。異なる画像の同じ番号を対応頂点にしない。共通性は眼パーツ／輪郭という単位で管理する。
- `画像名:RLnA/B・RRnA/B` はトゲの見える縁の終端。取付基部の実頂点や断面ではない。根元を閉じる線は作っていない。
- `画像名:O...` は画像固有の外輪郭サンプル。物理的な角であるとは主張しない。
- 線は可視境界のアンカー間を結ぶ近似の弦。曲線は折線近似。隠れた稜線や装飾の設計線ではない。色はパーツ分類を示す。
- `regions` はパーツの部分境界と、確認できる範囲の2D領域多角形。3Dの平面・面法線・メッシュ接続を復元したものではない。後頭部や隠れた面は閉じない。
- 原寸オーバーレイは原本と同じ解像度。拡大資料はJSONの切出し範囲を2倍表示し、`u=2*(x-x0), v=2*(y-y0)` で逆変換できる。一覧と対応図は閲覧用。座標読取りには原本／JSONを使用する。

手動選択後、オーバーレイと原画パッチを照合した。7034の横方向の反射線を装甲の交点と誤認しかねないS01R、7032で支持できないF03R、暗部から分離できない5資料のJ02と赤正面のJ01L/Rを削除してnullにした。輪郭を横切る直線も画像固有の輪郭サンプルへ置換した。反射線を新たなパネルラインとして採用していない。

## red-frontと7034の対応：同じパーツと同じ頂点を区別

正面右の頬・眼外側から側面へ続く装甲を `cheek_R`、その内側の眼周囲を `eye_surround_R` として対応させた。L/Rは赤正面の画像左右。斜め・側面の近側をRとするのは暫定で、実物の装着者左右やAI画像の反転を確定していない。

|内容|red-front|7034|対応の扱い|
|---|---|---|---|
|上側の支持点|F02R (830,502)|F02R (271,468)|同じ上端特徴の候補。校正された同一3D点ではない|
|前面装甲下端|F04 (600,844)|F04 (107,696)|鼻先という意味で対応。画像上の位置は観測、3D対応は未校正|
|側面装甲|F02R→S01R→画像固有OR→M01R→F04→F03Rの可視支持領域|F02R→S02R→S03R→S04Rの後方楔|同じ頬・側面パーツ。多角形自体は同じ面とは断定しない|
|後方の尖端|S02R = null|S02R (475,570)|赤正面には対応座標を作らない|
|眼外側の中間交点|S01R (914,653)、側方シルエット候補|S01R = null、反射線を除外|共通IDがあっても未観測側を埋めない|
|眼外周|red-front:ER01…08|7034:ER01…10|同じ眼パーツのみ対応。サンプル頂点同士は対応させない|

## 対応が不確実な箇所

|ID|対象|残る問題／扱い|
|---|---|---|
|U01|正面外端と後方楔|正面では後端が見えない。側面の尖端と正面のこめかみを同じ点として結ばない|
|U02|6本のトゲ|正面の上下順と側面の前後順は暫定対応。裏側3本と根元面は補完しない|
|U03|眼|輪郭点は視点依存。silver/7030の遠眼は細く不鮮明、7032/7034の遠眼は未観測|
|U04|V字口|光る線の端と構造的な開口の角は一致するとは限らない。画素座標から口の厚みを決めない|
|U05|後頭部・暗い顎|人物・髪・蛇腹と分離不能な境界は未観測。B01は全5資料でnull|
|U06|額・鼻の稜線|明暗境界が反射か幾何稜線か確定できない。見える線の候補のみ記録|
|U07/U08|照合で棄却した点|反射線の交点、根拠のない内部点、暗い顎下端を削除。欠測を設計値にしない|

## 参考画像間の矛盾候補と視点による差

703xはAI生成であり、厳密な同一物体の三面図ではない。以下は矛盾の**候補**で、視点差を除去した確定判定ではない。未校正の画像から視点・形状を一意に分離できないため、今回カメラや奥行きを数値確定しない。

|ID|資料と特徴|視点で説明できる可能性／デザイン差の候補|今回の処理|
|---|---|---|---|
|C01|赤正面の丸い両眼、7034の傾いた大きな片眼|投影・眼の向き・眼自体の形の区別ができない|独立した可視外周を残し、円の法線や角度を逆算しない|
|C02|銀・7030・7032・7034の後方楔と赤正面の外側装甲|後方が隠れることは視点で説明可能。中間稜線の有無には面構成差もあり得る|パーツ対応を採用し、見えない後端座標は作らない|
|C03|赤の上中下トゲと7034の前後列、基部幅の違い|視点・重なり・AI形状差を分離できない|先端IDは暫定、見える根元縁は画像固有ID|
|C04|銀・7030の中央稜線、7032・7034の不明瞭な稜線|反射・遮蔽か、本当に面分割が異なるか不明|一枚の稜線を他画像へ補間しない|
|C05|V線の隙間・端点・顎の下端|発光表現・遮蔽・デザイン差の可能性|見える線端だけ観測。口開口と顎厚は未確定|
|C06|装甲後端と後頭部外装|資料不足。後端が頭全体の終端という証拠はない|後頭部の閉鎖形状は抽出不能と記録|

## Concept Aとの主要差分（モデルはそのまま）

比較には既存の[Phase 4比較画像](../artifacts/phase4-concept-a/reference-comparisons.png)と[レビュー記録](phase4-concept-review.md)を用いた。新しい3D描画・変形は行っていない。既存比較は近似視点・独立表示スケールであり、画素差や数値誤差を3D形状差と断定しない。

|ID|部位・注釈の根拠|Concept Aとの主要差／次回判断|
|---|---|---|
|D01|7034眼外周ER01…10、赤の両眼外周|Concept Aの側面眼は資料より細く小さく見え、正面は楕円投影が強い。大きさ・位置・外向き角度の配分をレビューする|
|D02|7034 F02R/S02R/S03R/S04R|資料の長く単純な楔に対し、Concept Aには広い下側ファセットと背面閉鎖の折れがある。根拠のある面分割を選ぶ必要がある|
|D03|各資料のTR1…3と画像固有の根元縁|Concept Aは高く細い針状に見え、資料の可視三角形は幅がある。断面や取付面は今回の輪郭から確定しない|
|D04|M01R/M02R/M03R、7034 J01R|Concept Aの下顎・下面は厚い仮形状。原画から支持できるのはV線と一部の外形で、顎下の厚みを裏付けられない|
|D05|F01/F02Rと画像固有Oサンプル|Concept Aの硬い多角形屋根に対し、原画外輪郭には緩やかな遷移がある。反射境界を曲率・パネル線と混同しない|
|D06|全画像B01=null|Concept Aのフルヘッド背面閉鎖は設計仮説のまま。今回のデータから後頭部頂点を生成しない|

## 検証と保護

[検証記録](../artifacts/phase5a-reference-annotations/validation.json)では、原寸画像サイズ、原本SHA-256、座標範囲、観測根拠の有無、未観測座標がnullであること、辺が観測済み点だけを参照すること、後頭部が未観測であることを確認した。52ファイルの[保護ハッシュ](../design/phase5a/protected-inputs.json)も照合した。対象は全登録参考資料、追跡済みBlenderファイル、Concept A成果物・設計パラメータ。これらは変更していない。

Concept A blendのSHA-256は `35268525ca8af98e035a99e0246a0d8034702024cb89c9515c56da3bdd63ef68` のまま。原本は画像ソフトで保存し直していない。テスト成功は注釈の外観・対応の承認を意味しない。

再生成は新規・空ディレクトリに限定する。

```sh
.venv/bin/python scripts/references/review_phase5a.py --output-dir outputs/phase5a-review-new
```

実行環境は既存 `.venv` のPillowを使用。原画パッチとオーバーレイを用いたレビューを残し、不鮮明部分は未観測として止めている。

PR #3のhead refは読取可能だが、`gh pr view 3 --json number,isDraft,headRefName,state,url` はGitHub APIのForbiddenでDraft属性の独立再確認ができなかった。既存ブランチへのpushだけでPR #3を更新し、Draft解除・新PR作成・マージの操作は行わない。

**ここでPhase 5Aを停止する。L-NzardとChatGPTのレビュー完了までPhase 5Bの3D再構築に着手しない。最終判断はL-Nzardが行う。**
