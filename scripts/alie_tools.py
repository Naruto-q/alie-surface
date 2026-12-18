#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""alie-surface 公用工具。

包含四件事：
  1. 定位 Multiwfn / VMD / Tachyon / ImageMagick 可执行文件
  2. 调 Multiwfn 算 ALIE 网格与分子表面极值，并解析日志
  3. 读波函数里的原子坐标（PCA 定视角用）
  4. 跑一次 VMD 无头渲染（写 tcl -> vmd -dispdev text -> tachyon）、裁剪、3D 坐标投影到像素

所有可执行文件路径都可用环境变量覆盖：
  MULTIWFN_BIN, VMD_BIN, TACHYON_BIN, MAGICK_BIN
"""
from __future__ import annotations

import glob
import os
import re
import shutil
import subprocess
import sys

BOHR2A = 0.529177210903
HARTREE2EV = 27.211386245988

HERE = os.path.dirname(os.path.abspath(__file__))
TPL_DIR = os.path.join(os.path.dirname(HERE), "tpl")


def read_tpl(name):
    with open(os.path.join(TPL_DIR, name), encoding="utf-8") as f:
        return f.read()


# --------------------------------------------------------------------------
# 可执行文件定位
# --------------------------------------------------------------------------
def _first_existing(paths):
    for p in paths:
        if p and os.path.exists(p):
            return p
    return None


def find_multiwfn():
    p = os.environ.get("MULTIWFN_BIN")
    if p and os.path.exists(p):
        return p
    cand = [
        shutil.which("Multiwfn"), shutil.which("Multiwfn.exe"),
        os.path.expanduser("~/soft/Multiwfn/Multiwfn"),
        os.path.expanduser("~/soft/Multiwfn/Multiwfn.exe"),
        "/opt/Multiwfn/Multiwfn",
        "C:/Multiwfn/Multiwfn.exe", "D:/Multiwfn/Multiwfn.exe",
    ]
    hit = _first_existing(cand)
    if not hit:
        sys.exit("找不到 Multiwfn。请设置环境变量 MULTIWFN_BIN 指向可执行文件"
                 "（Windows 如 C:\\Multiwfn\\Multiwfn.exe）。")
    return hit


def find_vmd():
    p = os.environ.get("VMD_BIN")
    if p and os.path.exists(p):
        return p
    cand = [
        shutil.which("vmd"), shutil.which("vmd.exe"),
        os.path.expanduser("~/soft/miniconda3/envs/atoms/bin/vmd"),
        os.path.expanduser("~/miniconda3/envs/atoms/bin/vmd"),
        "/usr/local/bin/vmd",
        "/usr/bin/vmd",
        "C:/Program Files/VMD/vmd.exe", "C:/VMD/vmd.exe",
    ]
    hit = _first_existing(cand)
    if not hit:
        sys.exit("找不到 VMD。请设置环境变量 VMD_BIN 指向可执行文件"
                 "（Windows 如 C:\\Program Files\\VMD\\vmd.exe）。")
    return hit


def find_tachyon():
    p = os.environ.get("TACHYON_BIN")
    if p and os.path.exists(p):
        return p
    vmd = find_vmd()
    vd = os.path.dirname(vmd)
    dirs = [vd, os.path.normpath(os.path.join(vd, "..", "lib", "vmd"))]
    names = ["tachyon_LINUXAMD64", "tachyon_LINUXAMD64.exe",
             "tachyon_WIN32.exe", "tachyon_WIN64.exe", "tachyon.exe", "tachyon"]
    cand = [os.path.join(d, n) for d in dirs for n in names]
    cand.append(shutil.which("tachyon"))
    cand.append(shutil.which("tachyon.exe"))
    # 兜底：各平台文件名差异大，同一目录下按 glob 扫
    for d in dirs:
        cand += sorted(glob.glob(os.path.join(d, "tachyon*")))
    hit = _first_existing([os.path.normpath(c) for c in cand if c
                           and os.path.isfile(c)])
    if not hit:
        sys.exit("找不到 Tachyon。请设置环境变量 TACHYON_BIN"
                 "（Windows 通常是 VMD 安装目录下的 tachyon_WIN32.exe）。")
    return hit


def magick():
    p = os.environ.get("MAGICK_BIN")
    if p and os.path.exists(p):
        return p
    p = shutil.which("magick") or shutil.which("magick.exe")
    if not p and os.name != "nt":
        # Windows 自带的 C:\Windows\System32\convert.exe 是磁盘转换工具，不能当 ImageMagick
        p = shutil.which("convert")
    if not p:
        sys.exit("找不到 ImageMagick（magick / convert）。")
    return p


# --------------------------------------------------------------------------
# 波函数几何
# --------------------------------------------------------------------------
_FIELD_RE = re.compile(r"^(.{1,40}?)\s{2,}([IRC])(?:\s+N=\s*(\d+))?(?:\s+(\S.*))?$")


def _fields(lines):
    out = []
    for i, l in enumerate(lines):
        m = _FIELD_RE.match(l)
        if m and m.group(1).strip():
            out.append((m.group(1).strip(), m.group(2),
                        int(m.group(3)) if m.group(3) else None,
                        m.group(4).split() if m.group(4) else [], i))
    return out


def _read_array(lines, start, n):
    vals, j = [], start + 1
    while len(vals) < n and j < len(lines):
        toks = lines[j].split()
        try:
            chunk = [float(t.replace("D", "E").replace("d", "e")) for t in toks]
        except ValueError:
            break
        vals += chunk
        j += 1
    return vals[:n]


def _array(lines, flds, key):
    for label, typ, n, inline, li in flds:
        if label == key and n:
            try:
                head = [float(t.replace("D", "E")) for t in inline]
            except ValueError:
                head = []
            head = head[:n]
            return (head + _read_array(lines, li, n - len(head)))[:n]
    return None


_SYMBOLS = ("H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe "
            "Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In "
            "Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf "
            "Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn").split()


def parse_geometry(path):
    """从 .fch/.fchk 读原子序数与笛卡尔坐标（Å），另带方法/基组。"""
    with open(path, encoding="utf-8", errors="ignore") as f:
        lines = f.read().split("\n")
    flds = _fields(lines)
    coord = _array(lines, flds, "Current cartesian coordinates") or []
    znums = _array(lines, flds, "Atomic numbers") or []
    atoms = []
    for i, z in enumerate(znums):
        atoms.append({"Z": int(z), "sym": _SYMBOLS[int(z) - 1] if 0 < int(z) <= 118 else "X",
                      "x": coord[3 * i] * BOHR2A,
                      "y": coord[3 * i + 1] * BOHR2A,
                      "z": coord[3 * i + 2] * BOHR2A})
    method = basis = None
    if len(lines) > 1:
        seg = lines[1].split()
        if len(seg) >= 3:
            method, basis = seg[1], " ".join(seg[2:])
    counts = {}
    for a in atoms:
        counts[a["sym"]] = counts.get(a["sym"], 0) + 1
    formula = "".join("%s%d" % (k, v) if v > 1 else k for k, v in counts.items())
    return {"atoms": atoms, "natom": len(atoms), "formula": formula,
            "method": method, "basis": basis}


# --------------------------------------------------------------------------
# Multiwfn：ALIE 计算
# --------------------------------------------------------------------------
def alie_stdin(iso=0.0005, quality=2):
    """ALIE_isoext.txt 的 Linux 等价物（加了干净的收尾）。

    逐行含义见 references/pitfalls.md。末尾 2 -> -1 -> -1 -> q 是退出序列，
    少了它会以 forrtl severe(24) end-of-file 结束（结果其实已经写出来了）。
    """
    seq = [
        5, 1, quality, 2, 0,          # 5->1(rho) 网格 -> 2 导出 density.cub -> 0 回主菜单
        5, 18, quality, 2, 0,         # 5->18(ALIE) 网格 -> 2 导出 avglocion.cub -> 0
        12, 1, 1, iso, 2, 2, 0, 2,    # 分子表面定量分析：ALIE 着色 -> 导出 surfanalysis.pdb
        -1, -1, "q",
    ]
    return "\n".join(str(x) for x in seq) + "\n"


def run_alie(wfn, workdir, iso=0.0005, quality=2, timeout=3600, force=False):
    """调 Multiwfn 生成 density.cub / avglocion.cub / surfanalysis.pdb，返回 (log, paths)。"""
    os.makedirs(workdir, exist_ok=True)
    paths = {k: os.path.join(workdir, v) for k, v in
             (("density", "density.cub"), ("alie", "avglocion.cub"),
              ("pdb", "surfanalysis.pdb"))}
    if not force and all(os.path.exists(p) for p in paths.values()):
        log = ""
        logp = os.path.join(workdir, "alie_out.txt")
        if os.path.exists(logp):
            with open(logp, encoding="utf-8", errors="ignore") as f:
                log = f.read()
        return log, paths

    env = dict(os.environ)
    mw = find_multiwfn()
    settings = os.path.join(os.path.dirname(mw), "settings.ini")
    if os.path.exists(settings) and "Multiwfnpath" not in env:
        env["Multiwfnpath"] = os.path.dirname(mw)
    # 大体系/高网格质量时 Fortran 可执行文件容易栈溢出，Multiwfn 手册 2.1.2 节的要求
    env.setdefault("OMP_STACKSIZE", "200M")

    p = subprocess.run([mw, os.path.abspath(wfn)], input=alie_stdin(iso, quality),
                       cwd=workdir, capture_output=True, text=True, env=env,
                       timeout=timeout)
    log = p.stdout + p.stderr
    with open(os.path.join(workdir, "alie_out.txt"), "w", encoding="utf-8") as f:
        f.write(log)
    missing = [k for k, v in paths.items() if not os.path.exists(v)]
    if missing:
        tail = "\n".join(log.strip().split("\n")[-30:])
        raise RuntimeError("Multiwfn 没有生成 %s。输出尾部：\n%s" % (missing, tail))
    return log, paths


def parse_alie_log(text):
    """从日志里抠出表面统计量。ALIE 全部换算成 a.u.（1 Ha = 27.2114 eV）。"""
    def f(pat, cast=float, default=None):
        m = re.search(pat, text)
        return cast(m.group(1)) if m else default

    out = {
        "surface_min_au": f(r"Global surface minimum:\s+([-\d.]+) a\.u\."),
        "surface_max_au": f(r"Global surface maximum:\s+([-\d.]+) a\.u\."),
        "surface_min_ev": f(r"Minimal value:\s+([-\d.]+) eV"),
        "surface_max_ev": f(r"Maximal value:\s+([-\d.]+) eV"),
        "average_au": f(r"Average value:\s+([-\d.]+) a\.u\."),
        "average_ev": f(r"Average value:\s+[-\d.]+ a\.u\.\s*\(\s*([-\d.]+) eV"),
        "area_A2": f(r"Overall surface area:.*?\(\s*([-\d.]+) Angstrom\^2"),
        "volume_A3": f(r"Volume:.*?\(\s*([-\d.]+) Angstrom\^3"),
        "n_minima": f(r"The number of surface minima:\s+(\d+)", int),
        "n_maxima": f(r"The number of surface maxima:\s+(\d+)", int),
        "sphericity": f(r"Sphericity:\s+([-\d.]+)"),
        "natom": f(r"Atoms:\s+(\d+)", int),
        "formula": (re.search(r"Formula:\s+(.+)", text).group(1).strip()
                    if re.search(r"Formula:\s+(.+)", text) else None),
    }
    return out


_PDB_VALUE_COL = (60, 66)


def parse_surfanalysis_pdb(path):
    """读 Multiwfn 导出的表面极值：B-factor 是映射函数值（ALIE，eV）。

    原子名 C = 表面极大点，O = 表面极小点。
    """
    mins, maxs = [], []
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            if not line.startswith(("HETATM", "ATOM")):
                continue
            name = line[12:16].strip()
            try:
                xyz = [float(line[30:38]), float(line[38:46]), float(line[46:54])]
                val_ev = float(line[_PDB_VALUE_COL[0]:_PDB_VALUE_COL[1]])
            except ValueError:
                continue
            rec = {"xyz": xyz, "ev": val_ev, "au": val_ev / HARTREE2EV}
            (mins if name.startswith("O") else maxs).append(rec)
    mins.sort(key=lambda r: r["au"])
    maxs.sort(key=lambda r: r["au"], reverse=True)
    return mins, maxs


# --------------------------------------------------------------------------
# 视角（PCA）
# --------------------------------------------------------------------------
def pca_view_tcl(atoms, orient="h"):
    """最小方差方向当分子平面法向，正对视线；长轴水平。"""
    import math
    import numpy as np
    P = np.array([[a["x"], a["y"], a["z"]] for a in atoms], dtype=float)
    P -= P.mean(axis=0)
    _, sv, Vt = np.linalg.svd(P, full_matrices=True)
    sv = np.pad(sv, (0, max(0, 3 - len(sv))))
    p1, p2, n = Vt[0].copy(), Vt[1].copy(), Vt[2].copy()
    if np.dot(np.cross(p1, p2), n) < 0:
        n = -n
    R = np.array([p1, p2, n])
    if orient == "v":
        R = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]) @ R
    b = math.asin(max(-1.0, min(1.0, -R[2, 0])))
    a = math.atan2(R[2, 1], R[2, 2])
    c = math.atan2(R[1, 0], R[0, 0])
    ad, bd, cd = (math.degrees(v) for v in (a, b, c))
    cmds = []
    for axis, ang in (("x", ad), ("y", bd), ("z", cd)):
        if abs(ang) > 0.01:
            cmds.append("rotate %s by %.4f" % (axis, ang))
    spread = 1.0 if sv[0] < 1e-12 else sv[0] / max(sv[2], sv[0] * 1e-4)
    return ("\n".join(cmds) or "# 分子已在合适朝向，无需旋转"), spread


# --------------------------------------------------------------------------
# VMD / Tachyon
# --------------------------------------------------------------------------
_VIEW_RE = re.compile(r"^ALIEVIEW\s+(.+?)\s*\|.*?\|.*?\|.*?$", re.M)


def physical_cores():
    """物理核心数（不算超线程）。Linux 读 /proc/cpuinfo 的 (physical id, core id)；
    其它平台退回 os.cpu_count()。"""
    try:
        with open("/proc/cpuinfo", encoding="utf-8", errors="ignore") as f:
            txt = f.read()
        pairs = set()
        phys = core = None
        for line in txt.split("\n"):
            if line.startswith("physical id"):
                phys = line.split(":")[1].strip()
            elif line.startswith("core id"):
                core = line.split(":")[1].strip()
                if phys is not None and core is not None:
                    pairs.add((phys, core))
        if pairs:
            return len(pairs)
    except OSError:
        pass
    n = os.cpu_count() or 2
    return max(1, n // 2)


def default_threads():
    """Tachyon 线程数默认取物理核心数的一半（既快又不把机器占满）。"""
    return max(1, physical_cores() // 2)


def run_vmd(workdir, tcl_text, tachyon_out=None, scene="vmdscene.dat",
            res=(2000, 1500), aasamples=24, threads=None, timeout=600):
    tcl_path = os.path.join(workdir, "_run.tcl")
    with open(tcl_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(tcl_text)
    p = subprocess.run([find_vmd(), "-dispdev", "text", "-e", "_run.tcl"],
                       cwd=workdir, capture_output=True, text=True, timeout=timeout)
    log = p.stdout + p.stderr
    if tachyon_out:
        # 与 Multiwfn 附带的 VMDrender_full.sh 完全一致的一条 tachyon 命令
        t = subprocess.run([find_tachyon(), scene, "-format", "BMP", "-o", tachyon_out,
                            "-res", str(res[0]), str(res[1]),
                            "-numthreads", str(threads or default_threads()),
                            "-aasamples", str(aasamples)],
                           cwd=workdir, capture_output=True, text=True, timeout=timeout)
        if not os.path.exists(os.path.join(workdir, tachyon_out)):
            raise RuntimeError("Tachyon 渲染失败：\n" + t.stdout + t.stderr + "\n" + log)
    return log


def parse_view(log):
    """解析 tcl 里 puts 出来的视图参数：旋转矩阵 R、scale、分子中心。

    一行长这样（molinfo 打的矩阵外层还多一层花括号）：
      ALIEVIEW {{1 0 0 0} {0 1 0 0} {0 0 1 0} {0 0 0 1}} | 0.1868 0 0 0 | {0.0027 -0.0659 -0.0045}
    """
    m = re.search(r"^ALIEVIEW\s+(.+?)\s*\|\s*(.+?)\s*\|\s*\{(.+?)\}", log, re.M)
    if not m:
        raise RuntimeError("没读到 ALIEVIEW 行，VMD 输出：\n" + log[-2000:])
    nums = [float(x) for x in re.findall(r"[-\d.eE+]+", m.group(1))]
    R = [nums[0:3], nums[4:7], nums[8:11]]
    s = float(re.findall(r"[-\d.eE+]+", m.group(2))[0])   # scale_matrix 第一行四个数，取第一个
    center = [float(x) for x in m.group(3).split()][:3]
    return R, s, center


def project(xyz, R, center, px_per_A, width, height):
    """VMD 正交投影：3D 坐标 -> 画布像素（y 向下）。"""
    d = [xyz[i] - center[i] for i in range(3)]
    v = [sum(R[i][j] * d[j] for j in range(3)) for i in range(3)]
    return (width / 2.0 + v[0] * px_per_A,
            height / 2.0 - v[1] * px_per_A)


# --------------------------------------------------------------------------
# 图像
# --------------------------------------------------------------------------
def bbox(png, fuzz=2):
    out = subprocess.run([magick(), png, "-fuzz", "%d%%" % fuzz, "-format", "%@", "info:"],
                         capture_output=True, text=True).stdout.strip()
    m = re.match(r"(\d+)x(\d+)\+(\d+)\+(\d+)", out)
    if not m:
        raise RuntimeError("量取包围盒失败：%s -> %r" % (png, out))
    return tuple(int(v) for v in m.groups())


def crop(src, dst, box, dpi=None):
    w, h, x, y = box
    args = [magick(), src, "-crop", "%dx%d+%d+%d" % (w, h, x, y), "+repage"]
    if dpi:
        args += ["-units", "PixelsPerInch", "-density", str(int(dpi))]
    if dst.lower().endswith((".tif", ".tiff")):
        args += ["-compress", "lzw"]
    subprocess.run(args + [dst], check=True)
