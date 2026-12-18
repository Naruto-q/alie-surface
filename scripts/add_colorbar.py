#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给 ALIE 表面图加右侧色彩刻度条（可选再加一个极值点的箭头标注）。

单独用：
  python add_colorbar.py in.png -o out.png --low 0.3257 --high 0.4857
  python add_colorbar.py in.png -o out.png --low 8.86 --high 13.22 --unit ev \\
         --annotate-text "0.4415 a.u. (12.01 eV)" --annotate-x 900 --annotate-y 560

也可以被 make_alie.py 的 --colorbar 调用。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys


def _load_rgb(path):
    """读成 RGB 浮点数组；非 PNG 先借 ImageMagick 转一下。"""
    from matplotlib import image as mpimg
    png = path
    if not path.lower().endswith(".png"):
        png = os.path.splitext(path)[0] + "._cb.png"
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import alie_tools as at
        subprocess.run([at.magick(), path, png], check=True)
    return mpimg.imread(png)


def _nice_ticks(low, high, n=7):
    """在 [low, high] 里取"整数感"的刻度，例如 0.325/0.350/…/0.475。"""
    import math
    rng = high - low
    if rng <= 0:
        return [low]
    raw = rng / n
    mag = 10 ** math.floor(math.log10(raw))
    step = 10 * mag
    for m in (1, 2, 2.5, 5, 10):
        if m * mag >= raw:
            step = m * mag
            break
    v = math.ceil(low / step - 1e-9) * step
    ticks = []
    while v <= high + 1e-9:
        ticks.append(v)
        v += step
    return ticks


def _fmt_ticks(vals):
    """同一根刻度轴上的数字用统一的小数位：0.42/0.52 两位，0.4415/0.5334 四位。
    逐位试探最少需要几位小数才能精确表示这组值。"""
    for d in range(0, 7):
        if all(abs(round(v, d) - v) < 1e-9 for v in vals):
            return ["%.*f" % (d, v) for v in vals]
    return ["%g" % v for v in vals]


