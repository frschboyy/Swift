"""Stop, and the owner's hands: checked before every action and while one runs.

**Swift's own input can't count as the owner's**, because the driver never makes any: it works through UI Automation
and messages posted to the window, which Windows doesn't count as input. Nothing else in Swift types while a screen
step runs (``_one_writer``). So any new input is the owner's (or another program's).

A press, click or scroll counts at once; moving the mouse only past ``MOVED`` pixels from where it rested, so a
shaken desk doesn't (rule from Mikuda's docs/describe/safety.md, §3). The click that approved a card doesn't count
either: ``settle`` waits for the hand to rest first.
shortcut: a press in the same 20 ms as a tiny mouse move is missed, and a program that fakes input looks like the owner;
raw input devices would tell them apart.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Any

from swift.screen.driver import Driver
from swift.workflows.scope import RunScope

MOVED = 6
POLL_S = 0.02
QUIET_S = 0.3
SETTLE_S = 2.5

Input = tuple[int, tuple[int, int]]  # ``Desktop.owner_input``: the last input's tick, the pointer


class Stopped(Exception):
    """The run was stopped."""


class Touched(Exception):
    """The owner used the mouse or keyboard. ``during``: while an action was under way, so it may be half done."""

    def __init__(self, during: bool) -> None:
        super().__init__()
        self.during = during


class Hands:
    def __init__(self, read: Callable[[], Awaitable[Input]], scope: RunScope) -> None:
        self.read, self.scope = read, scope
        self.rest: Input | None = None  # where the hands rested; None: not settled, so nothing may act

    async def settle(self) -> bool:
        """Wait for the hands to rest. False: they're still busy, so Swift doesn't start."""
        last, since, end = await self.read(), time.monotonic(), time.monotonic() + SETTLE_S
        while time.monotonic() - since < QUIET_S:
            self.stop_check()
            if time.monotonic() > end:
                return False
            await asyncio.sleep(POLL_S)
            if (now := await self.read()) != last:
                last, since = now, time.monotonic()
        self.rest = last
        return True

    def stop_check(self) -> None:
        if self.scope.stopping:
            raise Stopped

    async def check(self, during: bool = False) -> None:
        self.stop_check()
        assert self.rest is not None
        tick, (x, y) = await self.read()
        before, (rx, ry) = self.rest
        if tick == before:
            return
        moved = max(abs(x - rx), abs(y - ry))
        if 0 < moved <= MOVED:
            self.rest = (tick, (rx, ry))  # the shake is forgiven, the place isn't moved: slow drift still adds up
            return
        raise Touched(during)

    async def guard(self, driver: Driver, op: str, **args: Any) -> dict[str, Any]:
        """One action. A stop or a touch while it runs kills the helper, so it goes no further."""
        await self.check()
        call = asyncio.ensure_future(driver.call(op, **args))
        try:
            while not (await asyncio.wait({call}, timeout=POLL_S))[0]:
                await self.check(during=True)
            return call.result()
        except BaseException:
            if not call.done():
                driver.kill()
                call.cancel()
                await asyncio.gather(call, return_exceptions=True)
            raise
