"""人类行为模拟参数（延迟、随机间隔）。"""

import random
import time

HUMAN_DELAY = (300, 700)
REACTION_TIME = (300, 800)
SHORT_DELAY = (100, 300)


def sleep_random(min_ms: int, max_ms: int) -> None:
    """随机延迟。"""
    if max_ms <= min_ms:
        time.sleep(min_ms / 1000.0)
        return
    delay = random.randint(min_ms, max_ms) / 1000.0
    time.sleep(delay)


def navigation_delay() -> None:
    """页面导航后的随机等待。"""
    sleep_random(1000, 2500)
