# alie-surface — ALIE 分子表面着色图技能

从波函数文件（`.fch` / `.fchk` / `.wfn` / `.molden`）出发，用 **Multiwfn** 计算平均局部离子化能（ALIE），
再用 **VMD + Tachyon** 渲染蓝-白-红 ALIE 着色的分子表面图，支持右侧色彩刻度条与表面极值点标注。
对应教程：<http://sobereva.com/514>（Windows 步骤已改写为 Linux 可跑的命令行流水线）。

## 内容

| 路径 | 说明 |
|---|---|
| `SKILL.md` | 技能说明：依赖、参数、流程、坑 |
| `scripts/make_alie.py` | 一条龙入口：算 ALIE → 定视角 → 渲染 → 裁切 → 可选色标条/标注 |
| `scripts/alie_calc.sh` | 只跑 Multiwfn 计算（等价于教程里的 `ALIE_isoext.bat`） |
| `scripts/add_colorbar.py` | 单独给表面图加右侧色标（`borderless` / `classic` 两种样式） |
| `scripts/alie_tools.py` | 解析、VMD 调用、裁切、像素投影等工具函数 |
| `tpl/` | VMD 场景模板、Multiwfn 输入模板、Tachyon 渲染脚本 |
| `references/pitfalls.md` | 踩过的坑 |

## 快速开始

```bash
# 依赖：Multiwfn、VMD + Tachyon、ImageMagick、Python3 + matplotlib/numpy/Pillow
# 可用环境变量 MULTIWFN_BIN / VMD_BIN / TACHYON_BIN / MAGICK_BIN 指定非标准路径

python3 scripts/make_alie.py mol.fchk --name Mol --colorbar --annotate min \
    -o out/ --res 2600x2000 --px-per-A 150
```

产物：`Mol_ALIE.png`（着色表面）、`Mol_ALIE_bar.png`（带色标条与标注）、
`Mol_ALIE.json`（极值点数值与像素坐标）、`Mol_ALIE.notes.txt`（图注素材）。

### 色标条（`--colorbar`）

默认 `--colorbar-style borderless`：无边框、无刻度线、只标上下端点值、标题居中——
样式与 `multiwfn-esp-vmd` 的 `compose_panel.py --colorbar-style borderless` 竖条版本一致。
传 `--colorbar-style classic` 可回退到旧版带边框、刻度朝外的样式。

版式比例按图像高度 H 的固定比例：色带宽 `0.040H`、间距 `0.055H`、数字列宽 `0.220H`、
色带高 `0.58H`；字号 标题/刻度/标注 = `0.042/0.040/0.038 H`。刻度数字同轴统一小数位。
标注文字放在最靠近极值点的图像角落（右下角时落在整幅图底部空白处），不压表面和色标条。

## 示例：18 碳环（C18）

```bash
python3 scripts/make_alie.py C18.fchk --name C18 --iso 0.001 --colorbar \
    --color-low 0.42 --color-high 0.52 --annotate min \
    --view "rotate z by 159" --res 2600x2000 --px-per-A 150 -o out/
```

`--iso 0.001` 时全局极小点为 0.4415 a.u.（12.01 eV），与 <http://sobereva.com/524> 文献图一致。

## 安装为 WorkBuddy / DSH 技能

把本目录放到 `~/.workbuddy/skills/alie-surface/`（或 DSH 对应的 skills 目录），
对话里说"画 ALIE 表面图"或给出 `.fchk` 即可触发。
