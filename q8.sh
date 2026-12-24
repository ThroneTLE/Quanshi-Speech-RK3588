#!/bin/bash
set -eu
root="$(cd "$(dirname "$0")" && pwd)"
exec "$root/single.sh" --model "$root/.lab/model.gguf" "$@"
