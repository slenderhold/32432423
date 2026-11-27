import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramRetryAfter, TelegramUnauthorizedError

from config import BOT_TOKEN
from database import init_db
from handlers import user, admin
from config import CRYPTOBOT_TOKEN
from payment_watcher import watch_cryptobot

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)


async def wait_if_flood(coro, label="request"):
    for attempt in range(5):
        try:
            return await coro
        except TelegramRetryAfter as e:
            wait = int(getattr(e, "retry_after", 15)) + 2
            logger.warning(f"Flood control: wait {wait}s...")
            await asyncio.sleep(wait)
        except TelegramUnauthorizedError:
            logger.error("Wrong BOT_TOKEN!")
            raise
    raise RuntimeError("Too many floods")


async def main():
    if not BOT_TOKEN or not BOT_TOKEN.strip():
        print("ERROR: BOT_TOKEN empty. Fill .env or run start_bot.bat")
        sys.exit(1)

    print("Starting bot...")
    await init_db()

    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.include_router(admin.router)
    dp.include_router(user.router)

    me = await wait_if_flood(bot.get_me(), "getMe")
    print(f"OK! Bot @{me.username} is running")
    print("Open Telegram and send /start to the bot")
    print("Press Ctrl+C to stop")
    print("-" * 40)

    watcher = None
    if CRYPTOBOT_TOKEN:
        watcher = asyncio.create_task(watch_cryptobot(bot))
        print("CryptoBot: автозачисление оплат включено")

    try:
        await dp.start_polling(
            bot,
            allowed_updates=["message", "callback_query", "pre_checkout_query"],
        )
    finally:
        if watcher:
            watcher.cancel()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nStopped")
    except Exception:
        logging.exception("Error")
        input("Press Enter to close...")
        sys.exit(1)
