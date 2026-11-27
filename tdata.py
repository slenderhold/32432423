"""Загрузка и проверка Telegram-аккаунтов из tdata (Telegram Desktop).

Админ присылает ZIP с папкой tdata -> бот распаковывает, конвертирует в
Telethon-сессию (opentele), подключается и проверяет, что аккаунт живой.
api_id/api_hash, под которыми шла конвертация, сохраняются в .json рядом с
.session, чтобы session_manager мог переоткрыть её теми же ключами.
"""
import asyncio
import json
import logging
import shutil
import uuid
import zipfile
from pathlib import Path

log = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
SESSIONS_DIR = BASE_DIR / "sessions"
TMP_DIR = BASE_DIR / "tmp_tdata"
MAX_UNPACKED = 300 * 1024 * 1024


class TDataError(Exception):
    """Понятная пользователю ошибка проверки tdata."""


def _safe_extract(zip_path: Path, dest: Path) -> None:
    try:
        zf = zipfile.ZipFile(zip_path)
    except zipfile.BadZipFile:
        raise TDataError("Файл не похож на ZIP-архив. Запакуйте папку tdata в .zip")
    with zf:
        total = 0
        dest_resolved = dest.resolve()
        for info in zf.infolist():
            total += info.file_size
            if total > MAX_UNPACKED:
                raise TDataError("Архив слишком большой после распаковки.")
            target = (dest / info.filename).resolve()
            if dest_resolved not in target.parents and target != dest_resolved:
                raise TDataError("В архиве подозрительные пути.")
        zf.extractall(dest)


def _find_tdata(root: Path) -> Path | None:
    for key in root.rglob("key_datas"):
        if key.is_file():
            return key.parent
    return None


def _country_from_phone(phone: str) -> str:
    try:
        import phonenumbers
        from phonenumbers import geocoder
        num = phonenumbers.parse("+" + phone.lstrip("+"), None)
        return geocoder.country_name_for_number(num, "ru") or geocoder.description_for_number(num, "ru") or "—"
    except Exception:
        return "—"


_ID_ANCHORS = [
    (2_768_409, (2013, 11)),
    (11_538_514, (2014, 2)),
    (44_634_663, (2014, 5)),
    (100_000_000, (2015, 4)),
    (200_000_000, (2015, 12)),
    (300_000_000, (2016, 6)),
    (400_000_000, (2017, 1)),
    (500_000_000, (2017, 7)),
    (600_000_000, (2017, 12)),
    (700_000_000, (2018, 5)),
    (800_000_000, (2018, 9)),
    (1_000_000_000, (2019, 1)),
    (1_200_000_000, (2019, 7)),
    (1_500_000_000, (2020, 2)),
    (1_800_000_000, (2020, 8)),
    (2_000_000_000, (2020, 12)),
    (5_000_000_000, (2021, 8)),
    (5_500_000_000, (2022, 1)),
    (6_000_000_000, (2022, 8)),
    (6_500_000_000, (2023, 2)),
    (7_000_000_000, (2023, 11)),
    (7_500_000_000, (2024, 8)),
    (8_000_000_000, (2025, 1)),
]


