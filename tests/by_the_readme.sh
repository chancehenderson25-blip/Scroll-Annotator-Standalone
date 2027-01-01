#!/bin/sh
# Installs and starts the app in an empty folder by the README's own commands, word for word:
#   sh tests/by_the_readme.sh linux FOLDER
# The name is that of the comment above the commands in README.md. It doesn't come back: the last command is the running app.
set -e
steps=$(sed -n "/^<!-- $1 -->/,/^\`\`\`\$/p" "$(dirname "$0")/../README.md" | grep -v -e '^<!--' -e '^```')
[ -n "$steps" ] || { echo "There is no $1 in README.md"; exit 1; }
mkdir -p "$2"
cd "$2"
printf 'set -ex\n%s\n' "$steps" > steps.sh
exec sh steps.sh
