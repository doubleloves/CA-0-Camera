# logo.y / logo.uv / logo.a：未确定的纹理语义与中性数值平面

## 已证实与边界

输入仅为只读 `analysis/j501_parts/A7LS-Firmware.bin`，整文件 SHA-256 `a83df5f9b433e8e93c18c9ceedf199b7fc9f91da0c699c6a24f4c5c677268dad`。目录权威为 `analysis/romfs_full/catalog-from-original.json`。逐条按物理绝对偏移读取整段 `0x7000` B，并重建 SHA-256 与原首 16 B。未改原件或其他目录；不执行固件、不从原片外借用素材。

已证实的是三份**完整 u8 字节数组**、每项的数值形态和初始连续段。**未证实**原生分辨率、像素布局、色彩空间、色度交织、纹理坐标单位、Alpha 值或透明算法、实际渲染。所有 `256×112`、`56×256`、`128×112`、`256×28` 等显示名都只是显式假设；没有建立可保真还原 RGB 的解码器。未调用 YUV→RGB、透明混合、ICC、缩放滤镜或假定的采样比率。`logo.jpg` 是另一资源，不与数组混合当同图。

| 数组 | 原物理范围，排他尾 | 字节数 | 可复核 SHA-256 | 原 u8 不同值数 |
|---|---|---:|---|---:|
| logo.y | `0xeed900..0xef4900` | 28,672 | `4cb546aab6392fade340bfdd42faa2e49afddeec991aefa4d439242f1f615259` | 176 |
| logo.uv | `0xef5100..0xefc100` | 28,672 | `8afe73372b3f77341e4fad51d8c37e832a7b11f86740de301f279c556a135064` | 136 |
| logo.a | `0xefc900..0xf03900` | 28,672 | `a05d62fa41cc7b0c4844d322041326825cf58817c19a8733f989752fe115a5d1` | 38 |

`logo.y` 最前面的连续 u8 `0xFF` 为 40 个；`logo.uv` 最前面的 `0x80` 为 32 个；`logo.a` 最前面的 `0xFF` 为 41 个。它们只是**初始段**，不能由数值 255 推出不透明白色或由 128 推出色度零/透明。后段值不同；精确直方图、连续段、行首尾和区段统计见 [数值测量](planes_measurements.json)。

## 图像与适用范围

- 三个[原始数值布局标注图](logo_y_u8_256x112.png)（[UV](logo_uv_u8_256x112.png)、[A](logo_a_u8_256x112.png)）将原顺序的 u8 按假设的 256 个/行折为 **256×112**，10 倍最近邻格显示。侧栏灰值直方图是显示统计，**不是纹理像素**；标注版侧栏背景遮住其后部的末列某些样本，不能用于声称整幅无标注纹理。可机读副本与独立无标注图保留这些字节。
- 三个 [y 前后半段](logo_y_byte-range-halves.png)（[UV](logo_uv_byte-range-halves.png)、[A](logo_a_byte-range-halves.png)）只作范围对照：原序前 14,336 B 与后 14,336 B 各自假设为 56×256；未声明两半是不同源纹理/通道，也未增减、交换原始字节。最终以 [逐项 `direct_neutral_rasters`](planes_measurements.json) 为无标注图像清单；旧草稿式无标注名称不再列作正式交付。
- **纯数值无标注图**为 Pillow `L` 以单字节作灰阶、等值复制到 RGB 三通道后直接保存；没有调色、缩放、重采样、处理或叠字。逐项通过 R、G、B 单通道字节与源阵列相等校验。可在浏览器以 1:1 查看实际像素大小；浏览器放大可能采用插值，不属于重排数据：
  - y：[256×112 全图](logo_y_u8_256x112.png)、[前段 256×56](logo_y.first.u8_256x56.png)、[后段 256×56](logo_y.second.u8_256x56.png)、[前段 128×112](logo_y.first.u8_128x112.png)、[后段 128×112](logo_y.second.u8_128x112.png)、[前段 128×56](logo_y.first.u8_128x56.png)、[后段 128×56](logo_y.second.u8_128x56.png)。
  - uv：[256×112 全图](logo_uv_u8_256x112.png)、[前段 256×56](logo_uv.first.u8_256x56.png)、[后段 256×56](logo_uv.second.u8_256x56.png)、[前段 128×112](logo_uv.first.u8_128x112.png)、[后段 128×112](logo_uv.second.u8_128x112.png)、[前段 128×56](logo_uv.first.u8_128x56.png)、[后段 128×56](logo_uv.second.u8_128x56.png)。
  - a：[256×112 全图](logo_a_u8_256x112.png)、[前段 256×56](logo_a.first.u8_256x56.png)、[后段 256×56](logo_a.second.u8_256x56.png)、[前段 128×112](logo_a.first.u8_128x112.png)、[后段 128×112](logo_a.second.u8_128x112.png)、[前段 128×56](logo_a.first.u8_128x56.png)、[后段 128×56](logo_a.second.u8_128x56.png)。

无标注的展开像素数、形状、哈希、RGB 与该字节值不变量（R=G=B=原始字节值）在各测量 JSON 的 `direct_neutral_rasters` 内。PNG 此处只是数值可视化，不替代格式识别。

## 可复验产物与脚本

[逐项台账 JSON](ledger.json) / [逐项 CSV](ledger.csv)：3 条，物理原偏移、排他尾、长度、源 SHA-256、源读取→中性数值显示→结果状态、解码器及产物/图哈希。阵列数据有原片 SHA-256；图哈希是本次 PNG 文件哈希，既不是固件签名，也不是资源原字段。数值测量记录原始字节统计与重排统计；错误与否决 YUV/RGB 解码、透明推断与真实尺寸推断的说明一并保留。

从仓库根目录离线运行，调用指定 Python/Pillow，不联网、不写其他分支：

```powershell
& 'C:/Users/yp/.dsh/dsh-runtimes/dsh-primary-runtime/dependencies/python/python.exe' -X utf8 'analysis/all_decode_assets/planes/decode_planes.py'
```

脚本先校验原片哈希后读取三个权威目录项。标注版的无标注数据与未标注灰度图均据此生成并复核；不以命名 `logo.y`、`uv`、`a` 作为真实颜色或透明度、设备功能或播放效果的证据。
