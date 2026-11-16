# Phase 5B-3A / STEP 1 — 右目周囲装甲の修正設計レビュー

**STEP 1の解析・注釈・設計案だけを作成した。装甲、リング、支持部を変更していない。候補Blenderや台形の追加パーツも作っていない。** 開始HEADは `2f6926dccd45006c597169eb6023d559d0266ec3`、対象ブランチは `feature/phase3-full-head`。

ユーザーの白線付き修正画像は登録資料・リポジトリ・利用可能な添付領域で特定できず、**直接照合は未実施**。以下の4境界と上隅I/Uは、指令文と原本5枚からの設計仮説。既存資料の白い残差線をユーザーの白線と取り違えていない。

## 資料

- [形状解析・案A/B・最小変更範囲](../artifacts/phase5b3a-geometry-analysis/geometry-analysis.md)
- [中央V・楔・固定リング・対称性への影響](../artifacts/phase5b3a-geometry-analysis/impact-assessment.md)
- [現行の正面・右斜め・右真横](../artifacts/phase5b3a-geometry-analysis/current-three-view.png)
- [実メッシュの頂点・辺・面ID図](../artifacts/phase5b3a-geometry-analysis/vertex-edge-face-map.png) / [全装甲ID表](../artifacts/phase5b3a-geometry-analysis/mesh-id-map.csv)
- [正面原本上の四辺境界案](../artifacts/phase5b3a-geometry-analysis/front-boundary-proposals.png)
- [現行・案A・案Bの注釈比較](../artifacts/phase5b3a-geometry-analysis/option-a-b-comparison.png)
- [変更候補・保護対象の色分け](../artifacts/phase5b3a-geometry-analysis/change-protection-map.png)
- [5原本と現行投影の横断比較](../artifacts/phase5b3a-geometry-analysis/reference-evidence.png)
- [右真横への案B注釈](../artifacts/phase5b3a-geometry-analysis/right-side-proposal-annotation.png)
- [仮境界・数値例・干渉リスクJSON](../artifacts/phase5b3a-geometry-analysis/design-proposals.json) / [実メッシュ読取JSON](../artifacts/phase5b3a-geometry-analysis/mesh-audit.json)

画像の候補線は全て注釈であり、修正形状をレンダリングした画像ではない。現行モデルの画像は承認済みPhase 5B-3からそのままコピーした。

## 解析結果

三角形感の主因は、内側のF02R/F03R/F04が正面でほぼ一直線で独立した上隅がないことと、前面/側面の折れ線F02R–S04Rが正面で外端を作ること。F03Rの直線からのずれは960px正面で約1.87px。折れ線両側の面の法線差は約50.16°ある。

一方、前面内部のF03R–S04R分割の法線差は約2.12°。この三角分割を単に消して四角面と呼ぶだけでは解決しない。7034で広く見える後方楔と、正面で必要な眼周囲の四辺領域も同一の輪郭ではない。カメラ方向でその違いを隠さない。

中央V先端はF04と解釈し、口・顎のV先端とは区別した。台形領域はF04–I–U–S04Rの4主境界として検討。内側Iと外側上隅Uは未確定であり、白線から採寸した座標ではない。

## 案Aと案B

|項目|A：外輪郭を保つ再分割|B：上隅・投影稜線の局所修正|
|---|---|---|
|実現方法|現在の表面上にI/Uを置き、C/Rの面担当・共有境界を組み直す|R:E03に新点を追加し、局所的な上側幅を確保。別の台形パーツは重ねない|
|既存頂点|全位置を維持可能|数値例では旧頂点全てを維持し、新しい分割点だけを移す|
|利点|元の表面とリング接触を守りやすい。4辺の領域は定義できる|上側の幅と縦に近い外端を検討でき、試案では固定リングが4辺内に入る|
|限界・リスク|試案では固定リング96点中23点が領域外。三角形の全体外形と後端の折れは残る|単純な新点移動では固定リングへ装甲が入り込む数値予測。接触域を守る再構成が不可欠|
|7034|表面保持なら幾何投影維持|新点を仮カメラの視線へ移す数値例はその点の投影を維持。ただし完成面・遮蔽の保証ではない|

