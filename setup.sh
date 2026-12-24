#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p .lab
cd .lab
if [[ ! -d src ]]; then
    git clone --depth 1 --branch v0.4.2 https://github.com/handy-computer/transcribe.cpp.git src
fi
test "$(git -C src rev-parse HEAD)" = 275cd50d2c4104c204009a197ac091b9687668e5
python3 -m venv --system-site-packages env
env/bin/python -m pip install numpy https://github.com/handy-computer/transcribe.cpp/releases/download/v0.4.2/transcribe_cpp_native_cu12-0.4.2-py3-none-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl
if [[ ! -f model.gguf ]]; then
    curl -fL --retry 3 -o model.gguf.part https://huggingface.co/handy-computer/moss-transcribe-diarize-gguf/resolve/main/MOSS-Transcribe-Diarize-Q8_0.gguf
    mv model.gguf.part model.gguf
fi
echo '6bc3afe18c18ceec90f8c7e22300942db27ff0549c08f8e864f7168866445944  model.gguf' | sha256sum -c -

../setup_bf16.sh
