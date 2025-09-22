"""
Вспомогательные функции и утилиты.
"""

import time
import random
from typing import Optional, Iterable
from pathlib import Path


def create_directories():
    """Создание необходимых директорий если они не существуют."""
    directories = [
        Path("database"),
        Path("logs"),
        Path("config"),
        Path("core"),
        Path("services"),
        Path("src"),
        Path("tests"),
        Path("utils"),
    ]

    for directory in directories:
        directory.mkdir(exist_ok=True)


def random_delay(min_delay: float = 1.0, max_delay: float = 3.0):
    """Случайная задержка между запросами."""
    delay = random.uniform(min_delay, max_delay)
    time.sleep(delay)


def sanitize_filename(filename: str) -> str:
    """Очистка имени файла от недопустимых символов."""
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        filename = filename.replace(char, "_")
    return filename


def format_file_size(size_bytes: int) -> str:
    """Форматирование размера файла в читаемый вид."""
    if size_bytes == 0:
        return "0 B"

    size_names = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    while size_bytes >= 1024 and i < len(size_names) - 1:
        size_bytes /= 1024.0
        i += 1

    return f"{size_bytes:.1f} {size_names[i]}"


def validate_url(url: str) -> bool:
    """Простая валидация URL."""
    return url.startswith(("http://", "https://"))


def load_user_agents(file_path: Path) -> Iterable[str]:
    """Загрузить User-Agent из файла, пропуская пустые строки."""
    if not file_path.exists():
        return []
    with file_path.open("r", encoding="utf-8") as f:
        return [line.strip() for line in f.readlines() if line.strip()]
