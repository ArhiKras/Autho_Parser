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
    logger.add(
        LOGGING_CONFIG["file_path"],
        level=LOGGING_CONFIG["level"],
        format=LOGGING_CONFIG["format"],
        rotation="10 MB",
        retention="7 days",
    )
    logger.add(
        sys.stdout,
        level="INFO",
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
    )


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
        from core.parser import Parser, ConsoleSink, FileSink
    except Exception as exc:
        logger.error(f"Не удалось импортировать Parser: {exc}")
        return

    logger.info(f"Парсинг URL: {url}")
    
    # Выберите тип приемника:
    # ConsoleSink() - только консольный вывод
    # FileSink() - сохранение в файлы
    parser = Parser(sink=FileSink())  # Изменено на FileSink для сохранения в файлы
    result = parser.fetch(url)
    
    if result:
        logger.info("✅ Парсинг завершен успешно")
        logger.info(f"📄 Получено {len(result)} символов контента")
        print(f"\n🎯 URL: {url}")
        print("📋 Контент страницы успешно получен и обработан")
        print("💾 Cookies сохранены в database/cookie.json")
    else:
        logger.warning("❌ Не удалось получить данные")
        print(f"\n❌ Ошибка при парсинге URL: {url}")
        print("💡 Проверьте доступность сайта и настройки сети")


if __name__ == "__main__":
    main()
