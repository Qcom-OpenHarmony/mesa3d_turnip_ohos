#!/usr/bin/env bash
# Cross-compile upstream Mesa Turnip (Adreno 840 / Gen 8 Vulkan 1.4 ICD, KGSL KMD)
# for OpenHarmony 7.0 (arm64 / musl) on remote dev server.
#
# Full Open-Source GPU Stack on OnePlus Pad 3 Pro (SM8850):
#   ArkUI / RenderService
#     -> OH7 third_party/mesa3d (libEGL_mesa.so + Gallium Zink GLES 3.2)
#     -> OH7 vulkan-loader (libvulkan.so)
#     -> Upstream Mesa Turnip (libvulkan_freedreno.so, -Dfreedreno-kmds=kgsl)
#     -> /dev/kgsl-3d0 (Adreno 840v2)
set -euo pipefail

OHOS_ROOT="${OHOS_ROOT:-/home/ohctf/qcom_oplus_oh7}"
PORT_WORK="${PORT_WORK:-/home/ohctf/port_work}"
MESA_SRC="${MESA_SRC:-${PORT_WORK}/mesa_src_upstream}"
BUILD_DIR="${PORT_WORK}/build_turnip_ohos"
OUT_DIR="${PORT_WORK}/out_turnip_ohos"

CLANG_BIN="${OHOS_ROOT}/prebuilts/clang/ohos/linux-x86_64/llvm/bin"
NINJA_BIN="${OHOS_ROOT}/prebuilts/build-tools/linux-x86/bin/ninja"
PY_BIN="${OHOS_ROOT}/prebuilts/python/linux-x86/current/bin/python3"
SYSROOT="${OHOS_ROOT}/out/pad3pro/obj/third_party/musl"
export PYTHONPATH="${PORT_WORK}/py_tools:${PYTHONPATH:-}"
mkdir -p "${PORT_WORK}/py_tools/bin"
GLSLANG_SRC="${OHOS_ROOT}/prebuilts/ohos-sdk/linux/26.0.0/toolchains/glslang_validator"
if [ -x "$GLSLANG_SRC" ]; then
    ln -sf "$GLSLANG_SRC" "${PORT_WORK}/py_tools/bin/glslangValidator"
fi
export PATH="${PORT_WORK}/py_tools/bin:$(dirname "$NINJA_BIN"):${PATH}"
MESON_CMD=("$PY_BIN" -m mesonbuild.mesonmain)

if [ ! -d "$MESA_SRC/.git" ]; then
    echo "==> Cloning upstream Mesa (main, shallow) for Adreno 840 (a840) Turnip..."
    git clone --depth=1 https://gitlab.freedesktop.org/mesa/mesa.git "$MESA_SRC"
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "==> Applying OpenHarmony 7.0 VK_OHOS_native_buffer + VK_OHOS_external_memory patches..."
"$PY_BIN" "${SCRIPT_DIR}/apply_ohos_turnip_patch.py" "$MESA_SRC"

mkdir -p "$BUILD_DIR" "$OUT_DIR" "${BUILD_DIR}/zlib_build" "${BUILD_DIR}/pkgconfig"

echo "==> Building static libz.a from OHOS third_party/zlib for self-contained Turnip..."
ZLIB_SRC="${OHOS_ROOT}/third_party/zlib"
ZLIB_OBJS=()
for zf in adler32.c compress.c crc32.c deflate.c gzclose.c gzlib.c gzread.c gzwrite.c \
          infback.c inffast.c inflate.c inftrees.c trees.c uncompr.c zutil.c; do
    obj="${BUILD_DIR}/zlib_build/${zf%.c}.o"
    if [ ! -f "$obj" ]; then
        "${CLANG_BIN}/clang" --target=aarch64-linux-ohos --sysroot="${SYSROOT}" \
            -D__MUSL__ -D__OHOS__ -O2 -fPIC -DZ_HAVE_UNISTD_H \
            -I"${ZLIB_SRC}" -c "${ZLIB_SRC}/${zf}" -o "$obj"
    fi
    ZLIB_OBJS+=("$obj")
done
"${CLANG_BIN}/llvm-ar" rcs "${BUILD_DIR}/zlib_build/libz.a" "${ZLIB_OBJS[@]}"

cat > "${BUILD_DIR}/pkgconfig/zlib.pc" <<EOF
prefix=${BUILD_DIR}/zlib_build
libdir=${BUILD_DIR}/zlib_build
includedir=${ZLIB_SRC}

Name: zlib
Description: zlib compression library (OHOS static)
Version: 1.3.1
Libs: -L\${libdir} -lz
Cflags: -I\${includedir}
EOF

export PKG_CONFIG_LIBDIR="${BUILD_DIR}/pkgconfig"
export PKG_CONFIG_PATH="${BUILD_DIR}/pkgconfig"

CROSS_FILE="${BUILD_DIR}/ohos_arm64_cross.ini"
cat > "$CROSS_FILE" <<EOF
[binaries]
c = '${CLANG_BIN}/clang'
cpp = '${CLANG_BIN}/clang++'
ar = '${CLANG_BIN}/llvm-ar'
strip = '${CLANG_BIN}/llvm-strip'
pkg-config = 'pkg-config'

[built-in options]
c_args = ['--target=aarch64-linux-ohos', '--sysroot=${SYSROOT}', '-I${ZLIB_SRC}', '-D__MUSL__', '-D__OHOS__', '-DVK_USE_PLATFORM_OHOS', '-O2', '-fPIC']
cpp_args = ['--target=aarch64-linux-ohos', '--sysroot=${SYSROOT}', '-I${ZLIB_SRC}', '-D__MUSL__', '-D__OHOS__', '-DVK_USE_PLATFORM_OHOS', '-O2', '-fPIC']
c_link_args = ['--target=aarch64-linux-ohos', '--sysroot=${SYSROOT}', '-L${BUILD_DIR}/zlib_build', '-fuse-ld=lld']
cpp_link_args = ['--target=aarch64-linux-ohos', '--sysroot=${SYSROOT}', '-L${BUILD_DIR}/zlib_build', '-fuse-ld=lld']

[host_machine]
system = 'linux'
cpu_family = 'aarch64'
cpu = 'armv8-a'
endian = 'little'
EOF

echo "==> Configuring Mesa Turnip (Adreno 840, KGSL backend) for OHOS arm64..."
"${MESON_CMD[@]}" setup "${BUILD_DIR}/meson" "$MESA_SRC" \
    --cross-file "$CROSS_FILE" \
    --prefix "$OUT_DIR" \
    -Dbuildtype=release \
    -Dplatforms= \
    -Dvulkan-drivers=freedreno \
    -Dfreedreno-kmds=kgsl \
    -Dgallium-drivers= \
    -Degl=disabled \
    -Dgles1=disabled \
    -Dgles2=disabled \
    -Dopengl=false \
    -Dglx=disabled \
    -Dllvm=disabled \
    -Dshared-llvm=disabled \
    -Dzstd=disabled \
    -Dzlib=enabled \
    -Dshader-cache=enabled \
    -Dexpat=disabled \
    -Dxmlconfig=disabled \
    -Dcpp_rtti=false \
    --wipe

echo "==> Building libvulkan_freedreno.so..."
"$NINJA_BIN" -C "${BUILD_DIR}/meson" -j16 src/freedreno/vulkan/libvulkan_freedreno.so
cp -v "${BUILD_DIR}/meson/src/freedreno/vulkan/libvulkan_freedreno.so" "${OUT_DIR}/libvulkan_freedreno.so"
echo "==> Done: ${OUT_DIR}/libvulkan_freedreno.so"
