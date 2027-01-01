#!/usr/bin/env sh
set -eu
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$DIR"
if [ -x ".venv/bin/python" ]; then
  exec .venv/bin/python -m scroll_annotator "$@"
else
  exec python3 -m scroll_annotator "$@"
fi
