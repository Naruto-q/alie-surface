---
name: alie-surface
x-version: 1
description: 从波函数文件（.fch/.fchk/.wfn/.molden）出发，用 Multiwfn 算平均局部离子化能（ALIE）并导出 density.cub / avglocion.cub / surfanalysis.pdb，再用 VMD + Tachyon 渲染蓝-白-红 ALIE 着色的分子表面图，可加色彩刻度条与表面极值点标注。触发词：ALIE、平均局部离子化能、亲电反应位点、分子表面着色图、Multiwfn、VMD、Tachyon、surfanalysis、avglocion。
whenToUse: The user wants an ALIE-colored molecular surface (averaged local ionization energy) from a wavefunction, wants to locate electrophilic sites on a vdW surface, or asks to reproduce the Multiwfn/VMD ALIE workflow with a color scale bar and extrema labels.
metadata:
  title: "ALIE Molecular Surface Map"
  engines: "Multiwfn; VMD + Tachyon; ImageMagick; Python + matplotlib（仅色标条）"
version: 1.1.0
description_zh: "ALIE 分子表面着色图：Multiwfn 算 ALIE + VMD/Tachyon 渲染 + 色标条/极值标注"
description_en: "ALIE-colored molecular surface: Multiwfn ALIE grid, VMD/Tachyon rendering, optional color bar and extrema annotations."
display_name: "ALIE 分子表面着色图"
allowed-tools: Bash, Read, Write, Glob
argument-hint: <波函数文件 .fch/.fchk> 或 "画 ALIE 着色的分子表面图"
visibility: "public"
---

# ALIE 分子表面着色图

对应的教程是 Sobereva《使用Multiwfn和VMD绘制平均局部离子化能(ALIE)着色的分子表面图》
（<http://sobereva.com/514>，Windows 版）。这里把它做成**一条能直接在 Linux 上跑通的流水线**，
Windows 上的那几步（双击 .bat、把 cube 用 move 搬进 VMD 目录、手动开 VMD 敲 `source ALIE.vmd`）
在 Linux 上全部换成了命令行与无头渲染。

物理含义一句话：**ALIE 小 = 电子被束缚得弱 = 容易被亲电试剂进攻**，所以图上蓝色区域就是亲电反应位点。

## 什么时候用

- 用户给 `.fch` / `.fchk` / `.wfn` / `.molden`，要"画 ALIE 图""看亲电反应位点""表面活性分析"
- 要复现 sobereva.com/514 的那张（蓝-白-红着色的 vdW 表面 + 青绿色极小点）
- 用户点名 Multiwfn 的 12 号功能（定量分子表面分析）配 ALIE 映射

**不是这个 skill 的场景**：静电势（ESP）着色的表面图——那是 `multiwfn-esp-vmd`（WorkBuddy）/
`homo-lumo-orbital` 的邻居技能，流程几乎一样但映射函数换成 ESP。

## 前置依赖

| 组件 | 干什么用 | 必需性 | 怎么确认 |
|---|---|---|---|
| Multiwfn | 算电子密度、ALIE 网格、表面极值与统计 | 必需 | `Multiwfn` 能进交互界面，或 `echo $MULTIWFN_BIN` 有值 |
| VMD + Tachyon | 建等值面、按 volume 着色、光线追踪出图 | 必需 | `vmd -h` 有输出；Tachyon 在 VMD 的 `lib/vmd/` 下 |
| ImageMagick | 量内容包围盒、裁白边、BMP→PNG | 必需（裁图） | `magick -version` 或 `convert -version` |
| Python 3 + matplotlib | 色标条与箭头标注（可选步骤） | 只有 `--colorbar` 需要 | `python -c "import matplotlib"` |

装到非标准位置时用环境变量指过去（**变量优先于自动探测**）：

| 变量 | 指向 |
|---|---|
| `MULTIWFN_BIN` | Multiwfn 可执行文件 |
| `VMD_BIN` | `vmd` **包装脚本**（conda 环境里是 `.../envs/atoms/bin/vmd`，不要用裸的 `vmd_LINUXAMD64`） |
| `TACHYON_BIN` | Tachyon 可执行文件 |
| `MAGICK_BIN` | ImageMagick 的 `magick` |

### 本机现状（示例，不是通用要求）

