"""Talking to the helper process (``host.py``), and killing it: that is how a stop reaches an action already under way."""

from __future__ import annotations

import asyncio
import contextlib
import json
import subprocess
from pathlib import Path
from typing import Any, Protocol

from loguru import logger

from swift.desktop.base import DesktopError

CALL_TIMEOUT_S = 10.0
MAX_REPLY = 8 * 1024 * 1024


class Driver(Protocol):
    async def start(self) -> None:
        """Have it running before it's needed. It looks at nothing."""
        ...

    async def call(self, op: str, **args: Any) -> dict[str, Any]: ...

    def kill(self) -> None:
        """End it now, whatever it is doing. The next call starts a new one."""
        ...


class HelperDriver:
    def __init__(self, python: str) -> None:
        self.python = python
        self._proc: asyncio.subprocess.Process | None = None
        self._turn = asyncio.Lock()

    async def start(self) -> None:
        # shortcut: at Swift's start only; after a stop the next request pays the 0.7 s, upgrade if that's felt.
        async with self._turn:
            try:
                self._proc = self._proc or await self._start()
            except OSError as exc:  # only costs speed: the first call tries again, and says why
                logger.warning("screen helper didn't start", error=type(exc).__name__)

    async def call(self, op: str, **args: Any) -> dict[str, Any]:
        async with self._turn:
            try:
                proc = self._proc or await self._start()
                assert proc.stdin is not None and proc.stdout is not None
                proc.stdin.write(json.dumps({"op": op, **args}).encode() + b"\n")
                line = await asyncio.wait_for(proc.stdout.readline(), CALL_TIMEOUT_S)
                if not line:
                    raise DesktopError("Swift's screen helper stopped.", "", reason="screen_helper_ended")
                return json.loads(line)
            except OSError as exc:
                self.kill()
                raise DesktopError("Swift's screen helper couldn't start or answer.", "Check desktop.screen_control_python "
                                   "in config.yaml.", reason=type(exc).__name__) from None
            except TimeoutError:
                self.kill()
                raise DesktopError("That window didn't answer in time.", "", reason="screen_timeout") from None
            except BaseException:  # cancelled mid-call: a late reply must never answer the next call
                self.kill()
                raise

    async def _start(self) -> asyncio.subprocess.Process:
        self._proc = await asyncio.create_subprocess_exec(
            self.python, "-I", str(Path(__file__).with_name("host.py")), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), limit=MAX_REPLY)
        return self._proc

    def kill(self) -> None:
        proc, self._proc = self._proc, None
        if proc is not None:
            with contextlib.suppress(ProcessLookupError):
                proc.kill()
