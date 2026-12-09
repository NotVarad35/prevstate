"""Provider registry. Order matters: later providers see earlier output in `snap`."""
from .base import Context, Provider, Runner


def default_providers():
    from .browser_provider import BrowserProvider
    from .editor_provider import EditorProvider
    from .git_provider import GitProvider
    from .terminal_provider import TerminalProvider
    from .windows_provider import WindowsProvider

    return [WindowsProvider(), TerminalProvider(), BrowserProvider(), EditorProvider(), GitProvider()]


__all__ = ["Context", "Provider", "Runner", "default_providers"]
