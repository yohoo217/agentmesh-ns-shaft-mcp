"""A small, deterministic NS-SHAFT-like landing environment for learning."""
from __future__ import annotations
import numpy as np

try:
    import gymnasium as gym
    from gymnasium import spaces
except ImportError:  # Friendly fallback for reading the module before install.
    gym = object
    spaces = None


class ShaftEnv(gym.Env):
    """The agent moves left, stays, or moves right to land on descending platforms."""
    metadata = {"render_modes": ["ansi"]}

    def __init__(self, seed: int | None = None, max_steps: int = 120):
        self.action_space = spaces.Discrete(3)
        self.observation_space = spaces.Box(-1.0, 1.0, shape=(6,), dtype=np.float32)
        self.max_steps = max_steps
        self.rng = np.random.default_rng(seed)

    def reset(self, *, seed=None, options=None):
        if seed is not None:
            self.rng = np.random.default_rng(seed)
        self.player_x = 0.0
        self.player_y = 0.0
        self.platform_x = float(self.rng.uniform(-0.65, 0.65))
        self.platform_y = 0.62
        self.speed = 0.0
        self.steps = 0
        return self._obs(), {"platform_x": self.platform_x}

    def _obs(self):
        return np.array([self.player_x, self.player_y, self.speed,
                         self.platform_x, self.platform_y,
                         self.platform_x - self.player_x], dtype=np.float32)

    def step(self, action):
        self.steps += 1
        self.speed = (int(action) - 1) * 0.075
        self.player_x = float(np.clip(self.player_x + self.speed, -1, 1))
        self.player_y += 0.055
        reward = -0.01 - 0.02 * abs(self.platform_x - self.player_x)
        terminated = False
        if self.player_y >= self.platform_y:
            distance = abs(self.platform_x - self.player_x)
            if distance < 0.18:
                reward += 2.0
                self.player_y = self.platform_y - 0.08
                self.platform_y = min(1.0, self.platform_y + 0.27)
                self.platform_x = float(self.rng.uniform(-0.75, 0.75))
                self.player_y = 0.0
            else:
                reward -= 1.0
                terminated = True
        truncated = self.steps >= self.max_steps
        return self._obs(), reward, terminated, truncated, {"distance": abs(self.platform_x - self.player_x)}

    def render(self):
        return f"player x={self.player_x:+.2f}, target x={self.platform_x:+.2f}, y={self.player_y:.2f}"


class ScreenshotToState:
    """Future adapter boundary: image pixels in, normalized state out."""
    def __call__(self, image):
        raise NotImplementedError("Implement vision detection after the simulator lesson.")


class KeyboardBridge:
    """Future adapter boundary: agent action out, game key event in."""
    def send(self, action: int):
        raise NotImplementedError("Implement keyboard control only after simulator validation.")
