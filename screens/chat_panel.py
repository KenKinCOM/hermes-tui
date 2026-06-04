"""Column 2: Chat panel with three-tier display.

Layer 1 (top):    System prompt — collapsible
Layer 2 (middle): Chat transcript — messages flow
Layer 3 (bottom): Current plan/tool step — real-time progress

Message format matches the native Hermes CLI:
    ● You: <text>          (dim, gold label)
    ⚕ Hermes: <text>       (live streaming, sage green label)
    ⚕ Hermes: <text>       (history, dim sage green label)
Subsequent lines indent to align with the first text character.
"""

from __future__ import annotations

from textual.widgets import Static, RichLog, Collapsible
from textual.widget import Widget
from textual.message import Message
from typing import Any


# Hermes default-skin colors
SESSION_LABEL = "#DAA520"   # gold
HERMES_LABEL = "#8FBC8F"    # sage green
TEXT_COLOR = "#333333"


def _format_hermes_message(label: str, label_color: str, text: str,
                            dim: bool = False) -> str:
    """Format a single message in native Hermes style.

    Example output (with dim=False):
        [bold #8FBC8F]  ⚕ Hermes: [/][#333333]Hello![/]
        [bold #8FBC8F]          continuation line[/]
    """
    label_style = f"dim bold {label_color}" if dim else f"bold {label_color}"
    text_style = "dim" if dim else TEXT_COLOR
    label_str = f"  {label}: "
    indent = " " * len(label_str)
    lines = text.splitlines() or [""]
    parts = [f"[{label_style}]{label_str}[/]"]
    for i, line in enumerate(lines):
        prefix = "" if i == 0 else indent
        parts.append(f"[{text_style}]{prefix}{line}[/]")
    return "\n".join(parts)


class ChatPanel(Widget):
    """Center panel: three-tier chat display."""

    class UserMessage(Message):
        def __init__(self, text: str) -> None:
            self.text = text
            super().__init__()

    def __init__(self) -> None:
        super().__init__(id="chat-panel")
        self._messages: list[dict[str, Any]] = []
        self._system_prompt = ""
        self._current_step = "Idle"
        # Buffer for streaming — we don't add a final summary line on complete;
        # the live delta lines already form the visible response.
        self._stream_buffer: list[str] = []
        self._current_stream_label: str = "  ⚕ Hermes: "
        self._stream_has_started: bool = False

    def compose(self):
        yield Collapsible(
            Static(id="system-prompt-content", markup=False),
            title="Layer 1: System Prompt",
            collapsed=True,
            id="system-prompt-box",
        )
        yield Static("Layer 2: Chat Transcript", id="chat-header")
        yield RichLog(id="chat-transcript", highlight=True, markup=True, wrap=True)
        yield Static("Layer 3: Current Step", id="step-header")
        yield Static("Idle", id="current-step", markup=False)

    def set_system_prompt(self, text: str) -> None:
        """Update layer 1 — system prompt."""
        self._system_prompt = text
        content = self.query_one("#system-prompt-content")
        content.update(text[:2000] if text else "(no system prompt)")

    def add_message(self, role: str, text: str) -> None:
        """Add a history message to layer 2 — transcript.

        Role "user"      → "● You:"     (dim gold)
        Role "assistant" → "⚕ Hermes:"  (dim sage green, history style)
        """
        self._messages.append({"role": role, "text": text})
        log = self.query_one("#chat-transcript")
        if role == "user":
            formatted = _format_hermes_message("● You", SESSION_LABEL, text, dim=True)
        else:
            formatted = _format_hermes_message("⚕ Hermes", HERMES_LABEL, text, dim=True)
        log.write(formatted)
        log.write("")  # blank separator line, like native Hermes

    def append_stream(self, text: str) -> None:
        """Buffer a raw streaming delta — do NOT write to RichLog yet.

        Raw deltas are partial characters that haven't formed a complete
        visual line.  We only write to RichLog when the gateway's stream
        renderer produces a ``rendered`` line (see append_stream_line).
        At the end of the turn, flush_stream dumps any left-over buffer.
        """
        self._stream_buffer.append(text)

    def append_stream_line(self, line: str) -> None:
        """Write a complete rendered line to RichLog in real-time.

        The first rendered line carries the '⚕ Hermes:' label; continuations
        indent to align with the label text.  Rendered lines are NOT appended
        to ``_stream_buffer`` — they are visual duplicates of the raw deltas
        already buffered there.
        """
        log = self.query_one("#chat-transcript")
        if not self._stream_has_started:
            self._stream_has_started = True
            log.write(f"[bold {HERMES_LABEL}]{self._current_stream_label}[/]{line}")
        else:
            indent = " " * len(self._current_stream_label)
            log.write(f"{indent}{line}")

    def flush_stream(self) -> str:
        """Finish streaming: dump buffer if nothing was rendered, then reset.

        Rendered lines (via ``append_stream_line``) are already displayed.
        The raw-delta buffer is only useful as a fallback when the gateway
        streamer never produced any rendered lines — in that case we write
        the accumulated full text as a single entry.
        """
        full = "".join(self._stream_buffer)
        if full.strip() and not self._stream_has_started:
            # No rendered lines arrived — write full buffered text as fallback
            log = self.query_one("#chat-transcript")
            self._stream_has_started = True
            log.write(
                f"[bold {HERMES_LABEL}]{self._current_stream_label}[/]{full.strip()}"
            )
        self._stream_buffer.clear()
        self._stream_has_started = False
        log = self.query_one("#chat-transcript")
        log.write("")  # blank separator after streaming completes
        return full

    def set_step(self, step: str) -> None:
        """Update layer 3 — current plan step."""
        self._current_step = step
        step_widget = self.query_one("#current-step")
        step_widget.update(step)

    def clear(self) -> None:
        """Clear all content."""
        self._messages.clear()
        self._stream_buffer.clear()
        self._stream_has_started = False
        log = self.query_one("#chat-transcript")
        log.clear()
        self.set_step("Idle")


