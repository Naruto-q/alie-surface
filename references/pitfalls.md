# 踩坑记录（ALIE 表面图）

每一条都是本机实测出来的，不是文档抄的。改脚本前先扫一眼。

## Multiwfn

### 末尾必须补 `-1 -1 q`，否则 `forrtl: severe (24)`

Windows 版 `ALIE_isoext.txt` 到最后一个 `2` 就结束，Linux 版 Multiwfn 会一路 EOF 崩在
`end-of-file during read, unit -4`。**结果其实已经写好了**（三个文件都在），但退出码非 0、
日志末尾一大串回溯，脚本里不好判断成败。

补上退出序列后干净退出（实测 exit=0）：

```
... 12 1 1 0.0005 2 2 0 2 -1 -1 q
#                                ↑ 后处理菜单退回 → 分析菜单退回主菜单 → 退出
```

### 输入文件别用 Windows 的 CRLF

包里自带的 `ALIE_isoext.txt` 是 CRLF（`cat -A` 能看到 `^M$`）。直接 `Multiwfn x.fch < ALIE_isoext.txt`
时最后那个 `2\r` 有概率被读成怪东西。本 skill 的输入由脚本现生成，统一 LF。

### `settings.ini` 的 WARNING

在工作目录里跑 Multiwfn 会提示
`"settings.ini" was found neither in current folder nor in the path defined by "Multiwfnpath"`
——它退回了默认设置。脚本因此自动把 `Multiwfnpath` 指向可执行文件所在目录（那里有 `settings.ini`），
保证用户自己的设置生效。

### `OMP_STACKSIZE`

Multiwfn 手册 2.1.2 节要求设 `OMP_STACKSIZE`（默认给 `200M`）。不设时大体系/高质量网格容易栈溢出，
表现是跑到一半 segment fault，容易被误判成"体系太大算不动"。

### 网格质量与扩展距离

`5 → 1 → 2` 里的 `2` 是"中质量网格（约 512000 点，扩展距离 6 Bohr）"。**密度和 ALIE 两块 cube
必须用同一个 quality**，否则 VMD 里 `Volume 1` 着色错位——因为两个 cube 的 origin/spacing 必须一致。

### 0.0005 还是 0.001

教程明确用 **0.0005**：0.001（常规范德华面定义）下 ALIE 的颜色对比度经常差到看不出差异。
但 0.0005 的面更"胖"，小分子（苯）看起来像个球，原子几乎被包住——这是物理，不是 bug。

## VMD

### `display rendermode GLSL` 在无头模式下报错

`vmd -dispdev text` 下会打 `ERROR) Illegal rendering mode: GLSL`。Tachyon 渲染跟 GLSL 无关，
模板里直接删掉这行。

### `display resetview` 会清空 rotate_matrix

顺序必须是 `mol new` → … → `display resetview` → `rotate` → `scale`。反了的话旋转矩阵被重置成单位阵，
渲出来永远是默认朝向。同理 `molinfo set rotate_matrix` 是只读的，改不了。

### `molinfo get rotate_matrix` / `scale_matrix` 多包一层花括号

打印出来是：

```
ALIEVIEW {{1 0 0 0} {0 1 0 0} {0 0 1 0} {0 0 0 1}} | 0.1868 0 0 0 | {0.0027 -0.0659 -0.0045}
```

外层多一层 `{}`、scale 那行是**四个数**（取第一个）。早先按 `{...} {...} {...} {...}` 精确匹配
必然解析失败——现在的做法是整段抓下来再用数字正则解析。`lindex $sm 0 0 0` 才是标量。

### 碳原子的默认颜色是 cyan，和 ALIE 蓝色、和极小点撞色

`color Name C` 返回 `cyan`，VMD 就把碳画成青色，压在蓝色 ALIE 区域里完全分不清。
处理办法是在模板里把 cyan 本身改成灰（`color change rgb cyan 0.6 0.6 0.6`），
同时把表面极小点改用**自定义色槽 32**（青绿 0.1/0.72/0.75），否则改了 cyan 会把极小点一起变灰。

注意：原子看起来仍偏蓝是因为它们在 75% 不透明的蓝色表面里面，透过玻璃材质被染色了——参考图也是这个效果。

### `graphics` 画的图元不进 Tachyon

`graphics top line ...` 在交互窗口能看见，但 `render Tachyon` 导出的场景里没有这些图元。
所以色标条、箭头一律在出图后用 matplotlib 叠，而不是在 VMD 里画。

## 投影换算

- `px_per_A = H × scale_matrix[0][0] / 3`（H = 画布高度像素）。4:3 画布时等于 `W × s / 4`，
  非 4:3 就必须用高度那条。
- 3D→像素：`x = W/2 + (R·(p−c))_x·px_per_A`，`y = H/2 − (R·(p−c))_y·px_per_A`。
  已用 `rotate z by 30` 的苯校准：预测点 (324,428) 采到的正是青绿色极小点。
- 裁切后要减去 crop 的左上角偏移，否则箭头整体偏移（脚本已处理）。

## 色标条

- matplotlib 的 `'bwr'` 与 VMD 的 BWR 同色；但为了与 ESP 技能一致，这里用
  `LinearSegmentedColormap.from_list` 显式给 (0,0,1)-(1,1,1)-(1,0,0) 三个锚点。
- 字号按**图像高度的比例**换算成 pt（`pt = frac × H × 72 / dpi`），换分辨率版式不变；
  写死 pt 会在 2000 px 和 600 px 两种画布上一个太大一个看不清。
- 布局宽度按 H 的倍数给：`gap=0.06H`、`bar_w=0.018H`、`lab_w=0.28H`。
  **`lab_w` 太小会把标题 "ALIE (a.u.)" 裁掉**（右边缘直接没了）——标题是从色带左缘起画的。
- 标签压在彩色表面上时用白描边（`path_effects.withStroke`），比加白底框干净。

## 其它

- **系统 python3 没有 matplotlib**，色标条那步要用 conda `atoms` 环境的 python。
- Tachyon 线程数默认取**物理核心数的一半**（本机 8 核 → 4）：`lscpu -p=CORE,SOCKET | grep -v '^#' | sort -u | wc -l`。
  用 `os.cpu_count()` 会把超线程算进去（16），渲染时间没降多少但机器被占满。
- VMD 启动时的 `libGL.so.1: no version information available` 是 conda 版 VMD 的老毛病，无害。
- 内容贴到画布边缘 = 被裁平。脚本会打警告，`--res` 加大或 `--px-per-A` 调小即可。
- 找现成波函数做测试：`~/soft/Multiwfn/examples/`，其中 `AdNDP/phenanthrene.fch` 正是 514 那篇文章的例子。
