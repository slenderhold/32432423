# code_watcher.py
import asyncio
import logging
import re

from telethon import events

from config import CODE_TIMEOUT
from database import (
    get_purchase, update_purchase_status, update_balance,
    unclaim_product, get_purchase_message_id,
)
from session_manager import session_mgr

log = logging.getLogger(__name__)
CODE_RE = re.compile(r"\b(\d{4,6})\b")
_active: dict[int, asyncio.Task] = {}


async def _update_purchase_message(bot, purchase_id: int, user_id: int, phone: str, status: str):
    """Редактирует исходное сообщение «Покупка успешна» после выдачи/возврата."""
    msg_id = await get_purchase_message_id(purchase_id)
    if not msg_id:
        return

    if status == "code_sent":
        new_text = (
            f"✅ <b>Код выдан</b>\n\n"
            f"📱 Номер: <code>{phone}</code>\n\n"
            f"Код подтверждения отправлен выше в этом чате.\n"
            f"Войдите и смените пароль 2FA."
        )
    elif status == "refunded":
        new_text = (
            f"💸 <b>Возврат средств</b>\n\n"
            f"📱 Номер: <code>{phone}</code>\n\n"
            f"Код не пришёл. Средства возвращены на баланс.\n"
            f"Лот снова доступен для покупки."
        )
    else:
        return

    try:
        await bot.edit_message_text(
            chat_id=user_id,
            message_id=msg_id,
            text=new_text,
            parse_mode="HTML",
            reply_markup=None,
        )
    except Exception as e:
        log.warning(f"edit purchase msg failed: {e}")


async def _refund(bot, purchase: dict, reason: str):
    price = float(purchase.get("price") or 0)
    if price > 0:
        await update_balance(purchase["user_id"], price)
    await update_purchase_status(purchase["id"], "refunded")
    await unclaim_product(purchase["product_id"])

    reason_text = {
        "timeout": "Код подтверждения не пришёл за отведённое время.",
        "session_lost": "Сессия аккаунта перестала отвечать.",
    }.get(reason, "Возврат по технической причине.")

    try:
        await bot.send_message(
            purchase["user_id"],
            f"💸 <b>Возврат средств</b>\n\n"
            f"{reason_text}\n\n"
            f"Сумма <b>{price:.0f} ₽</b> возвращена на баланс.\n"
            f"Лот снова доступен для покупки.",
            parse_mode="HTML",
        )
    except Exception as e:
        log.warning(f"refund notify failed: {e}")


async def _watch(bot, phone: str, purchase_id: int, user_id: int):
    client = await session_mgr.get(phone)
    if not client:
        purchase = await get_purchase(purchase_id)
        if purchase and purchase["status"] == "waiting_code":
            await _refund(bot, purchase, "session_lost")
            await _update_purchase_message(bot, purchase_id, user_id, phone, "refunded")
        _active.pop(purchase_id, None)
        return

    got = {"code": None}
    done = asyncio.Event()

    @client.on(events.NewMessage(from_users=777000))
    async def handler(event):
        if got["code"]:
            return
        text = event.raw_text or ""
        m = CODE_RE.search(text)
        if not m:
            return
        got["code"] = m.group(1)

        # 1. статус в БД сначала
        await update_purchase_status(purchase_id, "code_sent")

        # 2. отправляем код
        try:
            await bot.send_message(
                user_id,
                f"🔑 <b>Код подтверждения:</b>\n\n"
                f"<code>{got['code']}</code>\n\n"
                f"Введите его в Telegram на устройстве входа.\n"
                f"После входа смените пароль 2FA.",
                parse_mode="HTML",
            )
        except Exception as e:
            log.error(f"send code failed: {e}")

        # 3. редактируем исходное сообщение
        try:
            await _update_purchase_message(bot, purchase_id, user_id, phone, "code_sent")
        except Exception as e:
            log.warning(f"edit original failed: {e}")

        done.set()

    try:
        try:
            await asyncio.wait_for(done.wait(), timeout=CODE_TIMEOUT)
        except asyncio.TimeoutError:
            if got["code"]:
                return
            purchase = await get_purchase(purchase_id)
            if purchase and purchase["status"] == "waiting_code":
                await _refund(bot, purchase, "timeout")
                await _update_purchase_message(bot, purchase_id, user_id, phone, "refunded")
            return
    finally:
        try:
            client.remove_event_handler(handler)
        except Exception:
            pass
        await session_mgr.close(phone)
        _active.pop(purchase_id, None)


async def start_watcher(bot, phone: str, purchase_id: int, user_id: int):
    if purchase_id in _active:
        return
    _active[purchase_id] = asyncio.create_task(
        _watch(bot, phone, purchase_id, user_id)
    )


async def stop_watcher(purchase_id: int):
    task = _active.pop(purchase_id, None)
    if task and not task.done():
        task.cancel()