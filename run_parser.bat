@echo off
echo 🚀 Запуск парсера...
echo.

REM Активация виртуального окружения и запуск парсера
venv\Scripts\python.exe src/main.py

echo.
echo ✅ Парсинг завершен!
echo.
echo 📂 Результаты сохранены в папке results/
echo 🔍 Для просмотра результатов используйте:
echo    python utils/view_results.py list
echo.
pause
