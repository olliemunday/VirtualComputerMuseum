#!/bin/sh
# Build the page and serve it: http://localhost:5173 (--port / --bind to change). `./run.sh dev` rebuilds on change.
set -e
cd "$(dirname "$0")"
cargo build --release -q --manifest-path server/Cargo.toml
if [ "$1" = "dev" ]; then
  shift
  ./build.sh watch & watcher=$!
  trap 'kill $watcher 2>/dev/null' EXIT INT TERM
  sleep 1
else
  ./build.sh >/dev/null
fi
server/target/release/computeum-server --root . "$@"
