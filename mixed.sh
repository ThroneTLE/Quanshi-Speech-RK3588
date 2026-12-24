#!/bin/bash
set -eu
cd "$(dirname "$0")"
files=()
for lang in vi ja ko ar; do
    for length in short long; do
        file="$lang-$length"
        ffmpeg -y -loglevel error -i ".lab/src/samples/$file.wav" -ar 16000 -ac 1 -c:a pcm_s16le ".lab/mix-$file.wav"
        files+=(".lab/mix-$file.wav")
    done
done
./run.sh --batch 4 --fifo --verify "${files[@]}"
./run.sh --batch 4 --verify "${files[@]}"
