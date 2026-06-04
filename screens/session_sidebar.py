"""Column 1: Session sidebar with list and quick switching.

All sessions share a uniform white background — no active/inactive highlight
to keep the visual style consistent with the rest of the chat panel.
"""

from __future__ import annotations

from textual.widgets import Static, ListView, ListItem, Label
from textual.widget import Widget
from textual.message import Message
from datetime import datetime
from typing import Any


class SessionItem(ListItem):
    """A single session entry in the sidebar."""

    def __init__(self, session_data: dict[str, Any]) -> None:
        self.session_id = session_data.get("id", "")
        self.session_title = session_data.get("title", "Untitled") or "Untitled"
        msg_count = session_data.get("message_count", 0)
        started_at = session_data.get("started_at", 0)
        ts = ""
        if started_at:
            ts = datetime.fromtimestamp(started_at).strftime("%m/%d %H:%M")
        parts = [f"[bold]{self.session_title}[/]"]
        if ts:
            parts.append(f"[dim]{ts}[/]")
        parts.append(f"[dim]{msg_count}m[/]")
        super().__init__(
            Static("  " + " | ".join(parts))
        )


class SessionSidebar(Widget):
    """Left panel: session list with quick switching."""

    class SessionSelected(Message):
        def __init__(self, session_id: str) -> None:
            self.session_id = session_id
            super().__init__()

    def __init__(self) -> None:
        super().__init__(id="session-sidebar")
        self._items: dict[str, SessionItem] = {}

    def compose(self):
        yield Label("[bold]Sessions[/]", id="sidebar-title")
        yield Label("Loading...", id="sidebar-status")
        yield ListView(id="session-list")

    def update_sessions(self, sessions: list[dict[str, Any]]) -> None:
        """Replace the session list (no per-item highlight)."""
        lv = self.query_one("#session-list", ListView)
        lv.clear()
        self._items.clear()
        for s in sessions:
            sid = s.get("id", "")
            item = SessionItem(s)
            self._items[sid] = item
            lv.append(item)
        status = self.query_one("#sidebar-status")
        status.update(f"[dim]{len(sessions)} sessions[/]")

    def set_current(self, session_id: str) -> None:
        """No-op — kept for API compatibility. All sessions look identical."""
        return

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        """Forward ListView selection as a custom message."""
        if event.item and hasattr(event.item, "session_id"):
            self.post_message(self.SessionSelected(event.item.session_id))
        event.stop()
