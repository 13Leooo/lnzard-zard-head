# 口元・顎装甲 試作04の承認

2026年11月18日（日本時間）、試作04（コミット `269d6a9`）を現段階の完成デザインとしてユーザーが承認した。

[試作04のBlender原本](../artifacts/mouth-jaw-04/zard-mouth-jaw-prototype-04.blend)を次工程の形状基準とする。黒いインサート `MouthMesh02`、オレンジ口枠 `MouthFrame02`、顎装甲 `ChinArmor04` の形状と変換を固定する。[顔面と両目の7パーツの承認](head-front-complete-approved.md)を継承する。

[承認マニフェスト](../design/approved/mouth-jaw-04.json)に試作01〜04を含む承認時点の19件のBlenderファイルのSHA-256と、口元・顎3点の形状ハッシュを記録した。次工程の作業ファイルは別名で保存し、リポジトリ直下で以下の読み取り専用保護検査を実行する。

```sh
blender -b --disable-autoexec --threads 2 --python-exit-code 1 --python scripts/blender/verify_approved_mouth_jaw.py -- --candidate /absolute/path/candidate.blend
```

承認は現段階のデザインに対するもの。実寸、固定方法、製造公差は未検証。
