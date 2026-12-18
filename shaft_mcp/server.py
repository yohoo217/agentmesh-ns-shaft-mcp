"""Local MCP interface to the existing NS-SHAFT simulator."""
import os
import sys
from pathlib import Path
from typing import Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

root = Path(__file__).resolve().parents[1]
repo = Path(os.environ.get('NS_SHAFT_REPO', root / 'simulator')).resolve()
sys.path.insert(0, str(repo))
from ns_shaft_rl.env import ShaftEnv

mcp = FastMCP('ns-shaft-simulator')
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False, idempotentHint=True)


@mcp.tool(annotations=READ_ONLY)
def list_strategies() -> list[str]:
    """List simulator baseline strategies."""
    return ['random', 'rule']


@mcp.tool(annotations=READ_ONLY)
def evaluate_strategy(strategy: Literal['random', 'rule'], episodes: int = Field(default=10, ge=1, le=100), seed: int = Field(default=0, ge=0, le=1000000)) -> dict:
    """Evaluate a baseline on reproducibly seeded simulator episodes, not the web game."""
    rows = []
    for i in range(episodes):
        episode_seed = seed + i
        env = ShaftEnv(seed=episode_seed)
        env.action_space.seed(episode_seed)
        state, _ = env.reset(seed=episode_seed)
        total = 0.0
        for step in range(env.max_steps):
            error = state[5]
            action = env.action_space.sample() if strategy == 'random' else (2 if error > 0.03 else 0 if error < -0.03 else 1)
            state, reward, terminated, truncated, _ = env.step(action)
            total += reward
            if terminated or truncated:
                break
        rows.append({'seed': episode_seed, 'reward': float(total), 'steps': step + 1})
        env.close()
    return {'environment': 'simulator', 'strategy': strategy, 'episodes': episodes, 'seed': seed,
            'mean_reward': sum(r['reward'] for r in rows) / episodes,
            'mean_steps': sum(r['steps'] for r in rows) / episodes, 'runs': rows}


if __name__ == '__main__':
    mcp.run(transport='stdio')
