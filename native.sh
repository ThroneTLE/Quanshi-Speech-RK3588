#!/bin/bash
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
lab="$root/.lab"
export TRANSCRIBE_LIBRARY="$lab/sm120/src/libtranscribe.so"
test -f "$TRANSCRIBE_LIBRARY" || { echo "Build with ./build_sm120.sh first" >&2; exit 1; }
libs=("$lab"/env/lib/python*/site-packages/nvidia)
export LD_LIBRARY_PATH="$lab/sm120/ggml/src/ggml-cuda:$lab/sm120/ggml/src:${libs[0]}/cublas/lib:${libs[0]}/cuda_runtime/lib:$lab/cuda/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$root/single.sh" "$@"
