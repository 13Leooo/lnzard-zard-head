# 原本登録手順

3点を登録済み。別デザインや生成画像で補完しない。

既存原本は references/ 直下の `zard-front-red.jpg`、`zard-side-silver.jpg`、`zard-reference-motion.mp4`。
アップロード済みの場所とバイト列を保持するため移動・再保存しない。検査は各資料IDに対応するこの3ファイル名も許可する。
以下は今後の追加・差し替え時の手順。

1. 元ファイルを無加工で `references/originals/` に追加する。
   推奨名は `red-front.<元の拡張子>`、`silver-side.<元の拡張子>`、`structure-video.<元の拡張子>`。
   拡張子の変更や画像の再保存・動画再圧縮をしない。
2. `sha256sum references/originals/<ファイル名>` でハッシュを取得する。
3. `manifest.json` の references 配列に登録する。例:
   `{"id":"red-front","path":"originals/red-front.png","sha256":"<64桁のSHA-256>"}`
   許可IDは red-front / silver-side / structure-video。各IDは1件。ファイル形式は元資料に従う。
4. `python3 scripts/blender/references.py --require-all` で3資料を確認する。
5. 登録PRに出典、撮影方向、公開許可、観察できない部分を記録し、L-Nzardの確認を得る。

ハッシュ更新を自動化しない。元ファイル差し替え時は旧版を保存し、理由と旧・新ハッシュをPRでレビューする。
ハッシュは登録後の変更検出用で、原本性の証明や書き換え禁止権限ではない。
切り抜き、位置合わせ、動画フレーム抽出は `references/derived/` に保存し、元ID・時刻・変換を記録する。
大きな動画はGitHubのサイズ制限を事前確認し、必要ならGit LFS等を別途合意する。
