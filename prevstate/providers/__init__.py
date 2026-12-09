"""Provider registry. Order matters: later providers see earlier output in `snap`."""
from .base import Context, Provider, Runner


def default_providers():
    from .browser_provider import BrowserProvider
    from .editor_provider import EditorProvider
    from .git_provider import GitProvider
    from .service_provider import ServiceProvider
    from .summarizer_provider import SummarizerProvider
    from .terminal_provider import TerminalProvider
    from .windows_provider import WindowsProvider

    return [WindowsProvider(), TerminalProvider(), BrowserProvider(), EditorProvider(), GitProvider(), ServiceProvider(), SummarizerProvider()]


__all__ = ["Context", "Provider", "Runner", "default_providers"]
