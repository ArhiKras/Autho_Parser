import os
import sys
from pathlib import Path
import threading
from typing import List
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv

# Ensure project root is on sys.path when running this file directly
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Load environment variables from .env at project root
load_dotenv(dotenv_path=PROJECT_ROOT / ".env")

from telebot import TeleBot, types

from config.database import SessionLocal
from config.models import Listing


BOT_TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or ""
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is not set. Define BOT_TOKEN in .env or environment.")

bot = TeleBot(BOT_TOKEN, parse_mode="HTML")
# -------- Autoparse config (in-memory) --------
AUTOPARSE_CONFIG = {
    "enabled": False,
    "mode": "time",  # "time" or "interval"
    "interval_unit": "minutes",  # minutes/hours/days
    "interval_value": 15,
    "times": ["09:00", "21:00"],
    "days": [0, 1, 2, 3, 4, 5, 6],  # 0=Mon ... 6=Sun
}

WEEKDAY_TITLES = [
    "Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"
]

def render_days_short(days: List[int]) -> str:
    short = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    return ", ".join(short[i] for i in days)

def settings_main_text() -> str:
    db_status = "✅ Подключена"
    debug_status = "Выключен"
    enabled = "✅ Автозапуск включен" if AUTOPARSE_CONFIG["enabled"] else "❌ Автозапуск выключен"
    sched = (
        f"Дни: {render_days_short(AUTOPARSE_CONFIG['days'])}\n"
        + (
            f"Расписание: {', '.join(AUTOPARSE_CONFIG['times'])}"
            if AUTOPARSE_CONFIG["mode"] == "time"
            else f"Интервал: {AUTOPARSE_CONFIG['interval_value']} {AUTOPARSE_CONFIG['interval_unit']}"
        )
    )
    return (
        "<b>⚙️ Настройки бота</b>\n\n"
        f"🗄️ База данных: {db_status}\n"
        f"🏷️ Версия бота: 1.0\n"
        f"📊 Режим отладки: {debug_status}\n\n"
        f"⏰ <b>Автозапуск:</b>\n"
        f"{enabled}\n"
        f"{sched}"
    )

def settings_main_kb() -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("⏰ Автозапуск парсинга", callback_data="settings:auto"))
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="back:menu"))
    return kb

def render_autoparse_text() -> str:
    enabled = "✅ Автозапуск включен" if AUTOPARSE_CONFIG["enabled"] else "❌ Автозапуск выключен"
    header = "<b>⏰ Настройки автозапуска</b>\n\n"
    lines = [enabled]
    lines.append(f"Дни: {render_days_short(AUTOPARSE_CONFIG['days'])}")
    if AUTOPARSE_CONFIG["mode"] == "time":
        lines.append(f"Расписание: {', '.join(AUTOPARSE_CONFIG['times'])}")
    else:
        lines.append(
            f"Текущий режим: по интервалу — {AUTOPARSE_CONFIG['interval_value']} {AUTOPARSE_CONFIG['interval_unit']}"
        )
    lines.append("\n💡 Используйте кнопки ниже для настройки расписания.")
    return header + "\n".join(lines)

def autoparse_menu_kb() -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup()
    toggle = "🔴 Отключить" if AUTOPARSE_CONFIG["enabled"] else "🟢 Включить"
    kb.add(types.InlineKeyboardButton(toggle, callback_data="auto:toggle"))
    kb.row(
        types.InlineKeyboardButton("⏱️ Интервал", callback_data="auto:interval"),
        types.InlineKeyboardButton("🕒 Время", callback_data="auto:times"),
    )
    kb.add(types.InlineKeyboardButton("📆 Дни недели", callback_data="auto:days"))
    kb.add(types.InlineKeyboardButton("⬅️ К настройкам", callback_data="settings:main"))
    return kb

def days_menu_kb() -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup()
    for i, title in enumerate(WEEKDAY_TITLES):
        mark = "✅ " if i in AUTOPARSE_CONFIG["days"] else "☐ "
        kb.add(types.InlineKeyboardButton(mark + title, callback_data=f"auto:day:{i}"))
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="settings:auto"))
    return kb

