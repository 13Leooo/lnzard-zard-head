# 顔面装甲・左右目 — ユーザー承認済み完成デザイン

2026-11-17（日本時間）、左右目リング・支持部について正式なデザイン完成承認を受けた。左目も承認済みとし、既承認の顔面装甲・右目と合わせて**全7パーツを形状固定**する。本書が現在の統合承認状態であり、過去の制作レビューや右目承認記録にある「左目レビュー待ち」は当時の履歴として保持する。

## 今後の制作基準

**基準モデル:** [zard-bilateral-eye-fit.blend](../artifacts/bilateral-eye-fit/zard-bilateral-eye-fit.blend)

形状の基点は `8d140e00694efc405356c96f945facb591a6d896`。この既存ファイルを再保存・上書きせず、そのバイト列を固定して今後の基準とする。別名の「完成版」を再生成することによる形状差や原本の取り違えを避けるため、新しいBlenderファイルやパーツは今回作っていない。

固定対象:

- `CentralArmor` — 中央V字、幅、輪郭、面構成、下端および中央上端の尖りを含む。
- `RightWedgeArmor` / `LeftWedgeArmor` — 左右顔面側装甲。
- `EyeR_OuterRing` / `EyeR_AnnularSupport` — 承認済み右目リング・支持部。
- `EyeL_OuterRing` / `EyeL_AnnularSupport` — 今回完成承認された左目リング・支持部。

全対象の形状・位置・寸法・変換・評価後形状を無断変更しない。中央上端の尖りは意図したデザインとして保護し、削除・平坦化・丸めを行わない。今後、新たな制作が指示された場合も新しい作業ファイルを使い、保護対象の変更が必要ならユーザーの明示的な変更指示を得る。

## 統合ハッシュと既存承認の継承

[統合承認マニフェスト](../design/approved/head-front-complete.json)に、全7パーツの形状SHA-256、頂点数・面数、基準ファイルSHA-256、承認元コミット、旧承認への参照を保存した。

ハッシュの対象は、頂点・面、ワールド変換、モディファイアの名前/種類、評価後のワールド頂点・面。位置・寸法や実際の評価形状の変化も検出する。装甲3点と右目2点のハッシュは旧承認マニフェストの値と一致することを照合してから統合した。左目だけを新たな完成承認対象として加え、右や装甲を再設計・再承認で置き換えていない。

以下はバイト列を保護する原本・既存承認記録で、今回も変更していない。

- [顔面装甲試作03原本](../artifacts/face-armor-prototype-v3/zard-face-armor-prototype-03.blend)
- [右目案C原本](../artifacts/right-eye-fit-prototype-c/zard-right-eye-fit-prototype-c.blend)
- [左右目の基準原本](../artifacts/bilateral-eye-fit/zard-bilateral-eye-fit.blend)
- [顔面装甲承認](face-armor-approved-design.md) / [装甲マニフェスト](../design/approved/face-armor-prototype-03.json)
- [右目承認](right-eye-approved-design.md) / [右目マニフェスト](../design/approved/right-eye-fit-c.json)

## 保護検査

[統合検査スクリプト](../scripts/blender/verify_approved_head_front.py)は読み取り専用で、3つの原本、既存承認4ファイル、全7パーツの形状を検査する。旧承認と統合ハッシュが一致することも毎回確認する。

リポジトリ直下で実行:

```sh
blender -b --disable-autoexec --threads 2 --python-exit-code 1 --python scripts/blender/verify_approved_head_front.py
```

将来の制作ファイルを検査する場合:

```sh
blender -b --disable-autoexec --threads 2 --python-exit-code 1 --python scripts/blender/verify_approved_head_front.py -- --candidate /absolute/path/new-work.blend
```

現在の基準モデルについて統合検査に合格。旧装甲・右目の個別検査にも合格し、左目を含まない旧片目モデルが統合検査で拒否されることも確認した。[検査結果](../artifacts/approved-front-protection/validation.json) / [原本保持・検査補足](../artifacts/approved-front-protection/preservation.json)。OSの書込み禁止権限ではなく、ハッシュと評価形状で変更を検出する保護である。

## 承認範囲と未検証事項

今回の承認は**デザイン完成承認**。既存の [左右接触・対称性検査](bilateral-eye-fit-review.md)の結果は保持するが、今回メッシュを再生成したり、適合形状を修正したりしていない。

**実物の固定方法・強度・製造公差・実寸は未検証。** デザインの固定と、実物の製造・締結・安全性の確認を混同しない。新規パーツや固定機構は今回制作していない。

作業ブランチは `feature/face-armor-prototype-v2`。PR #3の変更・マージは行わず、承認記録と保護検査の保存・commit・push後に停止する。
