# 2D特徴点 ↔ 3D制御点（すべて推定座標）

座標は無次元。共通IDは設計仮説で、同一物理点の確定ではない。

|ID|仮XYZ|画像の根拠（括弧内は対応信頼度）|
|---|---|---|
|F01|0.0000, 0.0000, 1.0000|red-front:F01 (medium); silver-side:F01 (medium); 7030:F01 (medium); 7032:F01 (medium)|
|F02L|-1.1108, -0.0019, 0.9040|red-front:F02L (medium)|
|F02R|1.1140, 0.5540, 1.0329|red-front:F02R (medium); silver-side:F02R (tentative); 7030:F02R (tentative); 7032:F02R (tentative); 7034:F02R (tentative)|
|F03L|-0.4923, -0.5410, -0.1516|red-front:F03L (medium); silver-side:F03L (tentative)|
|F03C|0.0000, -0.6458, -0.3173|red-front:F03C (medium); silver-side:F03C (tentative); 7030:F03C (tentative)|
|F03R|0.4747, -0.3680, -0.1150|red-front:F03R (medium); silver-side:F03R (tentative); 7030:F03R (tentative)|
|F04|0.0000, -1.0000, -1.0000|red-front:F04 (medium); silver-side:F04 (medium); 7030:F04 (medium); 7032:F04 (medium); 7034:F04 (medium)|
|S02R|1.2867, 2.4269, -0.0559|silver-side:S02R (tentative); 7030:S02R (tentative); 7032:S02R (tentative); 7034:S02R (tentative)|
|S03R|1.4465, 1.6735, -0.6789|silver-side:S03R (tentative); 7030:S03R (tentative); 7032:S03R (tentative); 7034:S03R (tentative)|
|S04R|1.6000, 0.5908, -0.8086|silver-side:S04R (tentative); 7030:S04R (tentative); 7032:S04R (tentative); 7034:S04R (tentative)|

## 面構成

中央装甲：[['F01', 'F02L', 'F03L', 'F03C'], ['F01', 'F03C', 'F03R', 'F02R'], ['F03L', 'F04', 'F03C'], ['F03C', 'F04', 'F03R']]

右側面装甲：[['F02R', 'S02R', 'S03R'], ['F02R', 'S03R', 'S04R'], ['F02R', 'S04R', 'F03R'], ['F03R', 'S04R', 'F04']]

後方楔の四辺は7034のF02R/S02R/S03R/S04Rに対応。内部の対角分割は描画のための仮分割。F02R/F03R/F04の共有辺とS04Rへ至る接続面は設計仮説で、写真から確定した接合線ではない。左側面、眼、口、顎、トゲ、後頭部のメッシュは存在しない。
