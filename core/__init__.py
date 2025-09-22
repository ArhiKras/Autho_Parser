"""
Основные модули ядра парсера.
"""

from .clients import CurlCFFIClient, PlaywrightClient
from .parser import Parser

__all__ = [
    "CurlCFFIClient",
    "PlaywrightClient",
    "Parser",
]
