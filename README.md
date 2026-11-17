# L-Nzard ZARD HEAD
DJアーティスト L-Nzard のオリジナルヘッドギア設計・製造プロジェクト。

**顔面装甲の現行完成デザインはユーザー承認済みの試作03。** [承認・固定条件と次回への引継ぎ](docs/face-armor-approved-design.md)。中央上端の尖りを含め、中央・左右装甲の形状を無断変更しない。右目リング・支持部の適合は次の開発で検討する。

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
