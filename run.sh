#!/bin/bash
set -eu
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/.lab/src/bindings/python/src"
exec .lab/env/bin/python -B resident.py --model .lab/model.gguf --backend cuda --threads 12 --batch 8 "$@"
