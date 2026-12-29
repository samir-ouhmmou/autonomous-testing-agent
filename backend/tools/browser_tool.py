from __future__ import annotations

import asyncio
from typing import Any, Optional
from urllib.parse import urljoin, urlparse

from playwright.async_api import Browser, BrowserContext, Page, Playwright, Route, async_playwright

from backend.models.test_case import TestAction, TestStep
from backend.services.security import SecurityError, sanitize_untrusted_text, validate_allowed_url
from backend.tools.log_tool import LogCollector

_SNAPSHOT_JS = """
() => {
  const pickSelector = (el) => {
    if (el.id) return `#${el.id}`;
    const testId = el.getAttribute('data-testid');
    if (testId) return `[data-testid="${testId}"]`;
    const name = el.getAttribute('name');
    if (name) return `${el.tagName.toLowerCase()}[name="${name}"]`;
    const type = el.getAttribute('type');
    if (el.tagName.toLowerCase() === 'input' && type) return `input[type="${type}"]`;
    return el.tagName.toLowerCase();
  };

  const elements = Array.from(
    document.querySelectorAll('a, button, input, select, textarea, [role="button"]')
  ).slice(0, 40).map((el) => ({
    tag: el.tagName.toLowerCase(),
    selector: pickSelector(el),
    text: (el.innerText || el.value || el.getAttribute('placeholder') || el.getAttribute('aria-label') || '').trim().slice(0, 80),
    type: el.getAttribute('type') || ''
  }));

  return {
    title: document.title || '',
    url: window.location.href || '',
    text: (document.body ? document.body.innerText : '').slice(0, 3000),
    elements
  };
}
"""


