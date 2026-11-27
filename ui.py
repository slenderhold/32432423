"""Показ экранов: баннер + текст, нативные таблицы (Rich Messages, Bot API 10.1+)."""
import asyncio
import logging
from html import escape
from pathlib import Path

import aiohttp
from aiogram.types import CallbackQuery, FSInputFile

from config import BOT_TOKEN
from database import get_screen_extra, set_screen_extra

log = logging.getLogger(__name__)
BANNER_DIR = Path(__file__).resolve().parent / "banners"

# Лимиты Telegram для rich-сообщений: 32768 символов, 20 колонок. Нам хватает с запасом,
# но длинные значения (например, имя) всё равно режем, чтобы таблица не «ехала».
_MAX_CELL = 64


def _cell(value) -> str:
    """Текст ячейки: только inline-содержимое, экранированное, без переносов строк."""
    text = " ".join(str(value if value not in (None, "") else "—").split())
    if len(text) > _MAX_CELL:
        text = text[: _MAX_CELL - 1] + "…"
    return escape(text, quote=False)


def rich_table(title: str, rows: list[tuple[str, object]],
               headers: tuple[str, str] = ("Параметр", "Значение"),
               footer: str | None = None) -> str:
    """HTML rich-сообщения: заголовок + настоящая таблица (с шапкой, рамкой и зеброй)."""
    out = [f"<h3>{escape(title, quote=False)}</h3>", "<table bordered striped>"]
    out.append(f"<tr><th>{_cell(headers[0])}</th><th>{_cell(headers[1])}</th></tr>")
    for key, value in rows:
        out.append(f"<tr><td><b>{_cell(key)}</b></td><td>{_cell(value)}</td></tr>")
    out.append("</table>")
    if footer:
        out.append(f"<p><i>{escape(footer, quote=False)}</i></p>")
    return "".join(out)


async def _safe_delete(bot, chat_id: int, message_id: int | None):
    if not message_id:
        return
    try:
        await bot.delete_message(chat_id, message_id)
    except Exception:
        pass


async def _send_rich(chat_id: int, html: str, markup) -> bool:
    """sendRichMessage напрямую через HTTP — работает на любой версии aiogram."""
    payload = {"chat_id": chat_id, "rich_message": {"html": html}}
    if markup is not None:
        payload["reply_markup"] = markup.model_dump(mode="json", exclude_none=True)
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendRichMessage"
    for attempt in range(2):
        try:
            async with aiohttp.ClientSession() as s:
                async with s.post(url, json=payload, timeout=aiohttp.ClientTimeout(total=20)) as r:
                    data = await r.json(content_type=None)
            if data.get("ok"):
                return True
            retry = (data.get("parameters") or {}).get("retry_after")
            if retry and attempt == 0:  # flood control — подождём и повторим один раз
                await asyncio.sleep(min(int(retry), 10) + 1)
                continue
            log.warning("sendRichMessage failed: %s", data.get("description"))
        except Exception as e:
            log.warning("sendRichMessage error: %s", e)
        break
    return False


async def _send_banner(bot, chat_id: int, banner: str):
    try:
        return await bot.send_photo(chat_id, FSInputFile(BANNER_DIR / banner))
    except Exception as e:
        log.warning("banner %s not sent: %s", banner, e)
        return None


async def _drop_old_banner(bot, chat_id: int):
    await _safe_delete(bot, chat_id, await get_screen_extra(chat_id))
    await set_screen_extra(chat_id, None)


async def render(callback: CallbackQuery, text: str, kb, banner: str | None = None,
                 rich_html: str | None = None):
    """Заменяет текущий экран новым: [баннер] + текст/таблица + клавиатура.

    banner    — имя файла в banners/
    rich_html — если задан, текст показывается нативной таблицей (rich message),
                а при ошибке — обычным текстом `text` (fallback).
    """
    bot, chat_id = callback.bot, callback.message.chat.id
    await _safe_delete(bot, chat_id, callback.message.message_id)
    await _drop_old_banner(bot, chat_id)

    if rich_html:
        banner_msg = await _send_banner(bot, chat_id, banner) if banner else None
        if await _send_rich(chat_id, rich_html, kb):
            if banner_msg:
                await set_screen_extra(chat_id, banner_msg.message_id)
            return
        await _safe_delete(bot, chat_id, banner_msg.message_id if banner_msg else None)

    if banner:
        try:
            await bot.send_photo(chat_id, FSInputFile(BANNER_DIR / banner), caption=text,
                                 reply_markup=kb, parse_mode="HTML")
            return
        except Exception as e:
            log.warning("banner %s failed, sending text: %s", banner, e)
    await bot.send_message(chat_id, text, reply_markup=kb, parse_mode="HTML")


async def send_screen(message, text: str, kb, banner: str | None = None):
    """То же, но для обычного сообщения (/start)."""
    await _drop_old_banner(message.bot, message.chat.id)
    if banner:
        try:
            await message.answer_photo(FSInputFile(BANNER_DIR / banner), caption=text,
                                       reply_markup=kb, parse_mode="HTML")
            return
        except Exception as e:
            log.warning("banner %s failed, sending text: %s", banner, e)
    await message.answer(text, reply_markup=kb, parse_mode="HTML")
