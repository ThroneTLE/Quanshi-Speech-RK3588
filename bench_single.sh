#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
dir=.lab/src/samples
ffmpeg -loglevel error -y -i "$dir/zh-long.wav" -ar 16000 -ac 1 -c:a pcm_s16le .lab/whole.wav
ffmpeg -loglevel error -y -i .lab/whole.wav -t 15 .lab/test15.wav
ffmpeg -loglevel error -y -ss 15 -i .lab/whole.wav .lab/test16.wav
for name in zh-short fleurs-zh; do
    ffmpeg -loglevel error -y -i "$dir/$name.wav" -ar 16000 -ac 1 -c:a pcm_s16le ".lab/$name.wav"
done
exec ./single.sh --bench 20 "$@" .lab/{test15,test16,zh-short,fleurs-zh}.wav
