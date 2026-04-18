# Wiggly Paint

## 1. What It Does / 功能

- Input one PNG image.
- Generate N wiggly-paint PNG frames.
- Export a GIF preview by default.
- Use edge-clamped sampling to avoid unexpected black borders.

- 输入一张 PNG 图片。
- 生成 N 帧 wiggly paint 抖动 PNG。
- 默认同时导出 GIF 预览。
- 对图像外采样使用边界复制，避免不期望的黑边。

<img src="./demo.gif" alt="Preview" width="400" height="400">

## 2. Requirements / 环境要求

- Python 3.9+ (system Python is fine)
- Pillow

Install Pillow:

```bash
python -m pip install pillow
```

## 3. Quick Start / 快速开始

Generate 4 frames + GIF:

```bash
python wiggly_paint.py --input a.png --output-dir out --frames 4
```

Example output files:

- out/a_000.png
- out/a_001.png
- out/a_002.png
- out/a_003.png
- out/a_wiggly.gif

## 4. Main Arguments / 主要参数

- --input: Input PNG path (required, no default) / 输入 PNG 路径（必填，无默认值）
- --output-dir: Output directory (required, no default) / 输出目录（必填，无默认值）
- --frames: Number of frames (default: 4) / 帧数（默认值：4）
- --seed: Random seed (default: 1337) / 随机种子（默认值：1337）
- --amplitude: Mesh warp strength in pixels (default: 1.0) / 网格形变强度（像素，默认值：1.0）
- --cell-size: Grid size in pixels (default: 28) / 网格尺寸（像素，默认值：28）
- --shift: Global XY jitter in pixels (default: 0) / 全局平移抖动（像素，默认值：0）
- --rotate: Global rotation jitter in degrees (default: 0.15) / 全局旋转抖动（角度，默认值：0.15）
- --quantize-colors: Optional palette lock (default: 0, disabled) / 可选颜色量化（默认值：0，表示关闭）
- --gif-duration: GIF frame duration in seconds (default: 0.2) / GIF 每帧时长（秒，默认值：0.2）
- --no-gif: Disable GIF export (default: false) / 不输出 GIF（默认值：false）

## 5. Recommended Presets / 推荐参数组合

Subtle boil (default-like):

```bash
python wiggly_paint.py --input a.png --output-dir out --frames 4 --amplitude 1.0 --cell-size 28 --shift 0 --rotate 0.15
```

Stronger hand-drawn wobble:

```bash
python wiggly_paint.py --input a.png --output-dir out --frames 6 --amplitude 1.8 --cell-size 20 --shift 1 --rotate 0.3
```

Color-posterized style:

```bash
python wiggly_paint.py --input a.png --output-dir out --frames 4 --quantize-colors 12
```

## 6. Notes / 说明

- If distortion looks like heat haze, reduce amplitude and rotate.
- If motion is too weak, increase amplitude first, then try shift = 1.
- GIF duration default is 0.2 seconds per frame.

- 如果形变像热浪，请先降低 amplitude 和 rotate。
- 如果抖动太弱，先提高 amplitude，再尝试 shift = 1。
- GIF 默认每帧 0.2 秒。

## 7. Troubleshooting / 常见问题

1. Missing Pillow / 缺少 Pillow

Run:

```bash
python -m pip install --upgrade pillow
```

2. Output path not found / 输出目录不存在

The script will create output directories automatically.

脚本会自动创建输出目录。

3. Unexpected edge color / 边缘颜色异常

Current implementation uses edge-clamped sampling (nearest boundary color outside image).

当前实现已使用边界复制采样（图像外取最近边界色）。
