#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.lab"
file=Q4_K_M.gguf
sha=f582b83a60a9b85212c84117b3516882340dee4de1ce2d817b32a333e89f60b4
if [[ ! -f $file ]]; then
    curl -fL --retry 3 -o "$file.part" "https://huggingface.co/handy-computer/moss-transcribe-diarize-gguf/resolve/main/MOSS-Transcribe-Diarize-$file"
    echo "$sha  $file.part" | sha256sum -c -
    mv "$file.part" "$file"
fi
echo "$sha  $file" | sha256sum -c -
