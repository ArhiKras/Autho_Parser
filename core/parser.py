"""
Высокоуровневый парсер с поддержкой отправки результата во внешний модуль.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from loguru import logger

from .clients import CurlCFFIClient, PlaywrightClient


class Sink(ABC):
    """Интерфейс приемника данных (для пересылки в другие модули)."""

    @abstractmethod
    def send(self, url: str, content: str) -> None:  # pragma: no cover - интерфейс
        ...


class FileSink(Sink):
    """Приемник для сохранения результатов в файлы с детальной информацией."""

    def __init__(self, output_dir: str = "results"):
        from pathlib import Path
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

    def send(self, url: str, content: str) -> None:
        from urllib.parse import urlparse
        import datetime
        import json
        
        # Создаем имя файла
        domain = urlparse(url).netloc.replace('www.', '').replace('.', '_')
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Сохраняем HTML
        html_file = self.output_dir / f"{domain}_{timestamp}.html"
        html_file.write_text(content, encoding='utf-8')
        
        # Сохраняем метаданные
        metadata = {
            "url": url,
            "domain": domain,
            "timestamp": timestamp,
            "content_length": len(content),
            "content_type": "HTML" if '<html' in content.lower() else "Text",
            "html_file": str(html_file.name)
        }
        
        meta_file = self.output_dir / f"{domain}_{timestamp}_meta.json"
        meta_file.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
        
        print(f"📁 HTML сохранен: {html_file}")
        print(f"📋 Метаданные: {meta_file}")
        print(f"🔗 Откройте HTML файл в браузере для просмотра")


class ConsoleSink(Sink):
    """Простой приемник: выводит краткую сводку в консоль."""

    def send(self, url: str, content: str) -> None:
        print(f"🌐 URL: {url}")
        print(f"📏 Размер контента: {len(content)} символов")
        print(f"🔍 Тип контента: {'HTML' if '<html' in content.lower() else 'Текст'}")
        
        # Показываем первые 500 символов для предварительного просмотра
        preview = content[:500].replace('\n', ' ').strip()
        if len(content) > 500:
            preview += "..."
        print(f"👀 Предварительный просмотр: {preview}")
        print("-" * 50)
        
        # Сохраняем полный контент в файл
        self.save_to_file(content, url)
    
    def save_to_file(self, content: str, url: str) -> None:
        """Сохраняет контент в файл для детального просмотра."""
        from pathlib import Path
        from urllib.parse import urlparse
        import datetime
        
        # Создаем имя файла на основе URL и времени
        domain = urlparse(url).netloc.replace('www.', '').replace('.', '_')
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"parsed_{domain}_{timestamp}.html"
        
        # Сохраняем в папку results
        results_dir = Path("results")
        results_dir.mkdir(exist_ok=True)
        
        filepath = results_dir / filename
        filepath.write_text(content, encoding='utf-8')
        print(f"💾 Полный контент сохранен в: {filepath}")
        print(f"📂 Откройте файл в браузере для просмотра")


class Parser:
    """Оркестратор: пробует получить страницу curl-cffi, затем Playwright.

    Содержимое передается в указанный Sink.
    """

    def __init__(self, sink: Sink, headless: bool = True):
        self.sink = sink
        self.http_client = CurlCFFIClient()
        self.browser_client = PlaywrightClient(headless=headless)

    def fetch(self, url: str) -> Optional[str]:
        # Сначала пробуем HTTP (часто достаточно для некритичных защит)
        resp = self.http_client.get(url)
        if resp and resp.status_code == 200 and resp.text:
            logger.info("Получили контент через curl-cffi")
            self.sink.send(url, resp.text)
            return resp.text

        # Если получили редирект/челлендж — используем Playwright
        logger.info("Пробуем получить контент через Playwright")
        html = self.browser_client.get_page_content(url)
        if html:
            self.sink.send(url, html)
            return html

        logger.warning("Не удалось получить контент страницы")
        return None


