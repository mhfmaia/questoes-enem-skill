#!/bin/zsh
# Abre o painel "matheusmaia questões" (dois cliques no Finder).
DIR="$(cd "$(dirname "$0")" && pwd)"
if ! lsof -iTCP:8789 -sTCP:LISTEN >/dev/null 2>&1; then
  nohup python3 "$DIR/server.py" >/tmp/matheusmaia-questoes.log 2>&1 &
  sleep 1
fi
open "http://localhost:8789"