- Multiwfn：`/home/uer/soft/Multiwfn/Multiwfn`
- VMD / Tachyon / matplotlib：conda `atoms` 环境，即
  `~/soft/miniconda3/envs/atoms/bin/vmd` 与 `~/soft/miniconda3/envs/atoms/lib/vmd/tachyon_LINUXAMD64`
- 所以色标条那一步要用 `~/soft/miniconda3/envs/atoms/bin/python` 跑（系统 python3 没有 matplotlib）

## 教程的 Windows 步骤 → Linux 对应

原文明确说"本文对应于 Windows 环境，若想在 Linux 下实现同样绘制效果，请读者灵活变通"。变通点就这几处：

| Windows 教程 | Linux 做法 |
|---|---|
| 把 `ALIE_isoext.bat`/`.txt` 拷到 `Multiwfn.exe` 同目录 | 不用拷；`scripts/alie_calc.sh` 等价于那个 .bat，`tpl/alie_input.txt` 是 .bat 里喂给 Multiwfn 的输入 |
| 双击 .bat | `bash scripts/alie_calc.sh 分子.fchk`（或直接跑 Python 版一条龙） |
| `move /Y avglocion.cub "D:\study\VMD193"` | **不用搬**。VMD 直接读任意路径；Python 版在 `<out>/_work/` 里原地读 |
| 手动开 VMD，命令行敲 `source ALIE.vmd` | `vmd -dispdev text -e _run.tcl` 无头跑完自动退出，再用 Tachyon 出图 |
| `tachyon_WIN32.exe vmdscene.dat ... -trans_raster3d -fullshade` | Linux 版 `tachyon_LINUXAMD64` **不认这两个开关**，去掉即可（见 `tpl/VMDrender_full.sh`） |
| `ALIE_isoext.txt` 是 CRLF 换行 | 喂给 Linux 版 Multiwfn 前先 `tr -d '\r'`；本 skill 的输入是脚本现生成的 LF |
| 脚本到最后一个 `2` 就 EOF | Linux 下会打一串 `forrtl: severe (24): end-of-file`（结果其实都写出来了）；补 `-1 -1 q` 才是干净退出 |
| 色标范围在 VMD 图形界面里调 | 命令行 `mol scaleminmax 0 1 <low> <high>`，本 skill 自动按表面 ALIE 极值填 |

其它两条 Linux 特有的：

- `display rendermode GLSL` 在 `-dispdev text` 下报 `Illegal rendering mode: GLSL`，模板里已删掉（Tachyon 渲染与它无关）。
- VMD 会提示 `libGL.so.1: no version information available`，无害，可忽略。

## 两条命令

`$SKILL` 指本 skill 目录（DSH 里是 `~/.agents/skills/alie-surface`，WorkBuddy 里是
`~/.workbuddy/skills/alie-surface`）。本机出图用 conda 的 atoms 环境：

另有参考实例（18 碳环 C18，对齐 sobereva.com/524 的文献图）：表面用 `--iso 0.001`（此时
全局极小点正好 0.4415 a.u. / 12.01 eV，与文献一致），色标取 `--color-low 0.42 --color-high 0.52`，
`--view "rotate z by 159"` 让一个极小点正对顶部、被标注点落在右下，其余全部用本 skill 默认参数：

```bash
~/soft/miniconda3/envs/atoms/bin/python scripts/make_alie.py C18.fchk --name C18 \
    --iso 0.001 --colorbar --color-low 0.42 --color-high 0.52 --annotate min \
    --view "rotate z by 159" --res 2600x2000 --px-per-A 150 -o out/
```

```bash
cd "$SKILL"
~/soft/miniconda3/envs/atoms/bin/python scripts/make_alie.py \
    ~/soft/Multiwfn/examples/AdNDP/phenanthrene.fch \
    --name Phenanthrene --colorbar -o out/ --res 2600x2000 --px-per-A 150
```

产物：

| 文件 | 内容 |
|---|---|
| `out/Phenanthrene_ALIE.png` | ALIE 着色表面（已裁白边） |
| `out/Phenanthrene_ALIE_bar.png` | 右侧带 ALIE 色彩刻度条，`--annotate` 时带红箭头标注 |
| `out/Phenanthrene_ALIE.json` | 表面统计、19 个极值点的 a.u./eV 与像素坐标、视角、px/Å |
| `out/Phenanthrene_ALIE.notes.txt` | 图注素材（等值面、色标范围、极值个数） |

