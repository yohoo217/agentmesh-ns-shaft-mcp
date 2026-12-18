from .env import ShaftEnv


def random_episode(seed=0):
    env = ShaftEnv(seed=seed)
    state, _ = env.reset()
    total = 0.0
    for _ in range(env.max_steps):
        state, reward, done, truncated, _ = env.step(env.action_space.sample())
        total += reward
        if done or truncated:
            break
    return total


def rule_episode(seed=0):
    env = ShaftEnv(seed=seed)
    state, _ = env.reset()
    total = 0.0
    for _ in range(env.max_steps):
        error = state[5]
        action = 2 if error > 0.03 else 0 if error < -0.03 else 1
        state, reward, done, truncated, _ = env.step(action)
        total += reward
        if done or truncated:
            break
    return total
