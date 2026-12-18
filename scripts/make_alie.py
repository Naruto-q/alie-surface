#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ALIE（平均局部离子化能）着色的分子表面图：Multiwfn 算 -> VMD/Tachyon 渲 -> 可选色标条。

用法示例：
  python make_alie.py benzene.fchk --name Benzene -o out/
  python make_alie.py c18.fchk --name C18 --colorbar --annotate min -o out/
  python make_alie.py mol.fchk --iso 0.001 --color-low 0.30 --color-high 0.38 \\
         --view "rotate x by 90"

输出：
  out/<name>_ALIE.png             表面图（已裁白边）
  out/<name>_ALIE_bar.png         --colorbar 时额外生成：右侧带 ALIE 色彩刻度条
  out/<name>_ALIE.json            表面统计、极值点及其像素坐标、视角、比例
  out/<name>_ALIE.notes.txt       图注素材（等值面、色标范围、极值个数）
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import alie_tools as at


# --------------------------------------------------------------------------
def build_view(geo, args):
    """优先级：--view 显式命令 > --view-mode pca > VMD 默认。"""
    if args.view:
        return args.view, "manual: " + args.view
    if args.view_mode == "pca":
        tcl, spread = at.pca_view_tcl(geo["atoms"], args.orient)
        flat = " / ".join(l for l in tcl.split("\n") if l.startswith("rotate")) or "无旋转"
        note = "pca 长宽比=%.2f" % spread
        if spread >= 3.0:
            note += "（平面分子，正对分子平面）"
        elif spread < 1.35:
            note += "（接近球形，PCA 视角意义有限，建议 --view-mode default 或手动 --view）"
        return tcl, "%s  [%s]" % (flat, note)
    return "", "vmd-default"


def extrema_block(mode):
    if mode == "none":
        return "# 不显示表面极值点"
    block = ["mol new surfanalysis.pdb",
             "mol modstyle 0 1 VDW 0.1 20",
             "mol modselect 0 1 name O",
             "mol modcolor 0 1 ColorID 32"]
    if mode == "both":
        block += ["mol addrep 1",
                  "mol modstyle 1 1 VDW 0.1 20",
                  "mol modselect 1 1 name C",
                  "mol modcolor 1 1 ColorID 4"]
    return "\n".join(block)


def fmt_value(au, unit):
    if unit == "ev":
        return "%.2f eV" % (au * at.HARTREE2EV)
    return "%.4f a.u." % au


