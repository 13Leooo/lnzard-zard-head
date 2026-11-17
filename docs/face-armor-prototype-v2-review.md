# 顔面装甲 試作02 — 形状レビュー提出 / 取付適合は未達

基点: `feature/phase3-full-head` の `7c481d061be3878781ab73dc8c949687d764255b`。
提出先: **`feature/face-armor-prototype-v2` のみ**。PR #3のブランチ更新・変更・マージは行わない。今回の制作後はユーザーレビューで停止する。

## 制作したもの

[試作02のBlenderファイル](../artifacts/face-armor-prototype-v2/zard-face-armor-prototype-02.blend)で、実際のメッシュ頂点・面・トポロジーを変更した。線描きや比較だけの成果物ではない。

- **中央V字装甲 `CentralArmor`**: 7頂点4面から10頂点6面へ。額上段を左右の平面パネルとして新設し、中央の峰を上げた。中段から下段へ折れるV字を奥行き付きで組み直し、下端の先端は共有アンカーを維持した。上段/中段の面角は約4.33°、中段/下段は約6.67°。すべてフラットシェーディングで、面をぼかしていない。
- **右側装甲 `RightWedgeArmor`**: 6頂点4面から8頂点5面へ。上側の幅を制御する `BandR` と、額から頬へ折れる `TempleJ_R` を追加。旧来の直線状の折れを、上端→後方に張る接点→頬下端へつなぐ折線として再構成。後方の側面にも実際のほぼ水平な稜線を通した。稜線付近の面角は約61.37°/59.33°、後方の上下の面角は約10.80°。
- **左側装甲 `LeftWedgeArmor`**: 右装甲をX=0で厳密に反転し、面の頂点順も反転。中央V字との境界は共有位置に一致させた。中央・右・左は別の3オブジェクト。

既存の赤・青の材質を継承した。新規の目・口・トゲ・LED・締結部品などは追加していない。厚みのない、形状レビュー用の開いた装甲面であり、製造用ソリッドではない。

## 資料の扱い

ユーザー添付 `7210.mp4` と `7209.mp4` を読み取り、サンプル画像と0.6秒正面、0秒斜め、2秒側面を目視した。ハッシュ・長さ・派生画像の切出し条件は [reference-provenance.json](../artifacts/face-armor-prototype-v2/reference-provenance.json) に保存した。動画原本は変更していない。

チャット内の赤線入り画像は、外輪郭と面の稜線を示す制作要求として読み取り、折れを実メッシュへ反映した。画像内の「分析のみ・変更なし」という過去の説明は今回の指示として扱っていない。画像そのもののローカル原本はないため、原本ハッシュや赤線への画素誤差は作っていない。

動画は未校正のAI映像で、時刻間で形状・左右の見えが変動する。今回の座標は見た目の解釈に基づく相対単位の試作であり、全映像への厳密一致・実寸復元を主張しない。

## 既存ファイルの保護と試作01

入力は `artifacts/phase5b3-right-eye/zard-phase5b3-right-eye-trial.blend`。このファイルに含まれるのは中央・左右装甲と**右のリング/支持部だけ**。左目、口、トゲ、後頭部はこのシーンに存在しないため、古い全頭モデルから持ち込んだり、再制作したりしていない。ほかの既存Blenderファイルは読み取りのまま保持した。

元シーンのリング/支持部について、全頂点・面・変換・モディファイア・材質スロットが不変であることを、別スクリプトで再読込して検証した。基点にある**全526ファイルのバイト列がGitの基点と同一**であることを確認し、[保護一覧](../artifacts/face-armor-prototype-v2/protected-baseline.json)へ保存した。

作業領域内では「試作01」と明示されたバックアップは確認できなかった。存在しないとは断定しない。今回用いた入力シーンのバイト一致コピーは `/workspace/scratch/face-armor-v2/source-preserved.blend` に保持し、入力自体は基点コミットと既存パスでも復元できる。このコピーを未確認の「試作01のバックアップ」とは呼ばない。

