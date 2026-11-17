# L-Nzard ZARD HEAD
DJアーティスト L-Nzard のオリジナルヘッドギア設計・製造プロジェクト。

**顔面装甲・左右目リング/支持部は、全7パーツがユーザー承認済み完成デザイン。** [統合承認・制作基準・保護検査](docs/head-front-complete-approved.md)。中央上端の尖りを含め、形状・位置・寸法を無断変更しない。実物の固定方法・強度・製造公差は未検証。

Phase 1 は仕様、原本管理、3D復元・比較の基盤構築です。完成モデルは含みません。

- [正式仕様](docs/design-spec.md)
- [参考資料と未確定事項](docs/reference-analysis.md)
- [採寸](docs/measurements.md)
- [製造](docs/manufacturing.md)
- [LED](docs/electronics.md)
- [資料登録](references/README.md)
- [Blender実行手順](scripts/blender/README.md)

基本テスト: `python3 -m unittest discover -s tests -v`

## Phase 2 — 正面形状の初期復元

[復元方法・不一致・再生成手順](docs/phase2-front-review.md)。
[Blenderソース](artifacts/phase2/zard-front-initial.blend) / [正面レンダリング](artifacts/phase2/front-render.png) /
[元画像との比較](artifacts/phase2/comparison.png) / [重ね合わせ](artifacts/phase2/overlay.png)。

正面を追った浅い立体で、奥行き・実寸は未確定。目とトゲはガイド、口は仮面です。
Phase 2の画像を含む検査には `scripts/blender/requirements.txt` のPillowが必要です。

- [Phase 3 表面造形改良・レビュー待ち](docs/phase3-surface-refinement-review.md)

- [Phase 3 複数参考画像からの顔面立体再構築・レビュー待ち](docs/phase3-multireference-face-review.md)

- [Phase 3 側面・斜め形状再構築・レビュー待ち](docs/phase3-side-oblique-review.md)

- [Phase 4 独立コンセプトA・多方向設計レビュー](docs/phase4-concept-review.md)
