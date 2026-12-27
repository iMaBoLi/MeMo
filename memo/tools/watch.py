"""Keep an eye on the screen cheaply: compare tiny pictures of it while something runs.

A sample is a small grey thumbnail, so watching costs little. The model is only given a
new full picture once the screen has stopped changing and differs from the last one.
Nothing is sampled while MeMo is idle.
"""

import asyncio
from collections.abc import Callable

from memo.tools import control

SIZE = (96, 54)
NOISE = 24  # grey levels; smaller differences are compression and antialiasing
# The share of changed pixels that counts: a blinking cursor or a clock stays below it.
CHANGED = 0.004
SETTLE_INTERVAL = 0.2
FIRST_LOOK = 0.1  # after an action, before the first sample
QUICK_INTERVAL = 0.06
STILL = 2  # samples in a row without a change that count as settled
SLOWEST_INTERVAL = 1.0

Sample = Callable[[], bytes]


def grab() -> bytes:
    """The chosen monitor as a tiny grey picture."""
    from PIL import Image

    image = control.grab()  # kept, so the picture for the model need not be taken again
    return image.resize(SIZE, Image.Resampling.BILINEAR, reducing_gap=2).convert("L").tobytes()


def changed(before: bytes, after: bytes) -> bool:
    if len(before) != len(after):
        return True
    different = sum(abs(a - b) > NOISE for a, b in zip(before, after, strict=True))
    return different > len(before) * CHANGED


async def settled(sample: Sample = grab, limit: float = 4, interval: float = QUICK_INTERVAL):
    """Wait until the screen stops moving (or the limit passes) and return how it looks."""
    loop = asyncio.get_running_loop()
    end = loop.time() + limit
    await asyncio.sleep(min(FIRST_LOOK, limit))  # give the last action a moment to show
    last = await asyncio.to_thread(sample)
    still = 0
    while still < STILL and loop.time() < end:
        await asyncio.sleep(interval)
        now = await asyncio.to_thread(sample)
        still = 0 if changed(last, now) else still + 1
        last = now
    return last


async def until_changed(
    seconds: float, sample: Sample = grab, interval: float = SETTLE_INTERVAL
) -> bool:
    """Watch until the screen changes; look less often the longer nothing happens."""
    loop = asyncio.get_running_loop()
    end = loop.time() + seconds
    first = await asyncio.to_thread(sample)
    while (left := end - loop.time()) > 0:
        await asyncio.sleep(min(interval, left))
        interval = min(interval * 1.5, SLOWEST_INTERVAL)
        control.check_takeover()
        if changed(first, await asyncio.to_thread(sample)):
            return True
    return False
