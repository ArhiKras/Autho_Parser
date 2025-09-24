"""
HTTP и браузерные клиенты для обхода антибот-защиты.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, Optional

from curl_cffi import requests as curl
from loguru import logger

from services import CUSTOM_HEADERS
from utils.proxy import ProxyProvider
from utils.helpers import load_user_agents


COOKIES_FILE = Path("database") / "cookie.json"


@dataclass
class HttpResponse:
    url: str
    status_code: int
    headers: Dict[str, str]
    text: str


class CurlCFFIClient:
    """HTTP-клиент на curl-cffi с кастомными заголовками и ротацией UA."""

    def __init__(self, user_agents: Optional[Iterable[str]] = None, proxy_provider: Optional[ProxyProvider] = None):
        self.user_agents = list(user_agents or [])
        if not self.user_agents:
            # fallback: возьмем UA из файла
            ua_path = Path("services") / "user_agent_pc.txt"
            self.user_agents = list(load_user_agents(ua_path)) or [
                CUSTOM_HEADERS.get("user-agent", "Mozilla/5.0")
            ]
        self.proxy_provider = proxy_provider or ProxyProvider()

    def _pick_headers(self) -> Dict[str, str]:
        headers = dict(CUSTOM_HEADERS)
        headers["user-agent"] = random.choice(self.user_agents)
        return headers

    def get(self, url: str, timeout: int = 30) -> Optional[HttpResponse]:
        try:
            headers = self._pick_headers()
            # impersonate Chrome для обхода Cloudflare challenge
            resp = curl.get(
                url,
                headers=headers,
                timeout=timeout,
                impersonate="chrome",
                allow_redirects=True,
                proxies=(self.proxy_provider.next().to_curl() if self.proxy_provider.has_proxies() else None),
            )
            return HttpResponse(
                url=str(resp.url),
                status_code=resp.status_code,
                headers=dict(resp.headers),
                text=resp.text,
            )
        except Exception as exc:
            logger.warning(f"CurlCFFIClient GET error: {exc}")
            return None


class PlaywrightClient:
    """Клиент Playwright с сохранением и загрузкой cookies.

    Ставит реальный браузерный след и помогает пройти Cloudflare.
    """

    def __init__(self, cookies_file: Path = COOKIES_FILE, headless: bool = True, proxy_provider: Optional[ProxyProvider] = None):
        self.cookies_file = cookies_file
        self.headless = headless
        self.proxy_provider = proxy_provider or ProxyProvider()

    def _load_cookies(self, context) -> None:
        if self.cookies_file.exists():
            try:
                data = json.loads(self.cookies_file.read_text(encoding="utf-8"))
                if data:
                    context.add_cookies(data)
                    logger.info("Cookies загружены из cookie.json")
            except Exception as exc:
                logger.warning(f"Не удалось загрузить cookies: {exc}")

    def _save_cookies(self, context) -> None:
        try:
            cookies = context.cookies()
            self.cookies_file.parent.mkdir(exist_ok=True)
            self.cookies_file.write_text(json.dumps(cookies, ensure_ascii=False, indent=2), encoding="utf-8")
            logger.info("Cookies сохранены в cookie.json")
        except Exception as exc:
            logger.warning(f"Не удалось сохранить cookies: {exc}")

    def get_page_content(self, url: str, timeout_ms: int = 30000) -> Optional[str]:
        try:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as p:
                # apply proxy if available and create isolated context per proxy
                proxy = self.proxy_provider.next() if self.proxy_provider.has_proxies() else None
                browser = p.chromium.launch(headless=self.headless, proxy=(proxy.to_playwright() if proxy else None))
                context = browser.new_context(proxy=(proxy.to_playwright() if proxy else None))
                self._load_cookies(context)
                page = context.new_page()
                page.set_default_timeout(timeout_ms)
                page.goto(url, wait_until="domcontentloaded")
                # Подождем появления карточек на странице (несколько вариантов селекторов)
                try:
                    page.wait_for_selector(
                        "div[data-marker='item'], div[data-marker='item-root'], article[data-marker='item'], div[class*='iva-item-root'], a[data-marker='item-title']",
                        timeout=timeout_ms,
                        state="attached",
                    )
                except Exception:
                    pass
                # Проверка страницы firewall/captcha
                try:
                    title_text = page.title()
                except Exception:
                    title_text = ""
                firewall_present = False
                try:
                    firewall_present = bool(page.locator(".js-firewall-form").count()) or (
                        "Доступ ограничен" in title_text
                    )
                except Exception:
                    firewall_present = False

                if firewall_present:
                    logger.warning("Обнаружена страница firewall/captcha Avito")
                    if self.headless:
                        logger.warning("Режим headless: верну содержимое firewall для отладки. Запустите с headless=False и решите капчу один раз.")
                    else:
                        try:
                            logger.info("Подождите, решите капчу в открывшемся окне. Ожидаю снятия блокировки до 2 минут...")
                            page.wait_for_selector(".js-firewall-form", state="detached", timeout=120000)
                            # после решения дождемся загрузки карточек
                            page.wait_for_selector(
                                "div[data-marker='item'], div[data-marker='item-root'], article[data-marker='item'], div[class*='iva-item-root'], a[data-marker='item-title']",
                                timeout=timeout_ms,
                                state="attached",
                            )
                        except Exception:
                            logger.warning("Капча не решена/таймаут ожидания. Сохраню текущее содержимое.")
                # Небольшой скролл, чтобы инициировать подгрузку контента
                try:
                    page.evaluate("window.scrollBy(0, document.body.scrollHeight/3);")
                    page.wait_for_timeout(800)
                    page.evaluate("window.scrollBy(0, document.body.scrollHeight/3);")
                    page.wait_for_timeout(800)
                except Exception:
                    pass
                content = page.content()
                self._save_cookies(context)
                context.close()
                browser.close()
                return content
        except Exception as exc:
            logger.warning(f"Playwright error: {exc}")
            return None

