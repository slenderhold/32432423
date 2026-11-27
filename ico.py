"""ID премиум-эмодзи (custom emoji). Используются в кнопках (icon_custom_emoji_id)
и в тексте сообщений (<tg-emoji>)."""

CATALOG = "5766994197705921104"
PROFILE = "6035084557378654059"
HOW_TO_BUY = "6035353688619356485"
CONTEST = "6037175527846975726"
REFERRAL = "6033125983572201397"
SUPPORT = "6039605143601680423"
TOP_UP = "6039641775377748623"
PURCHASES = "5258024802010026053"
RULES = "5220197908342648622"
BACK = "6039539366177541657"
AGREE = "5321360343966958328"
CANCEL = "5202202712631944524"
REPEAT = "6030657343744644592"
MENU = "5764638872000533034"
STARS = "5897501460509234625"
XROCKET = "5415897719522744378"
CRYPTOBOT = "5361836987642815474"

# Категории / платформы
TG = "5330237710655306682"
DISCORD = "5325612636467903082"
STEAM = "5373144051690258848"
ROBLOX = "5199665928853277536"

# Служебные (по желанию — можно добавить свои ID, если есть)
CRYPTO = CRYPTOBOT          # алиас, чтобы не падало
DOWNLOAD = CATALOG          # алиас
PLUS = PURCHASES            # алиас
STATS = CATALOG             # алиас
LANGUAGE = MENU             # алиас
PROMO = CONTEST             # алиас


def tg(emoji_id: str, fallback: str = "•") -> str:
    """Премиум-эмодзи для текста сообщения (HTML)."""
    return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'