def interval_menu_kb() -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("Режим: по интервалу", callback_data="noop"))
    kb.row(
        types.InlineKeyboardButton("🕑 Минуты", callback_data="auto:intunit:minutes"),
        types.InlineKeyboardButton("🕒 Часы", callback_data="auto:intunit:hours"),
        types.InlineKeyboardButton("📅 Дни", callback_data="auto:intunit:days"),
    )
    # Preset values
    if AUTOPARSE_CONFIG["interval_unit"] == "minutes":
        presets = [5, 10, 15, 30, 60]
    elif AUTOPARSE_CONFIG["interval_unit"] == "hours":
        presets = [1, 2, 4, 6, 12]
    else:
        presets = [1, 2, 3, 7, 14]
    rows: List[types.InlineKeyboardButton] = []
    for v in presets:
        label = f"{v}"
        rows.append(types.InlineKeyboardButton(label, callback_data=f"auto:intval:{v}"))
    for i in range(0, len(rows), 3):
        kb.row(*rows[i:i+3])
    kb.row(
        types.InlineKeyboardButton("🕒 Времена", callback_data="auto:times"),
        types.InlineKeyboardButton("📆 Дни недели", callback_data="auto:days"),
    )
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="settings:auto"))
    return kb

def times_menu_kb() -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("Режим: по времени", callback_data="noop"))
    # Show current times as buttons to remove
    if AUTOPARSE_CONFIG["times"]:
        for t in AUTOPARSE_CONFIG["times"]:
            kb.add(types.InlineKeyboardButton(f"🗑️ Удалить {t}", callback_data=f"auto:time:del:{t}"))
    # Preset times to add
    presets = ["09:00", "12:00", "18:00", "21:00"]
    kb.row(
        *(types.InlineKeyboardButton(x, callback_data=f"auto:time:add:{x}") for x in presets[:2])
    )
    kb.row(
        *(types.InlineKeyboardButton(x, callback_data=f"auto:time:add:{x}") for x in presets[2:])
    )
    kb.row(
        types.InlineKeyboardButton("⏱️ Интервал", callback_data="auto:interval"),
        types.InlineKeyboardButton("📆 Дни недели", callback_data="auto:days"),
    )
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="settings:auto"))
    return kb


def run_parser():
    # Run parser in a background thread to keep bot responsive
    def _job():
        from src.main import main as parser_main
        try:
            parser_main()
        except Exception as exc:
            print(f"Parser error: {exc}")

    t = threading.Thread(target=_job, daemon=True)
    t.start()
    return t


def fetch_listings(offset: int, limit: int) -> List[Listing]:
    db = SessionLocal()
    try:
        q = (
            db.query(Listing)
            .order_by(Listing.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(q)
    finally:
        db.close()


def make_main_menu():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    btn_run = types.KeyboardButton("🚀 Запустить парсер")
    btn_status = types.KeyboardButton("📊 Статус парсера")
    btn_journal = types.KeyboardButton("🗂️ Журнал объектов")
    btn_search = types.KeyboardButton("🔎 Поиск объектов")
    btn_settings = types.KeyboardButton("⚙️ Настройки")
    btn_db_stats = types.KeyboardButton("📈 Статистика БД")
    kb.row(btn_run, btn_status)
    kb.row(btn_journal, btn_search)
    kb.row(btn_settings, btn_db_stats)
    return kb


def make_journal_markup(page: int, page_size: int, has_more: bool):
    markup = types.InlineKeyboardMarkup()
    buttons = []
    if page > 0:
        buttons.append(types.InlineKeyboardButton("⬅️ Назад", callback_data=f"journal:{page-1}"))
    if has_more:
        buttons.append(types.InlineKeyboardButton("Вперёд ➡️", callback_data=f"journal:{page+1}"))
    if buttons:
        markup.row(*buttons)
    return markup


@bot.message_handler(commands=["start", "help"])
def cmd_start(m: types.Message):
    bot.send_message(m.chat.id, "Выберите действие:", reply_markup=make_main_menu())


@bot.message_handler(func=lambda m: m.text == "🚀 Запустить парсер")
def handle_run_parser(m: types.Message):
    bot.reply_to(m, "Запускаю парсер... Это может занять время.")
    run_parser()


@bot.message_handler(func=lambda m: m.text == "📊 Статус парсера")
def handle_parser_status(m: types.Message):
    db_ok = False
    total = 0
    last_dt: datetime | None = None
    today_count = 0
    tz = timezone(timedelta(hours=7))  # UTC+7
    try:
        db = SessionLocal()
        db_ok = True
        total = db.query(Listing).count()
        last = db.query(Listing).order_by(Listing.created_at.desc()).first()
        if last:
            # DB stores naive UTC (datetime.utcnow). Treat as UTC and convert to UTC+7 for display
            last_dt = last.created_at.replace(tzinfo=timezone.utc).astimezone(tz)
        # today's count using local day (UTC+7)
        now_local = datetime.now(tz)
        start_local = datetime(year=now_local.year, month=now_local.month, day=now_local.day, tzinfo=tz)
        # Convert boundary to UTC naive to compare with stored naive UTC
        start_utc_naive = start_local.astimezone(timezone.utc).replace(tzinfo=None)
        today_count = db.query(Listing).filter(Listing.created_at >= start_utc_naive).count()
    except Exception:
        db_ok = False
    finally:
        try:
            db.close()
        except Exception:
            pass

    db_status = "✅ Найдена" if db_ok else "❌ Не найдена"
    last_str = last_dt.strftime("%Y-%m-%d %H:%M:%S") if last_dt else "—"

    text = (
        "<b>📊 Статус парсера</b>\n\n"
        f"🗄️ База данных: {db_status}\n"
        f"📦 Всего объектов: {total}\n"
        f"🕒 Последнее обновление: {last_str}\n"
        f"📅 За сегодня: {today_count}"
    )

    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="back:menu"))
    bot.send_message(m.chat.id, text, reply_markup=kb)