def estimate_year_num(user_id) -> int | None:
    try:
        uid = int(user_id)
    except (TypeError, ValueError):
        return None
    if uid <= 0:
        return None
    if uid <= _ID_ANCHORS[0][0]:
        return _ID_ANCHORS[0][1][0]
    if uid >= _ID_ANCHORS[-1][0]:
        return _ID_ANCHORS[-1][1][0]
    for (id1, (y1, m1)), (id2, (y2, m2)) in zip(_ID_ANCHORS, _ID_ANCHORS[1:]):
        if id1 <= uid <= id2:
            months1, months2 = y1 * 12 + m1 - 1, y2 * 12 + m2 - 1
            months = months1 + (months2 - months1) * (uid - id1) / (id2 - id1)
            return int(months // 12)
    return None


def estimate_account_year(user_id) -> str:
    year = estimate_year_num(user_id)
    if year is None:
        return "—"
    try:
        if int(user_id) >= _ID_ANCHORS[-1][0]:
            return f"≈ {year}+"
    except (TypeError, ValueError):
        pass
    return f"≈ {year}"


def auto_subcategory(year: int | None) -> str | None:
    from config import OLD_MAX_YEAR
    if year is None:
        return None
    return "old" if year <= OLD_MAX_YEAR else "new"


async def inspect_zip(zip_path: Path) -> dict:
    try:
        from opentele.td import TDesktop
        from opentele.api import UseCurrentSession
        from telethon import functions
    except ImportError:
        raise TDataError("Не установлены библиотеки: pip install -r requirements.txt (telethon, opentele)")

    SESSIONS_DIR.mkdir(exist_ok=True)
    TMP_DIR.mkdir(exist_ok=True)
    work = TMP_DIR / uuid.uuid4().hex
    work.mkdir()
    tmp_session = SESSIONS_DIR / f"_tmp_{uuid.uuid4().hex}.session"
    client = None
    try:
        await asyncio.to_thread(_safe_extract, zip_path, work)
        tdata = _find_tdata(work)
        if not tdata:
            raise TDataError("В архиве не найдена папка tdata (нет файла key_datas).")

        try:
            tdesk = TDesktop(str(tdata))
        except Exception as e:
            raise TDataError(f"Не удалось прочитать tdata: {e}")
        if not tdesk.isLoaded():
            raise TDataError("tdata повреждена или защищена локальным паролем (passcode).")

        client = await tdesk.ToTelethon(session=str(tmp_session), flag=UseCurrentSession)

        # api_id/api_hash, под которыми реально шла конвертация — сохраняем рядом с сессией.
        api_id_used = getattr(client, "api_id", None) or getattr(getattr(tdesk, "api", None), "api_id", None)
        api_hash_used = getattr(client, "api_hash", None) or getattr(getattr(tdesk, "api", None), "api_hash", None)

        await asyncio.wait_for(client.connect(), timeout=30)

        if not await client.is_user_authorized():
            raise TDataError("❌ Невалид: сессия не авторизована (аккаунт вышел / забанен / сессия убита).")

        me = await client.get_me()
        if not me or not me.phone:
            raise TDataError("❌ Невалид: не удалось получить данные аккаунта.")

        has_password = False
        try:
            pwd = await client(functions.account.GetPasswordRequest())
            has_password = bool(pwd.has_password)
        except Exception:
            pass
        contacts = 0
        try:
            contacts = len(await client.get_contacts())
        except Exception:
            pass

        phone = "+" + me.phone.lstrip("+")
        info = {
            "phone": phone,
            "country": _country_from_phone(me.phone),
            "premium": "Да" if getattr(me, "premium", False) else "Нет",
            "has_password": has_password,
            "contacts": contacts,
            "name": " ".join(filter(None, [me.first_name, me.last_name])) or "—",
            "username": me.username or "—",
            "user_id": me.id,
            "year": estimate_account_year(me.id),
            "year_num": estimate_year_num(me.id),
            "auto_sub": auto_subcategory(estimate_year_num(me.id)),
            "api_id": api_id_used,
            "api_hash": api_hash_used,
        }
        await client.disconnect()
        client = None

        final = SESSIONS_DIR / f"{me.phone}.session"
        if final.exists():
            final.unlink()
        shutil.move(str(tmp_session), final)

        # Метафайл с api_id/api_hash — session_manager переоткроет сессию теми же ключами.
        if api_id_used and api_hash_used:
            meta = SESSIONS_DIR / f"{me.phone}.json"
            meta.write_text(json.dumps({"api_id": int(api_id_used), "api_hash": str(api_hash_used)}))
        else:
            log.warning(f"no api_id/api_hash extracted for {phone}, session_manager will use defaults")

        info["session_file"] = final.name
        return info
    except TDataError:
        raise
    except asyncio.TimeoutError:
        raise TDataError("Таймаут подключения к Telegram. Проверьте интернет/прокси.")
    except Exception as e:
        log.exception("tdata check failed")
        raise TDataError(f"❌ Невалид: {type(e).__name__}: {e}")
    finally:
        if client:
            try:
                await client.disconnect()
            except Exception:
                pass
        shutil.rmtree(work, ignore_errors=True)
        for suffix in ("", "-journal"):
            p = Path(str(tmp_session) + suffix) if suffix else tmp_session
            if p.exists():
                try:
                    p.unlink()
                except Exception:
                    pass