只要计算、想自己在 VMD 里摆弄：

```bash
bash scripts/alie_calc.sh 分子.fchk            # 等值面默认 0.0005，网格质量 2
# 生成 density.cub / avglocion.cub / surfanalysis.pdb 与 alie_out.txt
```

常用参数：

| 参数 | 作用 |
|---|---|
| `--iso 0.0005` | 电子密度等值面。**ALIE 图默认 0.0005**（0.001 是常规范德华面，但 ALIE 对比度经常变差） |
| `--quality 2` | Multiwfn 网格质量 1/2/3（2 够用，大体系用 3 会明显变慢） |
| `--color-low/--color-high` | 色标上下限（a.u.）；不给就取当前表面上 ALIE 的实测最小/最大值 |
| `--colorbar` / `--colorbar-unit ev` | 加刻度条，数字用 a.u. 或 eV |
| `--colorbar-style borderless\|classic` | 刻度轴样式：**borderless 无边框刻度轴（默认）**——无边框、无刻度线、只标上下两个端点值、标题居中；classic 为旧版带边框刻度朝外样式 |
| `--annotate min\|max\|min:3\|max:2` | 标注某个极值点（默认给了 `--colorbar` 就标全局极小点） |
| `--extrema min\|both\|none` | 青绿小球显示极小点（默认）/再叠加极大点/都不显示 |
| `--view-mode pca` | 默认：自动找分子平面正对视线 |
| `--view "rotate z by 30"` | 手动视角，优先级最高 |
| `--px-per-A 150` | 目标像素/埃，多体系比较时必须一致 |
| `--res 2600x2000` | 渲染画布；内容贴边时脚本会警告，加大画布即可 |
| `--opacity 0.75` / `--cpk 1.0` | 表面透明度 / 原子球半径倍数 |
| `--threads` | Tachyon 线程数，**默认物理核心数的一半**（本机 8 核 → 4） |
| `--img-format tif --img-dpi 300` | 投稿要 TIFF（LZW 无损、300 ppi） |
| `--force` / `--clean` | 强制重跑 Multiwfn / 删掉临时 .dat、.bmp |

## Multiwfn 那串输入是什么意思

`tpl/alie_input.txt` 就是 Windows 版 `ALIE_isoext.txt` 的逐行翻译，一行一个菜单项：

| 输入 | 菜单含义 |
|---|---|
| `5` → `1` → `2` → `2` → `0` | 主菜单 5（空间网格数据）→ 1（电子密度 rho）→ 2（中质量网格）→ 2（导出 cube，即 `density.cub`）→ 0 回主菜单 |
| `5` → `18` → `2` → `2` → `0` | 同样网格 → 18（ALIE）→ 2 中质量 → 2 导出 `avglocion.cub` → 0 |
| `12` → `1` → `1` → `0.0005` | 主菜单 12（定量分子表面分析）→ 1（改表面定义）→ 1（电子密度等值面）→ 输入等值面值 |
| `2` → `2` → `0` | 2（选映射函数）→ 2（ALIE）→ 0（开始分析） |
| `2` | 分析后处理菜单：2 = 导出表面极值到 `surfanalysis.pdb` |
| `-1` `-1` `q` | 逐级退回并正常退出 |

两块 cube 必须是**同一套网格**（同样的 quality、同样的扩展距离），否则 VMD 里 volume 着色会错位。

## 色标怎么定

- 色标是**蓝-白-红**（VMD 的 `color scale method BWR`），蓝 = ALIE 小 = 易亲电反应。
- 默认取当前表面上 ALIE 的实测最小/最大值当上下限，能完整展现分布；两个值脚本会从日志里抠出来
  （`Global surface minimum/maximum`，单位 a.u.）。
- **整个表面几乎全是红或全是蓝，说明色标范围不合适**：手动给 `--color-low/--color-high` 收窄。
  下限取表面最小值、上限取最大值是最稳的起点。
