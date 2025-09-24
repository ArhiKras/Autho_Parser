"""
Главный модуль парсера.
"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

from config.settings import LOGGING_CONFIG
from loguru import logger  # pyright: ignore[reportMissingImports]


from dotenv import load_dotenv  # pyright: ignore[reportMissingImports]
import os

def setup_logging():
    """Настройка логирования."""
    logger.remove()
    # Единый формат для Loguru (а не формат stdlib)
    loguru_format = "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
    # Консольный логгер всегда
    logger.add(
        sys.stdout,
        level="INFO",
        format=loguru_format,
    )
    # Файловый лог включаем по переменной окружения LOG_TO_FILE=1
    import os as _os
    if _os.getenv("LOG_TO_FILE", "0") in {"1", "true", "TRUE", "yes", "Yes"}:
        from pathlib import Path as _Path
        log_path = _Path(str(LOGGING_CONFIG["file_path"]))
        try:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            logger.add(
                str(log_path),
                level=str(LOGGING_CONFIG["level"]),
                format=loguru_format,
                rotation="10 MB",
                retention="7 days",
                encoding="utf-8",
            )
        except Exception as exc:
            print(f"[logging] file handler init failed: {exc}")


def main():
    """Главная функция парсера."""
    setup_logging()
    logger.info("Запуск парсера...")

    # Загрузка переменных окружения из .env
    load_dotenv()
    url = os.getenv("URL", "https://example.com/")  # URL по умолчанию
    if not url:
        logger.error("URL не найден в .env файле (переменная URL)")
        return

    try:
        from core.parser import Parser, DatabaseSink
    except Exception as exc:
        logger.error(f"Не удалось импортировать Parser: {exc}")
        return

    logger.info(f"Парсинг URL: {url}")
    
    # Выберите тип приемника:
    # DatabaseSink() - парсинг и сохранение в SQLite
    parser = Parser(sink=DatabaseSink(), headless=False)
    result = parser.fetch(url)
    
    if result:
        logger.info("✅ Парсинг завершен успешно")
        logger.info(f"📄 Получено {len(result)} символов контента")
        logger.info("💾 Cookies сохранены в database/cookie.json")
    else:
        logger.warning("❌ Не удалось получить данные")


if __name__ == "__main__":
    main()