## 目リングとの取付検査 — **不適合**

新たな側面の折線へ向けて前面を後方へ広げると、旧支持面をまたいでいた右リング/支持部と衝突する。既存リングを移動・変形・削除して帳尻を合わせていない。右リングの一部が装甲に隠れる様子は、提出レンダリングでも確認できる。

|検査|元シーン|試作02|
|---|---:|---:|
|右リングの装甲表面との三角形交差組数|0|112|
|右支持部の装甲表面との三角形交差組数|392|404|
|リングの最小符号距離（支持法線方向）|+0.01402|−0.08991|
|支持部の最小符号距離（支持法線方向）|−0.00960|−0.13286|

距離は相対単位で、負は装甲への食い込み。リング・支持部それぞれ24,192サンプル（三角形の頂点・辺中点・重心）を旧/新装甲に同じ方向から投射し、欠落レイは0。これは製造公差ではない。表面三角形同士の交差もBVHで別途確認した。交差組数は接触面積や侵入体積ではなく、元の支持部にも浅い埋込みがあるため「全干渉ゼロ」とはしていない。

**取付可能・製造可能とは判定しない。** この稜線案を採用するには、現行リング形状を保つための装甲側変更、またはリング/支持部の再設計のどちらを許可するか、ユーザーレビューが必要。今回はリング変更や新規取付形状を追加せず停止する。左リングは入力にないため、左の実物取付適合は未検証。

## 成果物と検証

- [3方向のレビュー画像](../artifacts/face-armor-prototype-v2/three-view-review.png)
- [正面PNG](../artifacts/face-armor-prototype-v2/front.png) / [斜めPNG](../artifacts/face-armor-prototype-v2/oblique-right.png) / [側面PNG](../artifacts/face-armor-prototype-v2/right.png) — 同一保存メッシュ、元と同じ正投影カメラ、各1000×1000、Cycles CPU / 32 samples / denoise off。
- [実メッシュの稜線表示](../artifacts/face-armor-prototype-v2/mesh-edges-review.png) — 黄色線は実際のメッシュ辺。隠れた辺も示すX-ray説明図で、装飾ではない。
- [旧/新の比較](../artifacts/face-armor-prototype-v2/before-after-review.png) — 同じカメラ。レイアウト用縮小あり、校正済み映像比較ではない。
- [制作・取付の検査値](../artifacts/face-armor-prototype-v2/validation.json) / [独立再検査](../artifacts/face-armor-prototype-v2/review-validation.json)

検証結果: 保存ファイルの再読込でメッシュ一致、中央と左右の対称性、境界位置一致、面の平面性、表向き法線、共有辺の逆方向巻き、各装甲のEuler特性1・内部非多様体辺0を確認。開放外周を意図的に残しており、閉じた製造ソリッドという意味ではない。既存テストは**36件成功、スキップ0**。既存テスト成功は今回の取付不適合を解消したという意味ではない。別の出力先で制作スクリプトを再実行し、形状と取付検査値の一致を確認した。

再現はリポジトリ直下で行う。既存出力は上書き拒否する。再実行時は未使用の `outputs/` 内の出力先を選ぶ。

```sh
export BLENDER_USER_CONFIG=/workspace/.cache/lnzard-blender/config
export XDG_CACHE_HOME=/workspace/.cache/lnzard-blender/cache
blender -b --threads 2 --python-exit-code 1 --python scripts/blender/build_face_armor_prototype_v2.py -- --output-dir outputs/face-armor-prototype-v2-repro
blender -b --threads 2 --python-exit-code 1 --python scripts/blender/verify_face_armor_prototype_v2.py
.venv/bin/python scripts/references/review_face_armor_prototype_v2.py
python3 -m unittest discover -s tests -v
```

この版は**形状レビュー待ち**。PR #3へ反映せず、マージしない。
