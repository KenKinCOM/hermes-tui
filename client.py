"""JSON-RPC 2.0 client for Hermes TUI Gateway.
Spawns the gateway subprocess, sends requests, receives responses
and event pushes over stdin/stdout.
"""

import asyncio
import json
import os
from pathlib import Path
from typing import Any, Callable


class GatewayError(RuntimeError):
    def __init__(self, code: int, message: str) -> None:
        self.code = code
        super().__init__(message)


class GatewayClient:
    """Manages a Hermes gateway subprocess and JSON-RPC 2.0 communication."""

    def __init__(self) -> None:
        self.proc: asyncio.subprocess.Process | None = None
        self._pending: dict[int, asyncio.Future] = {}
        self._event_handlers: dict[str, list[Callable]] = {}
        self._reader_task: asyncio.Task | None = None
        self._seq = 0
        self._connected = asyncio.Event()

    async def start(self) -> None:
        """Spawn the Hermes gateway subprocess and wait for ready."""
        hermes_home = Path.home() / ".hermes" / "hermes-agent"
        python = str(hermes_home / "venv" / "bin" / "python3")

        env = os.environ.copy()
        env["PYTHONPATH"] = str(hermes_home)
        for key in list(env.keys()):
            if key.startswith("PYTHON") and key != "PYTHONPATH":
                del env[key]
        env["PYTHONUNBUFFERED"] = "1"

        self.proc = await asyncio.create_subprocess_exec(
            python, "-m", "tui_gateway.entry",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=str(hermes_home),
            env=env,
        )

        self._reader_task = asyncio.create_task(self._reader())

        # Wait for gateway.ready event
        await asyncio.wait_for(self._connected.wait(), timeout=15)

    async def _reader(self) -> None:
        """Read JSON-RPC frames from gateway stdout."""
        assert self.proc and self.proc.stdout
        while True:
            line = await self.proc.stdout.readline()
            if not line:
                break
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue

            msg_id = msg.get("id")
            if msg_id is not None:
                future = self._pending.pop(msg_id, None)
                if future and not future.done():
                    if "error" in msg:
                        e = msg["error"]
                        future.set_exception(
                            GatewayError(e.get("code", 0), e.get("message", "unknown"))
                        )
                    else:
                        future.set_result(msg.get("result", {}))
            else:
                params = msg.get("params", {})
                event_type = params.get("type", "")
                # gateway.ready signals the gateway is ready for requests
                if event_type == "gateway.ready":
                    self._connected.set()
                if event_type:
                    for handler in self._event_handlers.get(event_type, []):
                        handler(params)

    async def call(self, method: str, params: dict | None = None) -> dict:
        """Send a JSON-RPC request and await the response."""
        await self._connected.wait()
        self._seq += 1
        rid = self._seq
        future: asyncio.Future = asyncio.get_event_loop().create_future()
        self._pending[rid] = future
        payload = {
            "jsonrpc": "2.0",
            "id": rid,
            "method": method,
            "params": params or {},
        }
        assert self.proc and self.proc.stdin
        self.proc.stdin.write((json.dumps(payload) + "\n").encode())
        await self.proc.stdin.drain()
        return await future

    def on(self, event_type: str, handler: Callable) -> None:
        """Register an event handler for push events."""
        self._event_handlers.setdefault(event_type, []).append(handler)

    def off(self, event_type: str, handler: Callable) -> None:
        """Remove an event handler."""
        handlers = self._event_handlers.get(event_type, [])
        if handler in handlers:
            handlers.remove(handler)

    async def stop(self) -> None:
        """Shut down the gateway subprocess."""
        if self._reader_task:
            self._reader_task.cancel()
        if self.proc and self.proc.returncode is None:
            try:
                self.proc.terminate()
                await asyncio.wait_for(self.proc.wait(), timeout=5)
            except (asyncio.TimeoutError, ProcessLookupError):
                try:
                    self.proc.kill()
                    await self.proc.wait()
                except ProcessLookupError:
                    pass