class BrowserTool:
    """Safe Playwright Chromium wrapper enforcing ALLOWED_HOSTS (including redirects)."""

    def __init__(
        self,
        allowed_hosts: list[str],
        headless: bool = True,
        step_timeout_ms: int = 10000,
    ) -> None:
        self.allowed_hosts = allowed_hosts
        self.headless = headless
        self.step_timeout_ms = step_timeout_ms
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.logs = LogCollector()
        self.blocked_redirect_error: Optional[str] = None

    async def __aenter__(self) -> "BrowserTool":
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()

    async def start(self) -> None:
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=self.headless)
        self._context = await self._browser.new_context()
        self._context.set_default_timeout(self.step_timeout_ms)
        self.page = await self._context.new_page()
        self.logs.attach(self.page)
        await self.page.route("**/*", self._handle_route)

    async def close(self) -> None:
        self.logs.detach()
        if self._context is not None:
            await self._context.close()
            self._context = None
        if self._browser is not None:
            await self._browser.close()
            self._browser = None
        if self._playwright is not None:
            await self._playwright.stop()
            self._playwright = None
        self.page = None

    async def _handle_route(self, route: Route) -> None:
        req = route.request
        url = req.url
        scheme = urlparse(url).scheme.lower()
        if scheme not in {"http", "https"}:
            if scheme in {"about", "data", "blob"}:
                await route.continue_()
            else:
                self.blocked_redirect_error = f"Schema bloque : {scheme}"
                await route.abort()
            return

        try:
            validate_allowed_url(url, self.allowed_hosts)
        except SecurityError as exc:
            if req.is_navigation_request():
                self.blocked_redirect_error = str(exc)
            await route.abort()
            return

        if req.is_navigation_request():
            try:
                response = await route.fetch(max_redirects=0)
                if 300 <= response.status < 400:
                    location = response.headers.get("location", "")
                    if location:
                        next_url = urljoin(url, location)
                        try:
                            validate_allowed_url(next_url, self.allowed_hosts)
                        except SecurityError as exc:
                            self.blocked_redirect_error = f"Redirection bloquee : {exc}"
                            await route.abort()
                            return
                await route.fulfill(response=response)
                return
            except SecurityError as exc:
                self.blocked_redirect_error = str(exc)
                await route.abort()
                return
            except Exception:
                # Fallback to normal continue; final URL is still verified below.
                pass

        await route.continue_()

    def _require_page(self) -> Page:
        if self.page is None:
            raise RuntimeError("Le navigateur n'est pas demarre.")
        return self.page

    def _check_current_url(self) -> None:
        if self.blocked_redirect_error:
            err = self.blocked_redirect_error
            self.blocked_redirect_error = None
            raise SecurityError(err)
        page = self._require_page()
        if page.url and page.url != "about:blank":
            validate_allowed_url(page.url, self.allowed_hosts)

    async def open(self, url: str) -> None:
        page = self._require_page()
        self.blocked_redirect_error = None
        safe_url = validate_allowed_url(url, self.allowed_hosts)
        try:
            await page.goto(safe_url, wait_until="domcontentloaded", timeout=self.step_timeout_ms)
        except Exception as exc:
            if self.blocked_redirect_error:
                err = self.blocked_redirect_error
                self.blocked_redirect_error = None
                raise SecurityError(err) from exc
            raise
        self._check_current_url()

    async def click(self, selector: str) -> None:
        page = self._require_page()
        self.blocked_redirect_error = None
        await page.locator(selector).first.click(timeout=self.step_timeout_ms)
        self._check_current_url()

    async def fill(self, selector: str, value: str) -> None:
        page = self._require_page()
        await page.locator(selector).first.fill(value, timeout=self.step_timeout_ms)

    async def press(self, selector: Optional[str], key: str) -> None:
        page = self._require_page()
        self.blocked_redirect_error = None
        if selector:
            await page.locator(selector).first.press(key, timeout=self.step_timeout_ms)
        else:
            await page.keyboard.press(key)
        self._check_current_url()

    async def select(self, selector: str, value: str) -> None:
        page = self._require_page()
        await page.locator(selector).first.select_option(value, timeout=self.step_timeout_ms)

    async def wait(self, value: Optional[str], target: Optional[str]) -> None:
        page = self._require_page()
        if target:
            await page.locator(target).first.wait_for(state="visible", timeout=self.step_timeout_ms)
            return
        try:
            ms = int(value) if value else 500
        except ValueError:
            ms = 500
        ms = max(0, min(ms, self.step_timeout_ms))
        await asyncio.sleep(ms / 1000.0)
        self._check_current_url()

    async def assert_text(self, expected: str, selector: Optional[str] = None) -> None:
        page = self._require_page()
        if selector:
            content = await page.locator(selector).first.inner_text(timeout=self.step_timeout_ms)
        else:
            content = await page.locator("body").inner_text(timeout=self.step_timeout_ms)
        if expected.lower() not in content.lower():
            scope = selector or "body"
            raise AssertionError(f"Texte attendu '{expected}' introuvable dans '{scope}'.")

    async def assert_visible(self, selector: str) -> None:
        page = self._require_page()
        visible = await page.locator(selector).first.is_visible(timeout=self.step_timeout_ms)
        if not visible:
            raise AssertionError(f"Element '{selector}' non visible.")

    async def assert_url(self, expected: str) -> None:
        self._check_current_url()
        page = self._require_page()
        if expected.lower() not in page.url.lower():
            raise AssertionError(f"URL actuelle '{page.url}' ne contient pas '{expected}'.")

    async def assert_title(self, expected: str) -> None:
        page = self._require_page()
        title = await page.title()
        if expected.lower() not in title.lower():
            raise AssertionError(f"Titre actuel '{title}' ne contient pas '{expected}'.")

    async def execute_step(self, step: TestStep, base_url: str) -> None:
        """Execute a single Pydantic-validated TestStep (never runs arbitrary code)."""
        if step.action == TestAction.GOTO:
            raw_url = step.value or step.target or ""
            resolved = urljoin(base_url, raw_url)
            await self.open(resolved)
        elif step.action == TestAction.CLICK:
            await self.click(step.target or "")
        elif step.action == TestAction.FILL:
            await self.fill(step.target or "", step.value or "")
        elif step.action == TestAction.PRESS:
            await self.press(step.target, step.value or "")
        elif step.action == TestAction.SELECT:
            await self.select(step.target or "", step.value or "")
        elif step.action == TestAction.WAIT:
            await self.wait(step.value, step.target)
        elif step.action == TestAction.ASSERT_TEXT:
            await self.assert_text(step.value or "", step.target)
        elif step.action == TestAction.ASSERT_VISIBLE:
            await self.assert_visible(step.target or "")
        elif step.action == TestAction.ASSERT_URL:
            await self.assert_url(step.value or "")
        elif step.action == TestAction.ASSERT_TITLE:
            await self.assert_title(step.value or "")
        else:
            raise ValueError(f"Action non supportee : {step.action}")

    async def extract_page_snapshot(self) -> dict[str, Any]:
        """Collect sanitized, bounded page metadata for the planner LLM."""
        page = self._require_page()
        self._check_current_url()
        raw = await page.evaluate(_SNAPSHOT_JS)
        return {
            "url": sanitize_untrusted_text(raw.get("url", ""), 500),
            "title": sanitize_untrusted_text(raw.get("title", ""), 300),
            "text": sanitize_untrusted_text(raw.get("text", ""), 3000),
            "elements": [
                {
                    "tag": sanitize_untrusted_text(str(el.get("tag", "")), 30),
                    "selector": sanitize_untrusted_text(str(el.get("selector", "")), 120),
                    "text": sanitize_untrusted_text(str(el.get("text", "")), 80),
                    "type": sanitize_untrusted_text(str(el.get("type", "")), 30),
                }
                for el in raw.get("elements", [])[:40]
            ],
        }
