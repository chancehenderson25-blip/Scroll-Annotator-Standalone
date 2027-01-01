#!/usr/bin/env sh
set -eu
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$DIR"
if [ -x ".venv/bin/python" ]; then
  exec .venv/bin/python setup_launch.py "$@"
else
  exec python3 setup_launch.py "$@"
fi
