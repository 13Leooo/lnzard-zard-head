# Blender 比較基盤

検証対象: Blender 4.3.2、Python 3.12、Pillow 13.0.0。
基本テストは Python 標準ライブラリのみ。比較画像には Pillow が必要。

## セットアップ
公式配布の Blender 4.3.2 とLinux配布に必要な共有ライブラリを導入する。
`blender --version` で確認する。Blender内蔵PythonとシステムPythonは別環境。
`python3 -m venv .venv` の後、`.venv/bin/python -m pip install -r scripts/blender/requirements.txt`。
既存のクラウドチェックアウトを使用し、追加の作業ツリーは不要。

## 資料なしの確認（リポジトリ直下）
```sh
python3 -m unittest discover -s tests -v
python3 scripts/blender/references.py
```
`--require-all` を追加すると3資料を必須にする。未登録なら失敗する。

## モデル登録後の確認
モデル生成は行わない。手動で資料に合わせたカメラ・単位・照明をシーンに保存する。
```sh
blender --background --disable-autoexec /absolute/path/review.blend --python-exit-code 1 --python scripts/blender/render.py -- --output outputs/front-v001.png
.venv/bin/python scripts/blender/compare.py --reference references/originals/red-front.png --render outputs/front-v001.png --output outputs/comparison-v001.png
```
元のblendは保存しない。出力はoutputs内に限定し、既存結果を上書きしない。
JSONにカメラ等の条件を記録する。横並び比較は画像を拡縮せず、自動位置合わせ・形状一致判定はしない。
原本は無加工とし、比較前にハッシュを検証する。派生処理・比較条件・レビュー判断をPRへ記録する。
ヘッドレス検証用の一般形状はZARD HEADや代替資料として扱わない。

このクラウドのBlenderビルドではOpenImageDenoiseが利用できない。
Cyclesの検証シーンではデノイズを無効にして確認した。実シーンでも対応する設定を選び、条件変更を記録する。