- 单位换算：`1 Hartree = 27.2114 eV`。日志里同时给 eV 与 a.u.，`surfanalysis.pdb` 的 B-factor 是 **eV**。
- 常见的 ALIE 量级：苯环 π 面约 0.33 a.u.（9 eV），C–H σ 区约 0.49 a.u.（13 eV），
  所以 0.30–0.50 a.u. 是多半有机物都合适的观察窗口。

## 色标条与标注

`--colorbar` 会调 `scripts/add_colorbar.py`：右侧加一条蓝-白-红色标轴，样式与 WorkBuddy 的
`multiwfn-esp-vmd` 刻度轴一致，由 `--colorbar-style` 控制：

- **borderless（无边框刻度轴，默认）**：色带**无边框、无刻度线**，只在**上下两端**各写一个端点值
  （如 `0.42` / `0.52`），标题 `ALIE (a.u.)` **居中**在"色带+数字列"上方。对应 esp skill 的
  `compose_panel.py --colorbar-style borderless` 竖条样式，也是用户点名要的"无边框刻度轴"。
- **classic（旧样式）**：带边框、刻度朝外、数字在右、标题左对齐，刻度取整不取零头。

刻度数字的格式：同一根轴统一小数位，取能精确表示这组数字的最少位数
（`0.42/0.52` 两位，`0.4415/0.5334` 四位，classic 的 `0.42…0.52` 统一两位，不会出现 `0.5`）。

版式比例（都按图像高度 H 的固定比例，换分辨率不变）：色带宽度 `0.040H`、间距 `0.055H`、
数字列宽 `0.220H`、色带高 `0.58H`；字号 标题 `0.042H`、刻度数字 `0.040H`、标注文字 `0.038H`
（三者接近同一量级，看起来协调）。曾用 `0.018H` 的细色带 + `0.030H` 小刻度字，用户反馈
"字体不协调、刻度轴太细"，已调粗调大。

`--annotate min` 在全局极小点旁画红箭头 + "0.4415 a.u. (12.01 eV)" 这样的数值，文字带白描边。
文字固定放在**最靠近该极值点的图像角落**：右下角放在整幅图（含色标列）底部空白处，像文献图
那样不压表面和色标条；其余角落用图像内部角落。若标注的是全局极值点，数值取日志里的高精度值
（`Global surface minimum`，如 0.441501 → 0.4415），不用 `surfanalysis.pdb` 的 B-factor
（只到 0.01 eV，会把 0.4415 截成 0.4414）。极值点的像素位置是**算出来的**
（`px = W/2 + (R·(p−c))_x·px_per_A`，见下），不是手摆的，所以换分辨率、换视角都不跑偏。

## 两个必须知道的技术点

### px/Å 与 3D→像素的换算

VMD 正交投影下，像素密度只跟画布高度和 `scale_matrix` 有关：

```
px_per_A = 画布高度 × scale_matrix[0][0] / 3
```

（4:3 画布时它等于 `宽 × scale / 4`，两个式子只在 4:3 等价，所以统一用高度那条。）
想让不同体系原子一样大，就固定 `--px-per-A`：`scale by k = 目标px_per_A × 3 / (H × s0)`。

极值点的屏幕位置（`R` 是 `molinfo get rotate_matrix`，`c` 是分子中心）：

```
x = W/2 + (R·(p−c))_x × px_per_A
y = H/2 − (R·(p−c))_y × px_per_A      # 图像 y 向下
```

已用 `rotate z by 30` 的苯实测校准过（预测像素处正是青绿色极小点）。

### 渲染质量与线程

- Tachyon 是 CPU 光线追踪，`-numthreads` **默认取物理核心数的一半**（`lscpu -p=CORE,SOCKET` 去重后计数），
  既快又不把机器占满；临时想更快就 `--threads 8`。
- 2000×1500 + `-aasamples 24` 在本机约十几秒；调参阶段用 `--res 800x600 --aasamples 1` 试片。
- 单独重渲已有场景文件用 `tpl/VMDrender_full.sh`（Windows 版 `VMDrender_full.bat` 的 Linux 等价物）。

## 更多

踩过的坑都在 `references/pitfalls.md`：Multiwfn 的 EOF 崩溃、CRLF、`settings.ini` 警告、
VMD 的 GLSL 报错、`resetview` 清空旋转矩阵、碳原子默认青色与极值点撞色、
`molinfo` 矩阵多包一层花括号等。改脚本前值得先扫一眼。
