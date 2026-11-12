# 原本登録手順

基準資料3点と、追加のAI参考スクリーンショット3点を登録済み。追加画像は補助資料であり、赤い正面基準や未確定の形状を自動的に置き換えない。

既存原本は references/ 直下の `zard-front-red.jpg`、`zard-side-silver.jpg`、`zard-reference-motion.mp4`。
アップロード済みの場所とバイト列を保持するため移動・再保存しない。検査は各資料IDに対応するこの3ファイル名も許可する。
以下は今後の追加・差し替え時の手順。

1. 元ファイルを無加工で `references/originals/` に追加する。
   推奨名は `red-front.<元の拡張子>`、`silver-side.<元の拡張子>`、`structure-video.<元の拡張子>`。
   拡張子の変更や画像の再保存・動画再圧縮をしない。
2. `sha256sum references/originals/<ファイル名>` でハッシュを取得する。
3. `manifest.json` の references 配列に登録する。例:
   `{"id":"red-front","path":"originals/red-front.png","sha256":"<64桁のSHA-256>"}`
   必須IDは red-front / silver-side / structure-video。追加の任意IDは ai-red-7030 / ai-red-7032 / ai-red-7034。各IDは1件。ファイル形式は元資料に従う。任意資料も登録後はハッシュ検査の対象になる。
4. `python3 scripts/blender/references.py --require-all` で3資料を確認する。
5. 登録PRに出典、撮影方向、公開許可、観察できない部分を記録し、L-Nzardの確認を得る。

ハッシュ更新を自動化しない。元ファイル差し替え時は旧版を保存し、理由と旧・新ハッシュをPRでレビューする。
ハッシュは登録後の変更検出用で、原本性の証明や書き換え禁止権限ではない。
切り抜き、位置合わせ、動画フレーム抽出は `references/derived/` に保存し、元ID・時刻・変換を記録する。
大きな動画はGitHubのサイズ制限を事前確認し、必要ならGit LFS等を別途合意する。


## 追加AI参考画像 — 7030 / 7032 / 7034

本人提供ZIPから、次のファイルをバイト列を変えずに保存した。
基準資料3点は変更せず、manifest.jsonへ補助資料のIDとSHA-256・来歴を追加。

|原本|ID|提示方向|
|---|---|---|
|originals/7030.jpg|ai-red-7030|斜め前方|
|originals/7032.jpg|ai-red-7032|横に近い斜め方向|
|originals/7034.jpg|ai-red-7034|装着側面|

全て本人のTikTok投稿から取得したAI生成マスクのスクリーンショット（本人申告）。
実物・正投影・実測資料ではない。元画素の保存は、AI描写の立体整合性を保証しない。
CADの形状分析には derived/additional-703x/*-mask-only.png のみを用いる。
元画像は証跡・切り出し境界確認用であり、UIや人物、床、背景、影、蛇腹を形状として取り込まない。

provenance.jsonに手動ポリゴン、元画素座標、切り出し範囲、原本/派生PNG/提供ZIPのSHA-256を記録。
対象外は透明な黒画素にし、保持領域は元のRGB画素を維持する。拡縮・補間・補完なし。
不明瞭な暗部や基部は保守的に除外する。派生PNGの切り取り端はマスクの実輪郭ではない。
ポリゴン間の隙間から、トゲが浮いている・基部がないとは判断しない。

Pillow 13.0.0の既存.venvを使用。新しい空の出力先で再生成と派生ハッシュ照合ができる:

~~~sh
.venv/bin/python scripts/blender/references.py --require-all
.venv/bin/python scripts/references/crop_additional.py --output-dir outputs/additional-703x-review
~~~

分析と未確定事項は docs/additional-reference-703x-review.md。
登録は資料の採用・形状変更・製造承認を意味しない。
