#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.lab"
file=BF16.gguf
sha=155eb3ed6390300c7891edc56cce0c9fb5103a8dcc09a708a2fb7502d99b8a30
if [[ ! -f $file ]]; then
    curl -fL --retry 3 -o "$file.part" "https://huggingface.co/handy-computer/moss-transcribe-diarize-gguf/resolve/main/MOSS-Transcribe-Diarize-$file"
    echo "$sha  $file.part" | sha256sum -c -
    mv "$file.part" "$file"
fi
echo "$sha  $file" | sha256sum -c -