def compose(image, out, low, high, unit="au", annotate=None, dpi=300,
            font_scale=1.0, title=None, style="borderless"):
    """在 image 右侧拼一条蓝-白-红色标；annotate 给 {"px","py","text"} 时画红箭头。

    style 决定刻度轴样式（与 workbuddy 里 multiwfn-esp-vmd 的同名选项一致）：
      - "borderless"（默认，无边框刻度轴）：无边框、无刻度线、只有上下两个端点值、
        标题居中在色带正上方；
      - "classic"：带边框、刻度朝外、数字在右侧、标题左对齐。
    色带本身用 imshow 渐变（与 VMD 的 BWR 完全同色）。
    """
    import numpy as np
    from matplotlib import pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap

    img = _load_rgb(image)
    H, W = img.shape[0], img.shape[1]

    gap, bar_w, lab_w = 0.055 * H, 0.040 * H, 0.220 * H
    bar_h = 0.58 * H
    total_w = W + gap + bar_w + lab_w

    # 字号按图像高度的固定比例给（换算成 pt），三者接近同一量级看起来才协调：
    # 标题略大于刻度数字，标注文字与刻度数字相当（换分辨率时版式不变）
    fs_title = max(6.0, 0.042 * H * 72.0 / dpi) * font_scale
    fs_tick = max(5.5, 0.040 * H * 72.0 / dpi) * font_scale
    fs_ann = max(6.0, 0.038 * H * 72.0 / dpi) * font_scale

    fig = plt.figure(figsize=(total_w / dpi, H / dpi), dpi=dpi, facecolor="white")
    ax_img = fig.add_axes([0, 0, W / total_w, 1.0])
    ax_img.imshow(img, interpolation="bilinear")
    ax_img.set_axis_off()

    # 蓝-白-红，与 VMD 的 "color scale method BWR" 一致
    cmap = LinearSegmentedColormap.from_list(
        "bwr_vmd", [(0.0, (0.0, 0.0, 1.0)), (0.5, (1.0, 1.0, 1.0)), (1.0, (1.0, 0.0, 0.0))])

    ax_bar = fig.add_axes([(W + gap) / total_w, (H - bar_h) / 2.0 / H,
                           bar_w / total_w, bar_h / H])
    ax_bar.imshow(np.linspace(0, 1, 512).reshape(-1, 1), cmap=cmap,
                  extent=[0, 1, low, high], aspect="auto", origin="lower")
    ax_bar.set_xlim(0, 1)
    ax_bar.set_xticks([])
    ax_bar.set_ylim(low, high)
    ax_bar.yaxis.set_ticks_position("right")

    rng = high - low
    label = title or ("ALIE (a.u.)" if unit == "au" else "ALIE (eV)")

    if style == "borderless":
        # esp skill 的“无边框刻度轴”：无边框、无刻度线、只标上下两个端点、标题居中
        ax_bar.set_yticks([low, high])
        ax_bar.set_yticklabels(_fmt_ticks([low, high]), fontsize=fs_tick)
        ax_bar.tick_params(axis="y", length=0, pad=0.008 * H)
        for spine in ax_bar.spines.values():
            spine.set_visible(False)
        # 标题居中在整个“色带 + 数字列”的上方（略偏右于色带中心，和文献图一样）
        ax_bar.set_title(label, fontsize=fs_title, pad=fs_title * 0.8,
                         loc="center", x=0.5 + 0.25 * lab_w / bar_w)
    else:
        ticks = _nice_ticks(low, high)
        if len(ticks) < 2:
            ticks = [low, high]
        ax_bar.set_yticks(ticks)
        ax_bar.set_yticklabels(_fmt_ticks(ticks), fontsize=fs_tick)
        ax_bar.tick_params(axis="y", length=max(3.0, H / 240.0),
                           width=1.0, direction="out", pad=0.008 * H)
        for spine in ax_bar.spines.values():
            spine.set_linewidth(1.0)
        ax_bar.set_title(label, fontsize=fs_title, pad=fs_title * 0.8, loc="left")

    if annotate and annotate.get("px") is not None:
        import matplotlib.patheffects as pe
        px, py = annotate["px"], annotate["py"]
        # 文字放到离极值点最近的那个角落；右下角落在整幅图（含右侧色标列）底部的
        # 空白处（像文献图那样，不会压到分子表面或色标条），其余角落用图像内部角落
        right = px >= W / 2.0
        bottom = py >= H / 2.0
        if bottom and right:
            tx, ha = 0.975 * total_w, "right"
        elif bottom:
            tx, ha = 0.025 * W, "left"
        else:
            tx, ha = (0.975 if right else 0.025) * W, ("right" if right else "left")
        ty = (0.975 if bottom else 0.025) * H
        va = "bottom" if bottom else "top"
        txt = ax_img.annotate(annotate["text"], xy=(px, py), xytext=(tx, ty),
                              fontsize=fs_ann, color="#1a1a1a", ha=ha, va=va,
                              arrowprops=dict(arrowstyle="-|>", color="#d92b2b",
                                              lw=1.6, shrinkA=6, shrinkB=5))
        # 白描边：文字压在彩色/深色表面上也能看清
        txt.set_path_effects([pe.withStroke(linewidth=max(2.0, fs_ann / 4.5),
                                           foreground="white")])

    kw = {"facecolor": "white"}
    if out.lower().endswith((".tif", ".tiff")):
        kw["pil_kwargs"] = {"compression": "tiff_lzw"}
    fig.savefig(out, dpi=dpi, **kw)
    plt.close(fig)
    return out


def main():
    ap = argparse.ArgumentParser(description="给 ALIE 表面图加色彩刻度条")
    ap.add_argument("image")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--low", type=float, required=True)
    ap.add_argument("--high", type=float, required=True)
    ap.add_argument("--unit", choices=["au", "ev"], default="au")
    ap.add_argument("--colorbar-style", choices=["borderless", "classic"], default="borderless",
                    help="刻度轴样式：borderless=无边框、无刻度线、只标端点值（默认）；"
                         "classic=带边框刻度朝外")
    ap.add_argument("--title", help="刻度条标题，默认 ALIE (a.u.) / ALIE (eV)")
    ap.add_argument("--annotate-text", help="标注文字，如 '0.4415 a.u. (12.01 eV)'")
    ap.add_argument("--annotate-x", type=float, help="箭头指向点的像素 x（相对左边缘）")
    ap.add_argument("--annotate-y", type=float, help="箭头指向点的像素 y（相对上边缘）")
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--font-scale", type=float, default=1.0)
    args = ap.parse_args()

    ann = None
    if args.annotate_text:
        ann = {"text": args.annotate_text, "px": args.annotate_x, "py": args.annotate_y}
    compose(args.image, args.out, low=args.low, high=args.high, unit=args.unit,
            annotate=ann, dpi=args.dpi, font_scale=args.font_scale, title=args.title,
            style=args.colorbar_style)
    print(args.out)


if __name__ == "__main__":
    main()