def format_listing(item: Listing) -> str:
    parts = []
    if item.title:
        parts.append(f"<b>{item.title}</b>")
    if item.price_text:
        parts.append(f"💰 Цена: {item.price_text}")
    if item.address:
        parts.append(f"📍 Адрес: {item.address}")
    if item.bail_text:
        parts.append(f"💼 Залог: {item.bail_text}")
    if item.tax_text:
        parts.append(f"🧾 Комиссия: {item.tax_text}")
    if item.services_text:
        parts.append(f"🏷️ ЖКУ: {item.services_text}")
    return "\n".join(parts)


def make_listing_markup(item: Listing, page: int, has_more: bool, with_nav: bool):
    markup = types.InlineKeyboardMarkup()
    row1 = []
    if item.link:
        row1.append(types.InlineKeyboardButton("🔗 Открыть на Avito", url=item.link))
    row1.append(types.InlineKeyboardButton("↩️ К списку", callback_data=f"journal:{page}"))
    if row1:
        markup.row(*row1)
    if with_nav:
        nav = []
        if page > 0:
            nav.append(types.InlineKeyboardButton("⬅️ Назад", callback_data=f"journal:{page-1}"))
        if has_more:
            nav.append(types.InlineKeyboardButton("Вперёд ➡️", callback_data=f"journal:{page+1}"))
        if nav:
            markup.row(*nav)
    return markup


@bot.message_handler(func=lambda m: m.text == "🗂️ Журнал объектов")
def handle_journal(m: types.Message):
    page = 0
    page_size = 5
    items = fetch_listings(page * page_size, page_size + 1)
    has_more = len(items) > page_size
    items = items[:page_size]
    if not items:
        bot.reply_to(m, "Пока нет записей в базе данных.")
        return
    # Send each item separately, with photo if available
    for idx, item in enumerate(items):
        caption = format_listing(item)
        photo_url = None
        if getattr(item, "images", None):
            try:
                if isinstance(item.images, list) and item.images:
                    photo_url = item.images[0]
            except Exception:
                photo_url = None
        with_nav = idx == len(items) - 1
        if photo_url:
            try:
                bot.send_photo(m.chat.id, photo=photo_url, caption=caption, reply_markup=make_listing_markup(item, page, has_more, with_nav))
            except Exception:
                bot.send_message(m.chat.id, caption, reply_markup=make_listing_markup(item, page, has_more, with_nav))
        else:
            bot.send_message(m.chat.id, caption, reply_markup=make_listing_markup(item, page, has_more, with_nav))


@bot.message_handler(func=lambda m: m.text == "🔎 Поиск объектов")
def handle_search(m: types.Message):
    bot.reply_to(m, "Поиск объектов пока в разработке. Уточните фильтры в будущем обновлении.")


