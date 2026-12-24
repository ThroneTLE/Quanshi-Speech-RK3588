#!/bin/bash
# Optional build-only toolkit for this Ubuntu/glibc host. No system changes.
set -euo pipefail
cd "$(dirname "$0")/.lab"
test ! -e cuda || { echo 'Local cuda directory already exists' >&2; exit 1; }
base=https://developer.download.nvidia.com/compute/cuda/redist
curl -fsSL --retry 3 "$base/redistrib_12.9.1.json" -o redistrib.json
echo '8335301010b0023ee1ff61eb11e2600ca62002d76780de4089011ad77e0c7630  redistrib.json' | sha256sum -c -
mkdir -p cuda
for pkg in cuda_nvcc cuda_cccl cuda_cudart cuda_nvtx; do
 read path hash < <(python3 -c "import json;d=json.load(open('redistrib.json'))['$pkg']['linux-x86_64'];print(d['relative_path'],d['sha256'])")
 curl -fsSL --retry 3 "$base/$path" -o "$pkg.tar.xz"
 echo "$hash  $pkg.tar.xz"|sha256sum -c -
 tar -xf $pkg.tar.xz --strip-components=1 -C cuda
done
ln -sf "$PWD"/env/lib/python*/site-packages/nvidia/cublas/include/* cuda/include/
for lib in cublas cublasLt; do ln -sf "$PWD"/env/lib/python*/site-packages/nvidia/cublas/lib/lib$lib.so.12 cuda/lib/lib$lib.so; done
ln -sfn lib cuda/lib64
cuda/bin/nvcc --version
# Match the host glibc declarations; leave global CUDA and system headers alone.
sed -Ei '/^extern .* (sinpi|cospi|rsqrt)f?\(.*\);$/s/;$/ noexcept;/' cuda/include/crt/math_functions.h
