"""Зачисление оплат CryptoBot: проверка по кнопке и фоновый опрос."""
import asyncio
import logging

from database import (
    claim_payment, get_pending_payments, set_payment_status, update_balance,
)
from keyboards import main_menu
from payments import get_cryptobot_invoices

logger = logging.getLogger(__name__)

POLL_SECONDS = 20


async def settle_cryptobot(bot, payment: dict, status: str) -> str:
    """
    Применяет статус счёта к платежу. Возвращает: "paid" | "expired" | "pending".
    Зачисление защищено claim_payment — деньги не начислятся дважды,
    даже если сработают и кнопка, и фоновый опрос одновременно.
    """
    if status == "paid":
        if await claim_payment(payment["id"]):
            credit = float(payment["amount"])
            await update_balance(payment["user_id"], credit)
            try:
                await bot.send_message(
                    payment["user_id"],
                    f"✅ <b>Оплата CryptoBot получена!</b>\n\n"
                    f"Зачислено: <b>{credit:.0f} ₽</b>\nБаланс обновлён.",
                    parse_mode="HTML",
                    reply_markup=main_menu(),
                )
            except Exception as e:
                logger.warning(f"notify user {payment['user_id']} failed: {e}")
        return "paid"
    if status == "expired":
        await set_payment_status(payment["id"], "expired")
        return "expired"
    return "pending"


async def watch_cryptobot(bot):
    """Каждые POLL_SECONDS проверяет неоплаченные счета CryptoBot и зачисляет оплаченные."""
    while True:
        try:
            pending = await get_pending_payments("cryptobot")
            if pending:
                statuses = await get_cryptobot_invoices([p["external_id"] for p in pending])
                for p in pending:
                    st = statuses.get(str(p["external_id"]))
                    if st:
                        await settle_cryptobot(bot, p, st)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.error(f"cryptobot watcher error: {e}")
        await asyncio.sleep(POLL_SECONDS)
