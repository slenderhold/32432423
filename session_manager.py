# =====================================================================
# session_manager.py
# Единая точка для всех Telethon-клиентов. Одна сессия = один клиент.
# Два клиента на один .session = файловый конфликт, поэтому всё через менеджер.
# Умеет читать api_id/api_hash из метафайла рядом с .session (см. tdata.py).
# =====================================================================
import json
import logging
from pathlib import Path

from telethon import TelegramClient

from config import API_ID, API_HASH

log = logging.getLogger(__name__)
SESSIONS_DIR = Path(__file__).resolve().parent / "sessions"
SESSIONS_DIR.mkdir(exist_ok=True)


class SessionManager:
    def __init__(self):
        self._clients: dict[str, TelegramClient] = {}

    @staticmethod
    def _norm(phone: str) -> str:
        return "".join(c for c in str(phone) if c.isdigit())

    def _path(self, phone: str) -> Path:
        return SESSIONS_DIR / self._norm(phone)

    def session_exists(self, phone: str) -> bool:
        return self._path(phone).with_suffix(".session").exists()

    def _credentials(self, phone: str) -> tuple[int, str]:
        """Читает api_id/api_hash из .json рядом с сессией; иначе дефолт из config."""
        meta = self._path(phone).with_suffix(".json")
        if meta.exists():
            try:
                d = json.loads(meta.read_text(encoding="utf-8"))
                return int(d["api_id"]), str(d["api_hash"])
            except Exception as e:
                log.warning(f"bad meta for {phone}: {e}")
        return API_ID, API_HASH

    async def get(self, phone: str, create: bool = False) -> TelegramClient | None:
        """Открытый авторизованный клиент или None. create=True — открыть даже если файла нет."""
        norm = self._norm(phone)
        if norm in self._clients:
            cl = self._clients[norm]
            if cl.is_connected():
                return cl
            try:
                await cl.disconnect()
            except Exception:
                pass
            del self._clients[norm]

        if not self.session_exists(phone) and not create:
            return None

        api_id, api_hash = self._credentials(phone)
        client = TelegramClient(str(self._path(phone)), api_id, api_hash)
        try:
            await client.connect()
        except Exception as e:
            log.error(f"connect {norm} failed: {e}")
            return None

        if not create and not await client.is_user_authorized():
            await client.disconnect()
            return None

        self._clients[norm] = client
        return client

    async def validate(self, phone: str) -> bool:
        """Живая проверка: подключиться, проверить авторизацию. Клиент остаётся открытым."""
        client = await self.get(phone)
        if not client:
            return False
        try:
            return await client.is_user_authorized()
        except Exception:
            await self.close(phone)
            return False

    async def close(self, phone: str):
        norm = self._norm(phone)
        client = self._clients.pop(norm, None)
        if client:
            try:
                await client.disconnect()
            except Exception:
                pass

    async def close_all(self):
        for phone in list(self._clients.keys()):
            await self.close(phone)


session_mgr = SessionManager()