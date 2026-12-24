#!/bin/bash
set -eu
root="$(cd "$(dirname "$0")" && pwd)"
export PYTHONPATH="$root/.lab/src/bindings/python/src"
if [[ $(cat /sys/devices/system/cpu/cpu0/topology/thread_siblings_list 2>/dev/null) == 0-1 ]] && grep -q i9-13900HX /proc/cpuinfo && [[ ${PIN_P_CORES:-1} == 1 ]]; then
    taskset -pc 0-15 $$ >/dev/null || true
fi
exec "$root/.lab/env/bin/python" -B "$root/single.py" --model "$root/.lab/model.gguf" "$@"
