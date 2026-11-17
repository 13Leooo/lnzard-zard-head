# 右目リング・支持部 案C — ユーザー承認済みデザイン

2026-11-17（日本時間）、ユーザーの指示によりコミット `affae0d4720c45db0a69b709ac5fc80cdbf423dd` の案Cを、**右目リング・支持部の承認済みデザインとして確定**した。

原本は [案C Blenderファイル](../artifacts/right-eye-fit-prototype-c/zard-right-eye-fit-prototype-c.blend)。`EyeR_OuterRing` と `EyeR_AnnularSupport` の頂点・面・位置・寸法・変換・評価後形状を固定する。原本は元のパスのまま保護し、上書きや再生成をしない。[承認マニフェスト](../design/approved/right-eye-fit-c.json)に原本SHA-256、各形状SHA-256、形状スナップショット、承認コミットを保存した。

承認済み顔面装甲試作03の中央V字・左右装甲と中央上端の尖りも、[既存の承認記録](face-armor-approved-design.md)に従って完全固定する。既存の顔面装甲承認ファイルは書き換えず保持した。

案Cの幾何学的な着座・リング/支持部接触の検証は [制作時の報告](right-eye-fit-prototype-c-review.md)を継承する。**実物の固定方法・強度・製造公差・実寸は未検証**。デザイン承認はこれらの検証完了を意味しない。

今回許可された次工程は、右形状を中央面X=0で反転した左リング・支持部を**別ファイル**へ追加すること。右形状の変更・再フィットは含まない。左試作の制作・検査結果は [左右目試作レビュー](bilateral-eye-fit-review.md)に記録し、左側の完成承認はユーザーレビュー待ちとする。

読み取り専用の保護検査（リポジトリ直下）:

```sh
blender -b --disable-autoexec --threads 2 --python-exit-code 1 --python scripts/blender/verify_approved_right_eye.py
blender -b --disable-autoexec --threads 2 --python-exit-code 1 --python scripts/blender/verify_approved_right_eye.py -- --candidate /absolute/path/candidate.blend
```

新しいモデルには既存の `verify_approved_face_armor.py` も適用する。OSの書込み禁止権限に依存せず、原本のバイト列と候補ファイルの保護形状を照合して変更を検出する。PR #3は変更・マージしない。
