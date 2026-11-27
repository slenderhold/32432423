import os
from pathlib import Path
from dotenv import load_dotenv

# Загружаем .env из папки проекта независимо от текущей рабочей директории.
BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"
load_dotenv(dotenv_path=ENV_FILE, override=False)

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip().strip('"').strip("'")

_admin_raw = os.getenv("ADMIN_IDS", "").strip()
ADMIN_IDS = []
for item in _admin_raw.split(","):
    item = item.strip()
    if item.isdigit():
        ADMIN_IDS.append(int(item))

SHOP_NAME = "HerobrinShop"

# Автокатегория при загрузке tdata: аккаунты с оценочным годом <= OLD_MAX_YEAR — «Старые»,
# остальные — «Новые». Можно переопределить в .env: OLD_MAX_YEAR=2021
try:
    OLD_MAX_YEAR = int(os.getenv("OLD_MAX_YEAR", "2022") or "2022")
except ValueError:
    OLD_MAX_YEAR = 2022

# API credentials. По умолчанию — официальные ключи Telegram Desktop (2040),
# те же, что opentele использует при конвертации tdata. Сессия, созданная с этими
# ключами, должна открываться с этими же ключами — иначе Telegram не узнает auth_key.
# Свой api_id с my.telegram.org можно вписать через .env.
API_ID = int(os.getenv("API_ID", "2040") or "2040")
API_HASH = os.getenv("API_HASH", "b18441a1ff607e10a989891a5462e627").strip()

CRYPTOBOT_TOKEN = os.getenv("CRYPTOBOT_TOKEN", "").strip().strip('"').strip("'")
# Для тестов можно поставить CRYPTOBOT_API=https://testnet-pay.crypt.bot/api
CRYPTOBOT_API = os.getenv("CRYPTOBOT_API", "https://pay.crypt.bot/api").strip().rstrip("/")
XROCKET_TOKEN = os.getenv("XROCKET_TOKEN", "").strip()

try:
    REFERRAL_PERCENT = float(os.getenv("REFERRAL_PERCENT", "10") or "10")
except ValueError:
    REFERRAL_PERCENT = 10.0

# Сколько секунд ждём код подтверждения от Telegram, прежде чем вернуть деньги.
try:
    CODE_TIMEOUT = int(os.getenv("CODE_TIMEOUT", "600") or "600")
except ValueError:
    CODE_TIMEOUT = 600

# Кулдаун после refund, в течение которого лот не показывается в каталоге
# (покупатель успевает войти со старым кодом, новый покупатель не влезает).
try:
    REFUND_COOLDOWN = int(os.getenv("REFUND_COOLDOWN", "300") or "300")
except ValueError:
    REFUND_COOLDOWN = 300
