"""Main three-column screen for Hermes TUI."""

from __future__ import annotations

import asyncio
from typing import Any

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Header, Footer, Input, ListView

from client import GatewayClient
from screens.session_sidebar import SessionSidebar
from screens.chat_panel import ChatPanel
from screens.global_view import GlobalView


class MainScreen(Screen):
    """Three-column layout: sessions | chat+tiers | global."""

    BINDINGS = [
        ("ctrl+q", "quit", "Quit"),
        ("ctrl+l", "toggle_sidebar", "Toggle sidebar"),
        ("ctrl+r", "toggle_global", "Toggle global view"),
        ("f5", "refresh_sessions", "Refresh"),
        ("escape", "focus_input", "Focus input"),
        ("tab", "focus_sidebar", "Focus sidebar"),
    ]

    def __init__(self, gw: GatewayClient) -> None:
        super().__init__()
        self.gw = gw
        self._current_session_id: str = ""
        # Prevents race conditions when user rapidly switches sessions
        self._switch_lock = asyncio.Lock()

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal(id="main-layout"):
            yield SessionSidebar()
            with Vertical(id="center-column"):
                yield ChatPanel()
                yield Input(
                    placeholder="❯ 输入消息...",
                    id="chat-input",
                )
            yield GlobalView()
        yield Footer()

    def on_mount(self) -> None:
        """Set up event handlers and load initial data."""
        self.gw.on("message.delta", lambda p: self.app.call_later(self._on_message_delta, p))
        self.gw.on("message.complete", lambda p: self.app.call_later(self._on_message_complete, p))
        self.gw.on("message.start", lambda p: self.app.call_later(self._on_message_start, p))
        self.gw.on("thinking.delta", lambda p: self.app.call_later(self._on_thinking_delta, p))
        self.gw.on("reasoning.delta", lambda p: self.app.call_later(self._on_reasoning_delta, p))
        self.gw.on("session.info", lambda p: self.app.call_later(self._on_session_info, p))

        chat = self.query_one(ChatPanel)
        chat.add_message("system", "[bold #B8860B]Hermes TUI[/] — [dim]Three-column session manager[/]\n[*] Ctrl+Q quit | F5 refresh | Tab select sidebar\n[*] Type a message below to start a conversation")

        self.set_interval(10, self._refresh_sidebar)
        asyncio.create_task(self._initial_load())
        self.query_one("#chat-input").focus()

    def on_session_sidebar_session_selected(self, event: SessionSidebar.SessionSelected) -> None:
        """Handle session selection from sidebar."""
        asyncio.create_task(self._resume_session(event.session_id))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Handle user message submission."""
        text = event.value.strip()
        if not text:
            return
        input_w = self.query_one("#chat-input")
        input_w.value = ""
        input_w.disabled = True
        chat = self.query_one(ChatPanel)
        chat.add_message("user", text)
        asyncio.create_task(self._send_message(text))

    async def _send_message(self, text: str) -> None:
        """Send a message to the current session."""
        try:
            if not self._current_session_id:
                result = await self.gw.call("session.create", {"prompt": text})
                self._current_session_id = result.get("session_id", "")
                sidebar = self.query_one(SessionSidebar)
                sidebar.set_current(self._current_session_id)
                chat = self.query_one(ChatPanel)
                info = result.get("info", {})
                if info.get("system_prompt"):
                    chat.set_system_prompt(info["system_prompt"])
                cv = self.query_one(GlobalView)
                cv.update_info(info)
                asyncio.create_task(self._refresh_sidebar())

            await self.gw.call("prompt.submit", {
                "session_id": self._current_session_id,
                "text": text,
            })
        except Exception as e:
            chat = self.query_one(ChatPanel)
            chat.add_message("system", f"[red]Error: {e}[/]")
        finally:
            self.query_one("#chat-input").disabled = False
            self.query_one("#chat-input").focus()

    async def _initial_load(self) -> None:
        """Load sessions and auto-select most recent."""
        try:
            sessions = await self.gw.call("session.list", {"limit": 50})
            s_list = sessions.get("sessions", [])
            sidebar = self.query_one(SessionSidebar)
            sidebar.update_sessions(s_list)

            if s_list:
                sid = s_list[0].get("id", "")
                if sid:
                    await self._resume_session(sid)
        except Exception as e:
            chat = self.query_one(ChatPanel)
            chat.add_message("system", f"[red]Load error: {e}[/]")

    async def _refresh_sidebar(self) -> None:
        """Periodically refresh the session list."""
        try:
            sessions = await self.gw.call("session.list", {"limit": 50})
            sidebar = self.query_one(SessionSidebar)
            sidebar.update_sessions(sessions.get("sessions", []))
        except Exception:
            pass

    async def _resume_session(self, session_id: str) -> None:
        """Switch the active session — serialized via _switch_lock."""
        async with self._switch_lock:
            try:
                result = await asyncio.wait_for(
                    self.gw.call("session.resume", {"session_id": session_id}),
                    timeout=10,
                )
                self._current_session_id = result.get("session_id", session_id)
                sidebar = self.query_one(SessionSidebar)
                sidebar.set_current(session_id)
                self.query_one("#chat-input").focus()

                chat = self.query_one(ChatPanel)
                chat.clear()
                info = result.get("info", {})
                if info.get("system_prompt"):
                    chat.set_system_prompt(info["system_prompt"])

                cv = self.query_one(GlobalView)
                cv.update_info(info)

                hist = await asyncio.wait_for(
                    self.gw.call("session.history", {
                        "session_id": self._current_session_id,
                    }),
                    timeout=10,
                )
                for msg in hist.get("messages", []):
                    role = msg.get("role", "")
                    text = msg.get("content", msg.get("text", "")) or ""
                    if role == "system":
                        chat.set_system_prompt(str(text))
                    elif role in ("user", "assistant"):
                        chat.add_message(role, str(text)[:500])

                # Best-effort metadata fetches — don't block on failures
                try:
                    status = await asyncio.wait_for(
                        self.gw.call("session.status", {
                            "session_id": self._current_session_id,
                        }),
                        timeout=5,
                    )
                    cv.update_step(status.get("status", "active"))
                except Exception:
                    pass

                try:
                    usage = await asyncio.wait_for(
                        self.gw.call("session.usage", {
                            "session_id": self._current_session_id,
                        }),
                        timeout=5,
                    )
                    cv.update_usage(usage)
                except Exception:
                    pass

            except asyncio.TimeoutError:
                chat = self.query_one(ChatPanel)
                chat.add_message("system", "[red]Session switch timed out — gateway may be busy[/]")
            except Exception as e:
                chat = self.query_one(ChatPanel)
                chat.add_message("system", f"[red]Switch error: {e}[/]")

    def _on_message_start(self, params: dict) -> None:
        if params.get("session_id", "") != self._current_session_id:
            return
        chat = self.query_one(ChatPanel)
        chat.set_step("Assistant is responding...")
        cv = self.query_one(GlobalView)
        cv.update_step("Responding")

    def _on_message_delta(self, params: dict) -> None:
        if params.get("session_id", "") != self._current_session_id:
            return
        payload = params.get("payload", {})
        rendered = payload.get("rendered", "").rstrip("\n")
        # Prefer rendered lines (complete from the streamer) for clean display;
        # fall back to raw text deltas for partial / un-wrapped output.
        if rendered:
            chat = self.query_one(ChatPanel)
            chat.append_stream_line(rendered)
        else:
            text = payload.get("text", "")
            if text:
                chat = self.query_one(ChatPanel)
                chat.append_stream(text)

    def _on_message_complete(self, params: dict) -> None:
        if params.get("session_id", "") != self._current_session_id:
            return
        payload = params.get("payload", {})
        chat = self.query_one(ChatPanel)
        full_text = chat.flush_stream()
        # Fallback: if no deltas were streamed (or only partial), add the
        # complete text from the gateway payload as a history message.
        if not full_text.strip():
            final_text = payload.get("text", "") or ""
            if final_text.strip():
                chat.add_message("assistant", final_text.strip())
        chat.set_step("Ready")
        cv = self.query_one(GlobalView)
        cv.update_step("Idle")
        if "usage" in payload:
            cv.update_usage(payload["usage"])
        if "model" in payload:
            cv.update_info(payload)

    def _on_thinking_delta(self, params: dict) -> None:
        if params.get("session_id", "") != self._current_session_id:
            return
        chat = self.query_one(ChatPanel)
        chat.set_step("Thinking...")

    def _on_reasoning_delta(self, params: dict) -> None:
        if params.get("session_id", "") != self._current_session_id:
            return
        chat = self.query_one(ChatPanel)
        chat.set_step("Reasoning...")
        cv = self.query_one(GlobalView)
        cv.update_step("Reasoning")

    def _on_session_info(self, params: dict) -> None:
        if params.get("session_id", "") != self._current_session_id:
            return
        payload = params.get("payload", {})
        if isinstance(payload, dict):
            gv = self.query_one(GlobalView)
            if "model" in payload:
                gv.update_info(payload)
            if "usage" in payload:
                gv.update_usage(payload.get("usage", {}))

    def action_toggle_sidebar(self) -> None:
        s = self.query_one(SessionSidebar)
        s.display = not s.display

    def action_toggle_global(self) -> None:
        g = self.query_one(GlobalView)
        g.display = not g.display

    def action_refresh_sessions(self) -> None:
        asyncio.create_task(self._initial_load())

    def action_focus_input(self) -> None:
        """Toggle focus: input ↔ session list."""
        inp = self.query_one("#chat-input")
        if inp.has_focus:
            self.query_one("#session-list", ListView).focus()
        else:
            inp.focus()

    def action_focus_sidebar(self) -> None:
        """Focus the session list."""
        self.query_one("#session-list", ListView).focus()

    def action_quit(self) -> None:
        asyncio.create_task(self._shutdown())

    async def _shutdown(self) -> None:
        await self.gw.stop()
        self.app.exit()
