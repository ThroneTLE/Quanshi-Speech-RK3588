#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
for pair in 4:1 4:4 4:8 4:2 2:8 8:8 1:8 12:8 12:1; do
    ./run.sh --verify --threads "${pair%:*}" --batch "${pair#*:}" .lab/src/samples/fleurs-{zh,en,de,fr,es,id,ja,ru}.wav
done
