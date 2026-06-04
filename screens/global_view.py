"""Column 3: Global session view — model, tokens, status."""

from __future__ import annotations

from textual.widgets import Static, ProgressBar
from textual.widget import Widget
from textual.containers import Vertical, Horizontal
from typing import Any


class GlobalView(Widget):
    """Right panel: global session overview."""

    def __init__(self) -> None:
        super().__init__(id="global-view")
        self._data: dict[str, Any] = {}

    def compose(self):
        yield Static("[bold]Global Session View[/]", id="global-title")
        yield Static("", id="global-model")
        yield Static("", id="global-usage")
        yield Static("", id="global-timing")
        yield Static("", id="global-subagents")
        yield Static("", id="global-steps")

    def update_info(self, info: dict[str, Any]) -> None:
        """Update with session info from the gateway."""
        model_label = self.query_one("#global-model")
        model = info.get("model", "unknown")
        provider = info.get("provider", "")
        model_label.update(
            f"[bold]Model[/]\n  {model}\n  [dim]{provider}[/dim]"
        )

    def update_usage(self, usage: dict[str, Any] | None) -> None:
        """Update token usage display."""
        usage_widget = self.query_one("#global-usage")
        if not usage:
            usage_widget.update("[dim]No usage data[/]")
            return
        prompt = usage.get("prompt_tokens", 0)
        completion = usage.get("completion_tokens", 0)
        total = usage.get("total_tokens", 0)
        cost = usage.get("cost", 0)
        usage_widget.update(
            f"[bold]Token Usage[/]\n"
            f"  Prompt: {prompt}\n"
            f"  Completion: {completion}\n"
            f"  Total: [bold]{total}[/]\n"
            f"  Cost: ${cost:.4f}" if cost else ""
        )

    def update_timing(self, started_at: float = 0, elapsed: float = 0) -> None:
        """Update timing display."""
        import time
        timing = self.query_one("#global-timing")
        if started_at:
            elapsed = time.time() - started_at
        dur = f"{elapsed:.0f}s" if elapsed < 60 else f"{elapsed/60:.1f}m"
        timing.update(f"[bold]Duration[/]\n  {dur}")

    def update_subagents(self, count: int = 0) -> None:
        """Update subagent count."""
        sa = self.query_one("#global-subagents")
        sa.update(f"[bold]Subagents[/]\n  {count} active" if count else "[dim]No subagents[/]")

    def update_step(self, step: str) -> None:
        """Update current step status."""
        steps = self.query_one("#global-steps")
        steps.update(f"[bold]Activity[/]\n  {step}")
