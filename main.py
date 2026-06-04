#!/usr/bin/env python3
"""Hermes TUI — three-column session manager with tiered chat display."""

from __future__ import annotations

import asyncio
import sys

from textual.app import App

from client import GatewayClient
from screens.main_screen import MainScreen


CSS = """
Screen {
    background: #ffffff;
}
#main-layout {
    height: 100%;
    min-height: 100%;
}

#session-sidebar {
    width: 28; min-width: 20; max-width: 40;
    background: #ffffff;
    border-right: solid #d4c8b8;
    padding: 1; overflow-y: auto;
}
#session-sidebar #sidebar-title {
    padding: 0 0 1 0; text-style: bold; color: #B8860B;
}
#session-sidebar #sidebar-status {
    padding: 0 0 1 0; color: #999999;
}
#session-sidebar ListView { height: auto; max-height: 100%; }
#session-sidebar ListView > ListItem { padding: 0 1; color: #333333; background: #ffffff; }
#session-sidebar ListView > ListItem.--highlight { color: #333333; background: #ffffff; text-style: none; }
#session-sidebar ListItem > Static { padding: 1 0; color: #333333; }

#center-column { width: 1fr; height: 100%; min-width: 40; }
#chat-panel { height: 1fr; min-height: 30; padding: 1; }

#system-prompt-box { margin: 0 0 1 0; border: solid #d4c8b8; }
#system-prompt-box CollapsibleTitle {
    background: #ffffff; color: #8B6914; padding: 0 1;
}
#system-prompt-content { color: #666666; padding: 0 1; }

#chat-header, #step-header { text-style: bold; color: #8B6914; padding: 0 0 1 0; }

#chat-transcript {
    height: 1fr; min-height: 15;
    border: solid #d4c8b8; background: #ffffff; color: #333333;
    padding: 0 1; margin: 0 0 1 0; overflow-y: auto;
}
#current-step {
    color: #8B6914; padding: 0 0 1 1;
    background: #fafafa; border: solid #d4c8b8;
}
#chat-input {
    dock: bottom; background: #fafafa; border: solid #d4c8b8;
    color: #333333; padding: 0 1; margin: 0 0 0 0;
}
#chat-input:focus { border: solid #B8860B; }

#global-view {
    width: 30; min-width: 20; max-width: 40;
    background: #ffffff; border-left: solid #d4c8b8;
    padding: 1; overflow-y: auto;
}
#global-view > Static { padding: 0 0 1 0; color: #333333; }
#global-title { text-style: bold; color: #B8860B; padding: 0 0 1 0; }
#global-model { color: #8B6914; }
#global-usage { color: #666666; }
#global-timing { color: #5B7B5B; }
#global-subagents { color: #B8651A; }
#global-steps { color: #8B6914; }

Header { background: #ffffff; color: #B8860B; text-style: bold; }
Footer { background: #ffffff; color: #666666; }
Footer > .footer--highlight { color: #B8860B; }
Footer > .footer--key { color: #8B6914; }
"""


class HermesTUI(App):
    """Three-column Hermes TUI application."""

    TITLE = "Hermes Agent — TUI"

    CSS = CSS

    def __init__(self, gw: GatewayClient) -> None:
        super().__init__()
        self.gw = gw
        self.sub_title = "White & Gold"

    def on_mount(self) -> None:
        self.push_screen(MainScreen(self.gw))


def main() -> None:
    gw = GatewayClient()

    async def run():
        await gw.start()
        app = HermesTUI(gw)
        await app.run_async()
        await gw.stop()

    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
