#!/usr/bin/env bash
# ALIE 着色的分子表面图 —— Multiwfn 计算部分（Linux 版 ALIE_isoext.bat）
#
# Windows 原版的流程是：双击 .bat -> 调 Multiwfn -> 把 avglocion.cub / density.cub /
# surfanalysis.pdb 用 move 搬到 VMD 目录 -> 手动开 VMD 输入 source ALIE.vmd。
# Linux 版只做计算：三个文件原地生成，不需要搬来搬去（VMD 用绝对路径读就行）。
#
# 用法：./alie_calc.sh <波函数文件> [等值面值=0.0005] [网格质量=2]
#   例：./alie_calc.sh benzene.fchk
#       ./alie_calc.sh c18.fchk 0.001 3
set -uo pipefail

WFN=${1:?用法: alie_calc.sh <波函数文件> [等值面值=0.0005] [网格质量=2]}
ISO=${2:-0.0005}
QUALITY=${3:-2}

MW=${MULTIWFN_BIN:-}
if [ -z "$MW" ]; then
  if command -v Multiwfn >/dev/null 2>&1; then
    MW=$(command -v Multiwfn)
  elif [ -x "$HOME/soft/Multiwfn/Multiwfn" ]; then
    MW=$HOME/soft/Multiwfn/Multiwfn
  else
    echo "找不到 Multiwfn，请用 MULTIWFN_BIN 指定可执行文件。" >&2
    exit 1
  fi
fi

WFN=$(readlink -f "$WFN")
DIR=$(dirname "$WFN")
cd "$DIR" || exit 1

# 与 ALIE_isoext.txt 完全等价，末尾的 -1 -1 q 让 Multiwfn 干净退出
# （原版 .txt 到最后一个 2 就 EOF，Linux 下会打一串 forrtl severe(24)，结果其实没问题）
printf '%s\n' 5 1 "$QUALITY" 2 0 5 18 "$QUALITY" 2 0 \
               12 1 1 "$ISO" 2 2 0 2 -1 -1 q > _alie_in.txt

echo "Multiwfn: $MW"
echo "波函数  : $WFN"
echo "等值面  : $ISO a.u.   网格质量: $QUALITY"
OMP_STACKSIZE=${OMP_STACKSIZE:-200M} "$MW" "$WFN" < _alie_in.txt > alie_out.txt 2>&1
STATUS=$?

for f in density.cub avglocion.cub surfanalysis.pdb; do
  if [ ! -s "$f" ]; then
    echo "失败：没有生成 $f，看 alie_out.txt 的最后 30 行。" >&2
    tail -30 alie_out.txt >&2
    exit 1
  fi
done

echo
echo "已生成（在 $DIR）：density.cub  avglocion.cub  surfanalysis.pdb"
echo "日志：$DIR/alie_out.txt  (Multiwfn 退出码 $STATUS，为 0 表示正常)"
echo
grep -E "Global surface (minimum|maximum)|Minimal value|Maximal value|Average value|number of surface (minima|maxima)" alie_out.txt
echo
echo "下一步："
echo "  1) 想要一键出图（自动定色标、裁白边、可选刻度条）："
echo "     python <skill>/scripts/make_alie.py $WFN --colorbar -o out/"
echo "  2) 想自己在 VMD 里看：把 <skill>/tpl/ALIE.vmd 复制到当前目录，"
echo "     把 __ISO__/__LOW__/__HIGH__ 换成上面的 Iso 与 ALIE 最小/最大值（a.u.），"
echo "     然后 vmd -e ALIE.vmd，或在 VMD 命令行里 source ALIE.vmd。"