@bot.callback_query_handler(func=lambda c: c.data and c.data.startswith("journal:"))
def cb_journal(c: types.CallbackQuery):
    try:
        _, page_str = c.data.split(":", 1)
        page = int(page_str)
    except Exception:
        page = 0
    page_size = 5
    items = fetch_listings(page * page_size, page_size + 1)
    has_more = len(items) > page_size
    items = items[:page_size]
    # Clear callback notification (ignore if too old/invalid)
    try:
        bot.answer_callback_query(c.id, cache_time=1)
    except Exception:
        pass
    if not items:
        bot.send_message(c.message.chat.id, "Нет записей")
        return
    for idx, item in enumerate(items):
        caption = format_listing(item)
        photo_url = None
        if getattr(item, "images", None):
            try:
                if isinstance(item.images, list) and item.images:
                    photo_url = item.images[0]
            except Exception:
                photo_url = None
        with_nav = idx == len(items) - 1
        if photo_url:
            try:
                bot.send_photo(c.message.chat.id, photo=photo_url, caption=caption, reply_markup=make_listing_markup(item, page, has_more, with_nav))
            except Exception:
                bot.send_message(c.message.chat.id, caption, reply_markup=make_listing_markup(item, page, has_more, with_nav))
        else:
            bot.send_message(c.message.chat.id, caption, reply_markup=make_listing_markup(item, page, has_more, with_nav))


@bot.callback_query_handler(func=lambda c: c.data == "back:menu")
def cb_back_menu(c: types.CallbackQuery):
    try:
        bot.answer_callback_query(c.id, cache_time=1)
    except Exception:
        pass
    bot.send_message(c.message.chat.id, "Выберите действие:", reply_markup=make_main_menu())


@bot.callback_query_handler(func=lambda c: c.data == "settings:main")
def cb_settings_main(c: types.CallbackQuery):
    try:
        bot.answer_callback_query(c.id, cache_time=1)
    except Exception:
        pass
    bot.send_message(c.message.chat.id, settings_main_text(), reply_markup=settings_main_kb())


@bot.callback_query_handler(func=lambda c: c.data == "settings:auto")
def cb_settings_auto(c: types.CallbackQuery):
    try:
        bot.answer_callback_query(c.id, cache_time=1)
    except Exception:
        pass
    bot.send_message(c.message.chat.id, render_autoparse_text(), reply_markup=autoparse_menu_kb())


@bot.callback_query_handler(func=lambda c: c.data == "auto:toggle")
def cb_auto_toggle(c: types.CallbackQuery):
    AUTOPARSE_CONFIG["enabled"] = not AUTOPARSE_CONFIG["enabled"]
    try:
        bot.answer_callback_query(c.id, cache_time=1)
    except Exception:
        pass
    bot.edit_message_text(render_autoparse_text(), chat_id=c.message.chat.id, message_id=c.message.message_id, reply_markup=autoparse_menu_kb())


@bot.callback_query_handler(func=lambda c: c.data == "auto:days")
def cb_auto_days(c: types.CallbackQuery):
    try:
        bot.answer_callback_query(c.id, cache_time=1)
    except Exception:
        pass
    text = "<b>📆 Дни недели</b>\nВыбранные дни: " + render_days_short(AUTOPARSE_CONFIG["days"]) + "\n\nНажмите на день для добавления/удаления:"
    bot.send_message(c.message.chat.id, text, reply_markup=days_menu_kb())


@bot.callback_query_handler(func=lambda c: c.data.startswith("auto:day:"))
def cb_auto_day_toggle(c: types.CallbackQuery):
    try:
        _, _, idx_str = c.data.split(":")
        idx = int(idx_str)
    except Exception:
        return
    if idx in AUTOPARSE_CONFIG["days"]:
        AUTOPARSE_CONFIG["days"].remove(idx)
    else:
        AUTOPARSE_CONFIG["days"].append(idx)
        AUTOPARSE_CONFIG["days"].sort()
    try:
        bot.answer_callback_query(c.id, cache_time=1)
    except Exception:
        pass
    text = "<b>📆 Дни недели</b>\nВыбранные дни: " + render_days_short(AUTOPARSE_CONFIG["days"]) + "\n\nНажмите на день для добавления/удаления:"
    bot.edit_message_text(text, chat_id=c.message.chat.id, message_id=c.message.message_id, reply_markup=days_menu_kb())