def pick_annotation(spec, mins, maxs):
    """spec: min | max | min:N | max:N。返回 (record, kind)。"""
    if not spec or spec == "none":
        return None, None
    kind, _, idx = spec.partition(":")
    pool, name = (mins, "min") if kind == "min" else (maxs, "max")
    if not pool:
        return None, None
    i = int(idx) - 1 if idx else 0
    i = max(0, min(i, len(pool) - 1))
    return pool[i], name


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="ALIE 着色的分子表面图")
    ap.add_argument("wfn", help="波函数文件（.fch/.fchk；.wfn/.molden 也可，只要 Multiwfn 认）")
    ap.add_argument("--name", help="体系显示名，默认取文件名")
    ap.add_argument("-o", "--outdir", default="alie_out")
    ap.add_argument("--iso", type=float, default=0.0005,
                    help="电子密度等值面（默认 0.0005；0.001 是常规范德华表面定义，"
                         "但 ALIE 着色对比度通常变差）")
    ap.add_argument("--quality", type=int, default=2, choices=[1, 2, 3],
                    help="Multiwfn 网格质量 1/2/3（默认 2）")
    ap.add_argument("--color-low", type=float, help="色标下限（a.u.），默认取表面 ALIE 最小值")
    ap.add_argument("--color-high", type=float, help="色标上限（a.u.），默认取表面 ALIE 最大值")
    ap.add_argument("--colorbar", action="store_true", help="右侧加 ALIE 色彩刻度条")
    ap.add_argument("--colorbar-unit", choices=["au", "ev"], default="au",
                    help="色标数字单位（默认 a.u.）")
    ap.add_argument("--colorbar-style", choices=["borderless", "classic"], default="borderless",
                    help="刻度轴样式：borderless=无边框、无刻度线、只标端点值且标题居中（默认）；"
                         "classic=带边框刻度朝外")
    ap.add_argument("--annotate", default=None,
                    help="标注某个表面极值点：min / max / min:N / max:N；"
                         "给了 --colorbar 又没指定时默认 min")
    ap.add_argument("--extrema", choices=["min", "both", "none"], default="min",
                    help="青色小球显示哪些极值点（默认只显示 ALIE 极小点）")
    ap.add_argument("--view", default="", help='VMD 旋转命令，如 "rotate z by 90"')
    ap.add_argument("--view-mode", choices=["pca", "default"], default="pca",
                    help="pca=自动找分子平面正对视线（默认）；default=VMD 本身朝向")
    ap.add_argument("--orient", choices=["h", "v"], default="h", help="面内长轴水平/竖直")
    ap.add_argument("--px-per-A", type=float, default=180.0,
                    help="目标像素/埃（默认 180，多个体系要比较时保持一致）")
    ap.add_argument("--res", default="2000x1500", help="渲染画布，建议 4:3")
    ap.add_argument("--opacity", type=float, default=0.75, help="表面透明度（默认 0.75）")
    ap.add_argument("--cpk", type=float, default=1.0, help="原子球半径倍数（默认 1.0）")
    ap.add_argument("--margin", type=int, default=40, help="裁切后四周留白像素")
    ap.add_argument("--aasamples", type=int, default=24, help="Tachyon 抗锯齿采样数")
    ap.add_argument("--threads", type=int, default=None,
                    help="Tachyon 线程数，默认取物理核心数的一半")
    ap.add_argument("--img-format", choices=["png", "tif"], default="png")
    ap.add_argument("--img-dpi", type=int, default=300)
    ap.add_argument("--font-scale", type=float, default=1.0, help="色标条字号倍数")
    ap.add_argument("--force", action="store_true", help="强制重跑 Multiwfn 计算")
    ap.add_argument("--clean", action="store_true", help="渲染完删掉临时 .dat/.bmp")
    args = ap.parse_args()

    ext = "tif" if args.img_format in ("tif", "tiff") else "png"
    W, H = (int(x) for x in args.res.lower().split("x"))
    name = args.name or os.path.splitext(os.path.basename(args.wfn))[0]
    work = os.path.join(args.outdir, "_work")
    os.makedirs(work, exist_ok=True)

    print("[1/5] 解析 %s" % args.wfn)
    geo = at.parse_geometry(args.wfn)
    print("      %s / %s | %d 原子 | %s" % (geo["method"], geo["basis"],
                                            geo["natom"], geo["formula"]))

    print("[2/5] Multiwfn 计算 ALIE（网格质量 %d，表面等值面 %.4f）" % (args.quality, args.iso))
    log, paths = at.run_alie(args.wfn, work, iso=args.iso, quality=args.quality,
                             force=args.force)
    st = at.parse_alie_log(log) if log else {}
    mins, maxs = at.parse_surfanalysis_pdb(paths["pdb"])
    if not st.get("surface_min_au"):
        st["surface_min_au"] = mins[0]["au"] if mins else 0.0
        st["surface_max_au"] = maxs[0]["au"] if maxs else 1.0
    print("      ALIE 表面范围 %.4f – %.4f a.u. (%.2f – %.2f eV)，极小点 %d 个"
          % (st["surface_min_au"], st["surface_max_au"],
             st["surface_min_au"] * at.HARTREE2EV, st["surface_max_au"] * at.HARTREE2EV,
             len(mins)))

    low = args.color_low if args.color_low is not None else round(st["surface_min_au"], 4)
    high = args.color_high if args.color_high is not None else round(st["surface_max_au"], 4)
    if high - low < 1e-6:
        high = low + 1e-3
    print("      色标 %.4f – %.4f a.u." % (low, high))

    view_tcl, view_desc = build_view(geo, args)
    tpl = at.read_tpl("ALIE.vmd")

    def tcl_with(scale_cmd):
        return (tpl.replace("__ISO__", "%.6f" % args.iso)
                   .replace("__LOW__", "%.6f" % low)
                   .replace("__HIGH__", "%.6f" % high)
                   .replace("__OPACITY__", "%.6f" % args.opacity)
                   .replace("__CPK__", "%.4f" % args.cpk)
                   .replace("__EXTREMA_BLOCK__", extrema_block(args.extrema))
                   .replace("__ROTATE__", view_tcl)
                   .replace("__SCALE__", scale_cmd))

    print("[3/5] 定视角：%s" % view_desc)
    log0 = at.run_vmd(work, tcl_with("scale by 1.0"))
    R, s0, center = at.parse_view(log0)
    # 正交投影下像素密度只与画布高度和 scale 有关（4:3 时才等于 W*s/4）
    k = args.px_per_A * 3.0 / (H * s0)
    print("      resetview scale=%.6f -> scale by %.6f" % (s0, k))

    print("[4/5] Tachyon 渲染 %dx%d（aasamples=%d，线程 %d）"
          % (W, H, args.aasamples, args.threads or at.default_threads()))
    log = at.run_vmd(work, tcl_with("scale by %.8f" % k), tachyon_out="raw.bmp",
                     res=(W, H), aasamples=args.aasamples, threads=args.threads)
    R, s, center = at.parse_view(log)
    px_per_A = H * s / 3.0
    raw = os.path.join(work, "raw.bmp")
    bx = at.bbox(raw)
    w, h, x0, y0 = bx
    if x0 <= 1 or y0 <= 1 or x0 + w >= W - 1 or y0 + h >= H - 1:
        print("      警告：内容贴到画布边缘，可能被裁掉。加大 --res 或降低 --px-per-A。")
    crop_box = (min(W, w + 2 * args.margin), min(H, h + 2 * args.margin),
                max(0, x0 - args.margin), max(0, y0 - args.margin))
    crop_box = (min(crop_box[0], W - crop_box[2]), min(crop_box[1], H - crop_box[3]),
                crop_box[2], crop_box[3])
    print("      bbox=%dx%d+%d+%d -> crop=%dx%d+%d+%d" % (w, h, x0, y0, *crop_box))

    print("[5/5] 裁切与输出")
    dst = os.path.join(args.outdir, "%s_ALIE.%s" % (name, ext))
    at.crop(raw, dst, crop_box, dpi=args.img_dpi)
    print("      -> %s" % dst)

    # 极值点的像素坐标（裁切后坐标系），供色标脚本画箭头
    cx, cy = crop_box[2], crop_box[3]

    def with_px(rec):
        px, py = at.project(rec["xyz"], R, center, px_per_A, W, H)
        out = dict(rec)
        out["px"] = round(px - cx, 1)
        out["py"] = round(py - cy, 1)
        return out

    mins_px = [with_px(r) for r in mins]
    maxs_px = [with_px(r) for r in maxs]

    meta = {
        "name": name,
        "wfn": os.path.abspath(args.wfn),
        "method": geo["method"], "basis": geo["basis"],
        "formula": geo["formula"], "natom": geo["natom"],
        "iso": args.iso, "quality": args.quality,
        "surface": {k: st.get(k) for k in
                    ("surface_min_au", "surface_max_au", "surface_min_ev", "surface_max_ev",
                     "average_au", "average_ev", "area_A2", "volume_A3",
                     "n_minima", "n_maxima", "sphericity")},
        "color_low": low, "color_high": high,
        "view": view_desc, "px_per_A": round(px_per_A, 3),
        "res": [W, H], "crop": list(crop_box),
        "image": os.path.abspath(dst),
        "minima": mins_px[:80],
        "maxima": maxs_px[:80],
    }

    spec = args.annotate or ("min" if args.colorbar else None)
    rec, kind = pick_annotation(spec, mins_px, maxs_px)
    annotation = None
    if rec:
        # 标注的若是全局极值点，用日志里更高精度的数值（pdb 的 B-factor 只到 0.01 eV，
        # 0.441501 会被截成 12.01 eV -> 0.4414；日志值能正确显示 0.4415）
        au = rec["au"]
        if kind == "min" and rec is mins_px[0] and st.get("surface_min_au"):
            au = st["surface_min_au"]
        elif kind == "max" and rec is maxs_px[0] and st.get("surface_max_au"):
            au = st["surface_max_au"]
        annotation = {"kind": kind, "au": au, "ev": au * at.HARTREE2EV,
                      "px": rec["px"], "py": rec["py"],
                      "text": "%s (%.2f eV)" % (fmt_value(au, "au"),
                                                au * at.HARTREE2EV)}
        meta["annotate"] = annotation
    elif spec:
        print("      警告：--annotate %s 没找到对应极值点，跳过标注" % spec)

    if args.colorbar:
        import add_colorbar as cb
        bar = os.path.join(args.outdir, "%s_ALIE_bar.%s" % (name, ext))
        cb.compose(dst, bar,
                   low=low, high=high, unit=args.colorbar_unit,
                   annotate=annotation, dpi=args.img_dpi,
                   font_scale=args.font_scale, style=args.colorbar_style)
        meta["image_bar"] = os.path.abspath(bar)
        print("      -> %s" % bar)

    jsonp = os.path.join(args.outdir, "%s_ALIE.json" % name)
    with open(jsonp, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    notes = [
        "%s 的 ALIE 着色分子表面" % name,
        "方法/基组：%s / %s" % (geo["method"], geo["basis"]),
        "表面：电子密度 %.4f a.u. 等值面" % args.iso,
        "色标：%.4f – %.4f a.u.（%.2f – %.2f eV），蓝-白-红" %
        (low, high, low * at.HARTREE2EV, high * at.HARTREE2EV),
        "表面 ALIE 范围：%.4f – %.4f a.u.；平均值 %.4f a.u." %
        (st["surface_min_au"], st["surface_max_au"], st.get("average_au") or 0.0),
        "表面极值点：极小 %d 个、极大 %d 个（青色小球为极小点）" % (len(mins), len(maxs)),
        "渲染：VMD + Tachyon，正交投影，%.0f px/Å" % px_per_A,
    ]
    if annotation:
        notes.append("标注点：%s" % annotation["text"])
    with open(os.path.join(args.outdir, "%s_ALIE.notes.txt" % name), "w",
              encoding="utf-8") as f:
        f.write("\n".join(notes) + "\n")
    print("      -> %s" % jsonp)

    if args.clean:
        for fn in ("raw.bmp", "vmdscene.dat", "probe.bmp"):
            p = os.path.join(work, fn)
            if os.path.exists(p):
                os.remove(p)


if __name__ == "__main__":
    main()
