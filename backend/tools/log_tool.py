from __future__ import annotations

from playwright.async_api import ConsoleMessage, Page, Request, Response

from backend.models.test_results import ConsoleLogEntry, NetworkLogEntry

MAX_ENTRIES = 200
MAX_TEXT_LEN = 1000


class LogCollector:
    """Collects browser console messages, page errors, and network events."""

    def __init__(self) -> None:
        self.console_logs: list[ConsoleLogEntry] = []
        self.network_logs: list[NetworkLogEntry] = []
        self._page: Page | None = None

    def attach(self, page: Page) -> None:
        self._page = page
        page.on("console", self._on_console)
        page.on("pageerror", self._on_page_error)
        page.on("response", self._on_response)
        page.on("requestfailed", self._on_request_failed)

    def detach(self) -> None:
        if self._page is None:
            return
        try:
            self._page.remove_listener("console", self._on_console)
            self._page.remove_listener("pageerror", self._on_page_error)
            self._page.remove_listener("response", self._on_response)
            self._page.remove_listener("requestfailed", self._on_request_failed)
        except Exception:
            pass
        self._page = None

    def _on_console(self, msg: ConsoleMessage) -> None:
        if len(self.console_logs) >= MAX_ENTRIES:
            return
        text = (msg.text or "")[:MAX_TEXT_LEN]
        self.console_logs.append(ConsoleLogEntry(level=msg.type or "log", text=text))

    def _on_page_error(self, error: Exception) -> None:
        if len(self.console_logs) >= MAX_ENTRIES:
            return
        self.console_logs.append(ConsoleLogEntry(level="pageerror", text=str(error)[:MAX_TEXT_LEN]))

    def _on_response(self, response: Response) -> None:
        if len(self.network_logs) >= MAX_ENTRIES:
            return
        self.network_logs.append(
            NetworkLogEntry(
                method=response.request.method,
                url=response.url[:MAX_TEXT_LEN],
                status=response.status,
            )
        )

    def _on_request_failed(self, request: Request) -> None:
        if len(self.network_logs) >= MAX_ENTRIES:
            return
        failure = request.failure or "request failed"
        self.network_logs.append(
            NetworkLogEntry(
                method=request.method,
                url=request.url[:MAX_TEXT_LEN],
                error=str(failure)[:MAX_TEXT_LEN],
            )
        )