@bot.callback_query_handler(func=lambda c: c.data == "auto:interval")
def cb_auto_interval(c: types.CallbackQuery):
    AUTOPARSE_CONFIG["mode"] = "interval"
    try:
        bot.answer_callback_query(c.id, cache_time=1)
    except Exception:
        pass
    text = "<b>⏱️ Настройка интервала автозапуска</b>\n\n"
    text += (
        f"Текущий режим: по интервалу\nИнтервал: {AUTOPARSE_CONFIG['interval_value']} {AUTOPARSE_CONFIG['interval_unit']}\n"
    )
    text += "\nДля переключения в режим по времени — откройте раздел ‘Время’."
    bot.send_message(c.message.chat.id, text, reply_markup=interval_menu_kb())


@bot.callback_query_handler(func=lambda c: c.data.startswith("auto:intunit:"))
def cb_auto_interval_unit(c: types.CallbackQuery):
    unit = c.data.split(":")[-1]
    AUTOPARSE_CONFIG["interval_unit"] = unit
    AUTOPARSE_CONFIG["mode"] = "interval"
    try:
        bot.answer_callback_query(c.id, cache_time=1)
    except Exception:
        pass
    bot.edit_message_reply_markup(c.message.chat.id, c.message.message_id, reply_markup=interval_menu_kb())


@bot.callback_query_handler(func=lambda c: c.data.startswith("auto:intval:"))
def cb_auto_interval_value(c: types.CallbackQuery):
    try:
        val = int(c.data.split(":")[-1])
    except Exception:
        return
    AUTOPARSE_CONFIG["interval_value"] = val
    AUTOPARSE_CONFIG["mode"] = "interval"
    try:
        bot.answer_callback_query(c.id, cache_time=1)
    except Exception:
        pass
    bot.edit_message_reply_markup(c.message.chat.id, c.message.message_id, reply_markup=interval_menu_kb())


@bot.callback_query_handler(func=lambda c: c.data == "auto:times")
def cb_auto_times(c: types.CallbackQuery):
    AUTOPARSE_CONFIG["mode"] = "time"
    try:
        bot.answer_callback_query(c.id, cache_time=1)
    except Exception:
        pass
    text = "<b>🕒 Настройка времени автозапуска</b>\n\nТекущие времена: " + (", ".join(AUTOPARSE_CONFIG["times"]) or "—")
    bot.send_message(c.message.chat.id, text, reply_markup=times_menu_kb())


@bot.callback_query_handler(func=lambda c: c.data.startswith("auto:time:"))
def cb_auto_time_modify(c: types.CallbackQuery):
    parts = c.data.split(":")
    if len(parts) < 4:
        return
    action, value = parts[2], parts[3]
    if action == "add" and value not in AUTOPARSE_CONFIG["times"]:
        AUTOPARSE_CONFIG["times"].append(value)
        AUTOPARSE_CONFIG["times"].sort()
        AUTOPARSE_CONFIG["mode"] = "time"
    elif action == "del" and value in AUTOPARSE_CONFIG["times"]:
        AUTOPARSE_CONFIG["times"].remove(value)
        AUTOPARSE_CONFIG["mode"] = "time"
    try:
        bot.answer_callback_query(c.id, cache_time=1)
    except Exception:
        pass
    bot.edit_message_reply_markup(c.message.chat.id, c.message.message_id, reply_markup=times_menu_kb())


@bot.message_handler(func=lambda m: m.text == "⚙️ Настройки")
def handle_settings(m: types.Message):
    bot.send_message(m.chat.id, settings_main_text(), reply_markup=settings_main_kb())


@bot.message_handler(func=lambda m: m.text == "📈 Статистика БД")
def handle_db_stats(m: types.Message):
    try:
        db = SessionLocal()
        total = db.query(Listing).count()
    finally:
        db.close()
    bot.reply_to(m, f"Всего записей в БД: {total}")


def main():
    print("Telegram bot started")
    bot.infinity_polling(skip_pending=True, timeout=20, long_polling_timeout=20)


if __name__ == "__main__":
    main()