案Aは局所再分割の基礎として有用だが、これだけで指示形状とリングの収まりを完全に再現したとはしない。案Bの数値例は、正面で幅を広げても新しいメッシュの干渉条件を満たすとは限らないことを示す反例を含む。

## 推奨とSTEP 2の最小変更候補

**設計方向は案Bを条件付き推奨する。** 上側の幅が必要という指示と、固定リングを四辺内に収める目的に案Aだけでは限界があるため。ただし、今回の単純B変形はそのまま採用しない。リング上面の外周96点中37点で候補装甲への侵入が予測され、元リングと両立しない。

承認後に検討する最小範囲は以下。

1. C:P01/C:P03とR:P01/P02/P03の局所再分割から始め、内側上隅I、外側上隅U、必要な既存辺上の補助交点を定義する。旧F03Rは位置を保持して内部制御点へ再分類できるか検討する。
2. F04・中央中心線・F02R・S02R/S03R/S04Rの位置、後方主要面R:P00を保護する。全体を変形する案には広げない。
3. 固定リングと支持部の現行接触点群を保持し、その外側だけで上隅と稜線を再構成する。極端な折れや重複面なしで成立するかを最初に確認し、成立しなければ不成立として戻す。
4. 将来の左側はX=0鏡像対応を設計し、中央の対称面と共有辺へ一貫して反映する。左目追加とは別である。

これらは**未実施の設計条件**であり、成功を保証する実装指示ではない。白線の解釈と接触域を固定する成立性をレビューするまで、仮座標を確定値として使わない。現時点で無条件に実装してよい完成修正案はない。

## 未確定事項

- 白線原図との直接照合、I/Uの位置・外端・下端の最終解釈。
- 元の中央Vの識別性と、新しいC/R担当境界の見え方の両立。
- 固定したリング・支持部を動かさず、必要な幅・自然な面・7034楔を同時に守れるか。
- 視線方向へ動かす案Bは仮7034で投影を保っても、真横・斜めでは局所形状が変わること。
- リングの大きさ・位置・後端の折れは、リング固定のままでは直接改善しないこと。

## 保護確認とGitHub

開始コミットの全430追跡ファイルについて[ハッシュ保護一覧](../artifacts/phase5b3a-geometry-analysis/protected-baseline.json)を保存し、既存資料の変更がないことを確認した。承認済みPhase 5B-3 blendのSHA-256は読取前後とも `e5ab0cea4fe1db837d01269a06bbb0652e5eb9369d2b0443898cba1f058bc5cc`。新規ディレクトリにblendファイルは作っていない。

[読取・解析の検証記録](../artifacts/phase5b3a-geometry-analysis/analysis-validation.json)に、メッシュ編集なし・blend保存なし・現行画像コピー一致・白線照合未実施を記録した。数値候補は3点配列による計算だけで、Blenderに適用・保存・レンダリングしていない。

既存Draft PR #3のブランチだけへ追加コミットする。Draft解除・新PR・マージを行わない。**STEP 1で停止し、L-NzardとChatGPTのレビュー・承認までSTEP 2へ進まない。**

## 再生成

新しい出力先を使う。既存の承認済みモデルを読取るだけで、保存しない。

```sh
blender -b --threads 4 --python-exit-code 1 --python scripts/blender/analyze_phase5b3a_readonly.py -- outputs/phase5b3a-step1-new
python scripts/references/analyze_phase5b3a.py --output-dir outputs/phase5b3a-step1-new
```

Pythonの既存NumPy/PillowとBlenderを使用し、依存追加なし。レビューMarkdownは解析結果に対する手動記述。既存の解析資料を上書きする再実行は避ける。
