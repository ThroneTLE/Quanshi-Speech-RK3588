#!/bin/bash
# Run after setup.sh. Requires GCC 13, Ninja, CMake and a Linux x86-64 CUDA 12.9 toolkit.
set -euo pipefail
cd "$(dirname "$0")/.lab"
test "$(git -C src rev-parse HEAD)" = 275cd50d2c4104c204009a197ac091b9687668e5
if ! git -C src apply --reverse --check ../../sm120.patch 2>/dev/null; then
    git -C src apply --check ../../sm120.patch
    git -C src apply ../../sm120.patch
fi
export CUDA_HOME="${CUDA_HOME:-$PWD/cuda}"
export PATH="$CUDA_HOME/bin:$PATH" CC=gcc-13 CXX=g++-13
cmake -S src -B sm120 -G Ninja -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-13 \
  -DCUDAToolkit_ROOT="$CUDA_HOME" -DTRANSCRIBE_CUDA=ON -DTRANSCRIBE_BUILD_SHARED=ON \
  -DTRANSCRIBE_BUILD_TESTS=OFF -DTRANSCRIBE_BUILD_EXAMPLES=OFF -DCMAKE_CUDA_ARCHITECTURES=120-real \
  -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA_GRAPHS=ON -DGGML_CUDA_FA_ALL_QUANTS=OFF \
  -DGGML_CUDA_COMPRESSION_MODE=none
nice -n 10 cmake --build sm120 --target transcribe -j "${JOBS:-5}"
