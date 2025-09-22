"""
Утилита для просмотра результатов парсинга.
"""

import json
from pathlib import Path
from typing import List, Dict


def list_results(results_dir: str = "results") -> List[Dict]:
    """Показать список всех результатов парсинга."""
    results_path = Path(results_dir)
    if not results_path.exists():
        print(f"❌ Папка {results_dir} не найдена")
        return []
    
    meta_files = list(results_path.glob("*_meta.json"))
    if not meta_files:
        print(f"📂 В папке {results_dir} нет результатов")
        return []
    
    results = []
    print(f"📋 Найдено {len(meta_files)} результатов парсинга:\n")
    
    for i, meta_file in enumerate(sorted(meta_files, key=lambda x: x.stat().st_mtime, reverse=True), 1):
        try:
            with open(meta_file, 'r', encoding='utf-8') as f:
                meta = json.load(f)
            
            results.append(meta)
            print(f"{i:2d}. 🌐 {meta['domain']}")
            print(f"    📅 {meta['timestamp']}")
            print(f"    📏 {meta['content_length']} символов")
            print(f"    🔗 {meta['url'][:60]}{'...' if len(meta['url']) > 60 else ''}")
            print(f"    📁 HTML: {meta['html_file']}")
            print()
            
        except Exception as e:
            print(f"❌ Ошибка чтения {meta_file}: {e}")
    
    return results


def open_result(index: int, results_dir: str = "results") -> None:
    """Открыть результат по индексу в браузере."""
    results_path = Path(results_dir)
    meta_files = list(results_path.glob("*_meta.json"))
    meta_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    
    if index < 1 or index > len(meta_files):
        print(f"❌ Неверный индекс. Доступно: 1-{len(meta_files)}")
        return
    
    meta_file = meta_files[index - 1]
    try:
        with open(meta_file, 'r', encoding='utf-8') as f:
            meta = json.load(f)
        
        html_file = results_path / meta['html_file']
        if html_file.exists():
            import webbrowser
            webbrowser.open(f"file://{html_file.absolute()}")
            print(f"🌐 Открываю {meta['html_file']} в браузере")
        else:
            print(f"❌ HTML файл не найден: {html_file}")
            
    except Exception as e:
        print(f"❌ Ошибка: {e}")


def show_metadata(index: int, results_dir: str = "results") -> None:
    """Показать метаданные результата."""
    results_path = Path(results_dir)
    meta_files = list(results_path.glob("*_meta.json"))
    meta_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    
    if index < 1 or index > len(meta_files):
        print(f"❌ Неверный индекс. Доступно: 1-{len(meta_files)}")
        return
    
    meta_file = meta_files[index - 1]
    try:
        with open(meta_file, 'r', encoding='utf-8') as f:
            meta = json.load(f)
        
        print(f"📋 Метаданные результата #{index}:")
        print(json.dumps(meta, ensure_ascii=False, indent=2))
            
    except Exception as e:
        print(f"❌ Ошибка: {e}")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        if command == "list":
            list_results()
        elif command == "open" and len(sys.argv) > 2:
            open_result(int(sys.argv[2]))
        elif command == "meta" and len(sys.argv) > 2:
            show_metadata(int(sys.argv[2]))
        else:
            print("Использование:")
            print("  python utils/view_results.py list           - показать все результаты")
            print("  python utils/view_results.py open <номер>   - открыть результат в браузере")
            print("  python utils/view_results.py meta <номер>   - показать метаданные")
    else:
        list_results()
