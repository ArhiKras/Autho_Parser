"""
Основные настройки парсера.
"""

import os
from pathlib import Path

# Базовые пути
BASE_DIR = Path(__file__).parent.parent
DATABASE_DIR = BASE_DIR / "database"
LOGS_DIR = BASE_DIR / "logs"
CONFIG_DIR = BASE_DIR / "config"

# Настройки базы данных
DATABASE_CONFIG = {
    "db_path": DATABASE_DIR / "parser.db",
    "echo": False  # Показывать SQL запросы в логах
}

# Настройки логирования
LOGGING_CONFIG = {
    "level": "INFO",
    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    "file_path": LOGS_DIR / "parser.log"
}

# Настройки парсера
PARSER_CONFIG = {
    "max_workers": 4,
    "delay_between_requests": 1.0,  # секунды
    "timeout": 30,  # секунды
    "retry_attempts": 3
}

# Настройки пользовательского агента
USER_AGENT = "Autho_Parser/1.0"
