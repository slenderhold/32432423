"""
Платежи: xRocket + CryptoBot + Telegram Stars
"""
import aiohttp
import logging
from typing import Optional

from config import XROCKET_TOKEN, CRYPTOBOT_TOKEN, CRYPTOBOT_API

logger = logging.getLogger(__name__)

XROCKET_BASE = "https://pay.api.xrocket.exchange/api/v1"


async def create_xrocket_invoice(amount_rub: float, user_id: int, description: str = "Пополнение баланса") -> Optional[dict]:
    """
    Создаёт инвойс в xRocket.
    Возвращает dict с link и id или None при ошибке.
    """
    if not XROCKET_TOKEN:
        return None

    # xRocket работает в крипте, для простоты берём USDT ≈ 1:90-100 руб
    # Можно уточнить курс, пока фиксируем ~95 руб за 1 USDT
    usdt_amount = round(amount_rub / 95, 2)
    if usdt_amount < 0.1:
        usdt_amount = 0.1

    payload = {
        "priceAmount": str(usdt_amount),
        "priceCurrency": "USDT",
        "numPayments": 1,
        "description": description,
        "payload": str(user_id),  # чтобы знать кому зачислять
        "expiresIn": 3600,
    }

    headers = {
        "Authorization": f"Bearer {XROCKET_TOKEN}",
        "Content-Type": "application/json",
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(f"{XROCKET_BASE}/invoices", json=payload, headers=headers, timeout=15) as resp:
                data = await resp.json()
                if resp.status in (200, 201):
                    # разные версии API могут возвращать по-разному
                    inv = data.get("data") or data
                    link = inv.get("link") or inv.get("webLink") or inv.get("payUrl") or inv.get("url")
                    inv_id = inv.get("id") or inv.get("invoiceId")
                    return {"id": inv_id, "link": link, "amount_usdt": usdt_amount, "raw": inv}
                logger.error(f"xRocket error {resp.status}: {data}")
                return None
    except Exception as e:
        logger.error(f"xRocket request failed: {e}")
        return None


async def check_xrocket_invoice(invoice_id: str) -> Optional[dict]:
    """Проверяет статус инвойса."""
    if not XROCKET_TOKEN or not invoice_id:
        return None
    headers = {"Authorization": f"Bearer {XROCKET_TOKEN}"}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{XROCKET_BASE}/invoices/{invoice_id}", headers=headers, timeout=10) as resp:
                data = await resp.json()
                if resp.status == 200:
                    return data.get("data") or data
    except Exception as e:
        logger.error(f"check invoice failed: {e}")
    return None


# ======================= CryptoBot (Crypto Pay API) =======================
# Документация: https://help.crypt.bot/crypto-pay-api

async def _cryptobot_call(http_method: str, method: str, params: dict | None = None) -> Optional[dict]:
    """Вызов Crypto Pay API. Возвращает поле result или None при любой ошибке."""
    if not CRYPTOBOT_TOKEN:
        return None
    headers = {"Crypto-Pay-API-Token": CRYPTOBOT_TOKEN}
    url = f"{CRYPTOBOT_API}/{method}"
    try:
        timeout = aiohttp.ClientTimeout(total=15)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            if http_method == "POST":
                resp_cm = session.post(url, json=params or {}, headers=headers)
            else:
                resp_cm = session.get(url, params=params or {}, headers=headers)
            async with resp_cm as resp:
                data = await resp.json(content_type=None)
        if data.get("ok"):
            return data.get("result")
        logger.error(f"CryptoBot {method} error: {data.get('error') or data}")
    except Exception as e:
        logger.error(f"CryptoBot {method} request failed: {e}")
    return None


async def create_cryptobot_invoice(amount_rub: float, user_id: int,
                                   description: str = "Пополнение баланса") -> Optional[dict]:
    """
    Создаёт счёт в CryptoBot на сумму в рублях (клиент сам выбирает монету).
    Возвращает {"id": ..., "link": ...} или None.
    """
    result = await _cryptobot_call("POST", "createInvoice", {
        "currency_type": "fiat",
        "fiat": "RUB",
        "amount": f"{amount_rub:.2f}",
        "description": description[:1024],
        "payload": str(user_id),
        "expires_in": 3600,
        "allow_comments": False,
        "allow_anonymous": False,
    })
    if not result:
        return None
    link = result.get("bot_invoice_url") or result.get("pay_url")
    inv_id = result.get("invoice_id")
    if not link or inv_id is None:
        logger.error(f"CryptoBot: unexpected createInvoice result: {result}")
        return None
    return {"id": str(inv_id), "link": link}


async def get_cryptobot_invoices(invoice_ids: list[str]) -> dict[str, str]:
    """Возвращает {invoice_id: status} (active / paid / expired) для списка счетов."""
    ids = [str(i) for i in invoice_ids if i]
    if not ids:
        return {}
    result = await _cryptobot_call("GET", "getInvoices", {"invoice_ids": ",".join(ids)})
    if not result:
        return {}
    items = result.get("items", []) if isinstance(result, dict) else result
    return {str(it.get("invoice_id")): it.get("status", "") for it in items}
