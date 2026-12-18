#!/bin/zsh
set -euo pipefail

SCRIPT_DIR=${0:A:h}
cd "$SCRIPT_DIR"

state_dir=.agentmesh
if [[ -f .agentmesh/live-state/mesh.db ]]; then
  state_dir=.agentmesh/live-state
fi
port=${1:-8765}
exec python3 agentmesh.py --home "$state_dir" dashboard --open --port "$port"
