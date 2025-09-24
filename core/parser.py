"""
Высокоуровневый парсер с поддержкой отправки результата во внешний модуль.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from loguru import logger

from .clients import CurlCFFIClient, PlaywrightClient
from .processor import parse_listings
from config.database import SessionLocal, engine
from config.models import Listing
from pathlib import Path
from utils.proxy import ProxyProvider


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
        proxy_provider = ProxyProvider()
        self.http_client = CurlCFFIClient(proxy_provider=proxy_provider)
        self.browser_client = PlaywrightClient(headless=headless, proxy_provider=proxy_provider)

    def fetch(self, url: str) -> Optional[str]:
        # Сначала пробуем HTTP (часто достаточно для некритичных защит)
        resp = self.http_client.get(url)
        if resp and resp.status_code == 200 and resp.text:
            logger.info("Получили контент через curl-cffi")
            try:
                count_http = len(parse_listings(resp.text))
                logger.info(f"Найдено объявлений через HTTP: {count_http}")
            except Exception:
                count_http = 0

            # Если мало элементов, попробуем Playwright как fallback
            if count_http < 5:
                logger.info("Мало объявлений через HTTP, пробую Playwright")
                html = self.browser_client.get_page_content(url)
                if html:
                    try:
                        count_pw = len(parse_listings(html))
                    except Exception:
                        count_pw = 0
                    logger.info(f"Найдено объявлений через Playwright: {count_pw}")
                    if count_pw >= count_http:
                        self.sink.send(url, html)
                        return html
            # Иначе сохраняем HTTP-результат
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


class DatabaseSink(Sink):
    """Приемник: парсит HTML и сохраняет объявления в SQLite."""

    def __init__(self):
        # Ensure tables exist
        Listing.metadata.create_all(bind=engine)

    def send(self, url: str, content: str) -> None:
        listings = parse_listings(content)
        if not listings:
            logger.info("Не найдено ни одного объявления на странице")
            # Сохраним HTML в отладочный файл для анализа верстки
            debug_dir = Path("results")
            debug_dir.mkdir(exist_ok=True)
            debug_file = debug_dir / "debug_last_empty.html"
            try:
                debug_file.write_text(content, encoding="utf-8")
                logger.info(f"Сохранен отладочный HTML: {debug_file}")
            except Exception as exc:
                logger.warning(f"Не удалось сохранить отладочный HTML: {exc}")
            return
        db = SessionLocal()
        created = 0
        found = len(listings)
        try:
            for item in listings:
                # строгая проверка дубликата по всем полям, кроме images
                exists = (
                    db.query(Listing)
                    .filter(
                        Listing.title == item.title,
                        Listing.price_text == item.price_text,
                        Listing.bail_text == item.bail_text,
                        Listing.tax_text == item.tax_text,
                        Listing.services_text == item.services_text,
                        Listing.address == item.address,
                        Listing.description == item.description,
                        Listing.link == item.link,
                    )
                    .first()
                )
                if exists:
                    continue
                rec = Listing(
                    title=item.title,
                    price_text=item.price_text,
                    bail_text=item.bail_text,
                    tax_text=item.tax_text,
                    services_text=item.services_text,
                    address=item.address,
                    description=item.description,
                    images=item.images,
                    link=item.link,
                )
                db.add(rec)
                created += 1
            db.commit()
            total = db.query(Listing).count()
            logger.info(f"DB stats | найдено на странице: {found} | добавлено: {created} | всего в БД: {total}")
        except Exception as exc:
            db.rollback()
            logger.error(f"Ошибка сохранения в БД: {exc}")
        finally:
            db.close()


