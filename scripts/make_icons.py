#!/usr/bin/env python3
"""由一张 1024x1024 源图重新生成站点全套图标。

用法:
    python scripts/make_icons.py <1024x1024 源图.png>

源图要求：白色圆形底 + 居中图标（当前图标即由这种母版生成）。
脚本会自动裁掉圆形外的背景和水印，再输出到 icons/ 与根目录 favicon.ico。
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ICONS = ROOT / "icons"

OUTPUTS = {
    "icon-512.png": 512,
    "icon-192.png": 192,
    "apple-touch-icon.png": 180,
    "favicon-32x32.png": 32,
    "favicon-16x16.png": 16,
}


def find_circle_bbox(bright):
    """返回最大白色连通区域的 (x0, y0, x1, y1)，用连通域避免选中水印。"""
    try:
        from scipy import ndimage
        labeled, count = ndimage.label(bright, structure=np.ones((3, 3)))
        if count == 0:
            raise ValueError
        sizes = ndimage.sum(bright, labeled, range(1, count + 1))
        largest = int(np.argmax(sizes)) + 1
        ys, xs = np.where(labeled == largest)
        return xs.min(), ys.min(), xs.max(), ys.max()
    except ImportError:
        # 无 scipy 时退回行列阈值法（对角落水印可能不够稳）
        threshold = max(20, bright.shape[0] // 20)
        xs = np.where(bright.sum(axis=0) > threshold)[0]
        ys = np.where(bright.sum(axis=1) > threshold)[0]
        return xs.min(), ys.min(), xs.max(), ys.max()


def crop_to_circle(src):
    """裁出白色圆形的方形区域，并把圆外背景刷成白色。"""
    arr = np.asarray(src)
    bright = (arr[..., 0] > 240) & (arr[..., 1] > 240) & (arr[..., 2] > 240)
    x0, y0, x1, y1 = find_circle_bbox(bright)
    if x1 <= x0 or y1 <= y0:
        raise SystemExit("未能定位白色圆形，请检查源图")

    cx = (x0 + x1) / 2
    cy = (y0 + y1) / 2
    radius = max(x1 - x0, y1 - y0) / 2

    # 留 8% 边距，圆形外的像素统一刷白
    side = int(radius * 2 * 1.08)
    left = int(round(cx - side / 2))
    top = int(round(cy - side / 2))
    box = (left, top, left + side, top + side)

    canvas = Image.new("RGB", (side, side), (255, 255, 255))
    canvas.paste(src.crop(box), (0, 0))

    # 圆外的灰色背景和边缘描边统一刷白（保留高饱和的蓝色图形）
    out = np.asarray(canvas).astype(np.int16)
    high = out.max(axis=2)
    low = out.min(axis=2)
    grayish = (high - low < 18) & (high < 248)
    out[grayish] = (255, 255, 255)
    return Image.fromarray(out.astype(np.uint8))


def main():
    if len(sys.argv) != 2:
        raise SystemExit("用法: python scripts/make_icons.py <源图.png>")

    with Image.open(sys.argv[1]) as im:
        source = im.convert("RGB")
    if source.size != (1024, 1024):
        raise SystemExit(f"源图应为 1024x1024，当前为 {source.size}")

    master = crop_to_circle(source)

    for name, size in OUTPUTS.items():
        master.resize((size, size), Image.LANCZOS).save(
            ICONS / name, optimize=True
        )
        print(f"icons/{name}  {size}x{size}")

    master.resize((48, 48), Image.LANCZOS).save(
        ROOT / "favicon.ico",
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48)],
    )
    print("favicon.ico  (16/32/48)")


if __name__ == "__main__":
    main()
