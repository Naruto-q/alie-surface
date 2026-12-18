#!/usr/bin/env bash
# Multiwfn 附带的 VMDrender_full.bat 的 Linux 版：
# 把 VMD 写出的 vmdscene.dat 交给 Tachyon 渲染成 BMP。
# Windows 原版：tachyon_WIN32.exe vmdscene.dat -format BMP -o full.bmp
#               -trans_raster3d -res 2000 1500 -fullshade -numthreads 4 -aasamples 24
# 本脚本与之等价（Linux 版 tachyon 不支持 -trans_raster3d/-fullshade，去掉即可）。
#
# 用法：./VMDrender_full.sh [场景=vmdscene.dat] [输出=full.bmp] [宽=2000] [高=1500]
# 线程数默认取物理核心数的一半，可用 TACHYON_THREADS 覆盖，抗锯齿用 AASAMPLES 覆盖。
set -uo pipefail

SCENE=${1:-vmdscene.dat}
OUT=${2:-full.bmp}
W=${3:-2000}
H=${4:-1500}

# 物理核心数：去掉超线程
CORES=$(lscpu -p=CORE,SOCKET 2>/dev/null | grep -v '^#' | sort -u | wc -l)
if [ "${CORES:-0}" -lt 1 ]; then
  CORES=$(( $(nproc 2>/dev/null || echo 2) / 2 ))
fi
[ "$CORES" -lt 1 ] && CORES=1
THREADS=${TACHYON_THREADS:-$(( CORES / 2 ))}
[ "$THREADS" -lt 1 ] && THREADS=1

TAC=${TACHYON_BIN:-}
if [ -z "$TAC" ]; then
  VMD=${VMD_BIN:-$(command -v vmd || true)}
  if [ -n "$VMD" ]; then
    for c in "$(dirname "$VMD")/../lib/vmd/tachyon_LINUXAMD64" \
             "$(dirname "$VMD")/tachyon_LINUXAMD64"; do
      [ -x "$c" ] && TAC=$c && break
    done
  fi
fi
if [ -z "$TAC" ]; then
  echo "找不到 Tachyon，请用 TACHYON_BIN 指定（通常在 VMD 的 lib/vmd 下）。" >&2
  exit 1
fi

echo "Tachyon : $TAC"
echo "场景    : $SCENE   输出: $OUT   ${W}x${H}   线程: $THREADS"
"$TAC" "$SCENE" -format BMP -o "$OUT" -res "$W" "$H" \
       -numthreads "$THREADS" -aasamples "${AASAMPLES:-24}"
