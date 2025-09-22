"""
Тесты для вспомогательных функций.
"""

import pytest
from utils.helpers import sanitize_filename, format_file_size, validate_url

class TestHelpers:
    """Тесты для вспомогательных функций."""
    
    def test_sanitize_filename(self):
        """Тест очистки имени файла."""
        assert sanitize_filename("test<>file.txt") == "test__file.txt"
        assert sanitize_filename("normal_file.txt") == "normal_file.txt"
        assert sanitize_filename("file:with|bad*chars") == "file_with_bad_chars"
    
    def test_format_file_size(self):
        """Тест форматирования размера файла."""
        assert format_file_size(0) == "0 B"
        assert format_file_size(1024) == "1.0 KB"
        assert format_file_size(1048576) == "1.0 MB"
        assert format_file_size(1073741824) == "1.0 GB"
    
    def test_validate_url(self):
        """Тест валидации URL."""
        assert validate_url("https://example.com") == True
        assert validate_url("http://example.com") == True
        assert validate_url("ftp://example.com") == False
        assert validate_url("not_a_url") == False
