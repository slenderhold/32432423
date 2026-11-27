# keyboards.py
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import InlineKeyboardButton as _IKB

import ico


def InlineKeyboardButton(text, callback_data=None, url=None, icon=None, **kw):
    """
    Обёртка над aiogram.InlineKeyboardButton:
    icon — строка с ID кастомного эмодзи (ico.TG и т.п.), передаётся в icon_custom_emoji_id.
    Без префикса текста — Telegram сам ставит иконку.
    """
    params = {"text": text}
    if callback_data is not None:
        params["callback_data"] = callback_data
    if url is not None:
        params["url"] = url
    if icon is not None:
        params["icon_custom_emoji_id"] = str(icon)
    params.update(kw)
    return _IKB(**params)


# ---------- главное меню ----------
def main_menu():
    b = InlineKeyboardBuilder()
    b.row(
        InlineKeyboardButton(text="Каталог", icon=ico.CATALOG, callback_data="catalog"),
        InlineKeyboardButton(text="Профиль", icon=ico.PROFILE, callback_data="profile"),
    )
    b.row(
        InlineKeyboardButton(text="Пополнить", icon=ico.TOP_UP, callback_data="top_up"),
        InlineKeyboardButton(text="Как купить", icon=ico.HOW_TO_BUY, callback_data="how_to_buy"),
    )
    b.row(
        InlineKeyboardButton(text="Конкурс", icon=ico.CONTEST, callback_data="contest"),
        InlineKeyboardButton(text="Рефералка", icon=ico.REFERRAL, callback_data="referral"),
    )
    b.row(
        InlineKeyboardButton(text="Поддержка", icon=ico.SUPPORT, callback_data="support"),
        InlineKeyboardButton(text="Язык", icon=ico.MENU, callback_data="language"),
    )
    return b.as_markup()


def profile_menu():
    b = InlineKeyboardBuilder()
    b.row(
        InlineKeyboardButton(text="Мои покупки", icon=ico.PURCHASES, callback_data="my_purchases"),
        InlineKeyboardButton(text="Промокоды", icon=ico.CONTEST, callback_data="promo_codes"),
    )
    b.row(
        InlineKeyboardButton(text="Пополнить", icon=ico.TOP_UP, callback_data="top_up"),
        InlineKeyboardButton(text="Правила", icon=ico.RULES, callback_data="rules"),
    )
    b.row(InlineKeyboardButton(text="Назад", icon=ico.BACK, callback_data="back_main"))
    return b.as_markup()


# ---------- каталог ----------
def catalog_menu():
    b = InlineKeyboardBuilder()
    b.row(
        InlineKeyboardButton(text="Telegram", icon=ico.TG, callback_data="cat_telegram"),
        InlineKeyboardButton(text="Discord", icon=ico.DISCORD, callback_data="cat_discord"),
    )
    b.row(
        InlineKeyboardButton(text="Steam", icon=ico.STEAM, callback_data="cat_steam"),
        InlineKeyboardButton(text="Roblox", icon=ico.ROBLOX, callback_data="cat_roblox"),
    )
    b.row(InlineKeyboardButton(text="Назад", icon=ico.BACK, callback_data="back_main"))
    return b.as_markup()


def telegram_submenu():
    b = InlineKeyboardBuilder()
    b.row(
        InlineKeyboardButton(text="Старые", icon=ico.TG, callback_data="tg_old"),
        InlineKeyboardButton(text="Новые", icon=ico.TG, callback_data="tg_new"),
    )
    b.row(InlineKeyboardButton(text="Назад", icon=ico.BACK, callback_data="catalog"))
    return b.as_markup()


def discord_submenu():
    b = InlineKeyboardBuilder()
    b.row(
        InlineKeyboardButton(text="Старые", icon=ico.DISCORD, callback_data="dc_old"),
        InlineKeyboardButton(text="Новые", icon=ico.DISCORD, callback_data="dc_new"),
    )
    b.row(InlineKeyboardButton(text="Бусты", icon=ico.DISCORD, callback_data="dc_boosts"))
    b.row(InlineKeyboardButton(text="Назад", icon=ico.BACK, callback_data="catalog"))
    return b.as_markup()


def roblox_submenu():
    b = InlineKeyboardBuilder()
    b.row(
        InlineKeyboardButton(text="Старые", icon=ico.ROBLOX, callback_data="rb_old"),
        InlineKeyboardButton(text="Новые", icon=ico.ROBLOX, callback_data="rb_new"),
    )
    b.row(InlineKeyboardButton(text="Назад", icon=ico.BACK, callback_data="catalog"))
    return b.as_markup()


def steam_submenu():
    b = InlineKeyboardBuilder()
    b.row(
        InlineKeyboardButton(text="CS2", icon=ico.STEAM, callback_data="st_cs2"),
        InlineKeyboardButton(text="Dota 2", icon=ico.STEAM, callback_data="st_dota"),
    )
    b.row(InlineKeyboardButton(text="Назад", icon=ico.BACK, callback_data="catalog"))
    return b.as_markup()


def country_filter_kb(subcategory: str, countries):
    """countries: [(country, available_count), ...] — включая те, где 0."""
    b = InlineKeyboardBuilder()

    if countries:
        for country, count in countries:
            mark = "🟢" if count > 0 else "⚪"
            b.row(InlineKeyboardButton(
                text=f"{mark} {country} · {count}",
                callback_data=f"tg_country_{subcategory}_{country}",
            ))
    else:
        b.row(InlineKeyboardButton(
            text="Аккаунтов пока нет",
            icon=ico.CANCEL,
            callback_data=f"tg_{subcategory}",
        ))

    b.row(InlineKeyboardButton(
        text="Показать все аккаунты",
        icon=ico.CATALOG,
        callback_data=f"tg_country_{subcategory}_ALL",
    ))
    b.row(InlineKeyboardButton(
        text="Назад", icon=ico.BACK, callback_data="cat_telegram",
    ))
    return b.as_markup()


def products_list_kb(products, category, subcategory, country=None, show_tags=False):
    """
    products — список dict из get_products.
    show_tags=True — добавляет [COUNTRY] префикс (режим «Показать все»).
    """
    b = InlineKeyboardBuilder()

    for p in products:
        parts = []
        if show_tags and p.get("country"):
            parts.append(f"[{p['country']}]")
        title = p.get("title") or p.get("phone") or f"#{p['id']}"
        parts.append(title)
        if p.get("reg_year"):
            parts.append(str(p["reg_year"]))
        parts.append(f"{float(p['price']):.0f}₽")
        b.row(InlineKeyboardButton(
            text=" · ".join(parts),
            callback_data=f"product_{p['id']}",
        ))

    back = f"tg_{subcategory}" if category == "telegram" else f"cat_{category}"
    b.row(InlineKeyboardButton(text="Назад", icon=ico.BACK, callback_data=back))
    return b.as_markup()


# ---------- карточка продукта ----------
def product_view_kb(product_id: int, price: float):
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(
        text=f"Купить за {price:.0f} ₽",
        icon=ico.AGREE,
        callback_data=f"prebuy_{product_id}",
    ))
    b.row(InlineKeyboardButton(
        text="Назад", icon=ico.BACK, callback_data=f"plist_{product_id}",
    ))
    return b.as_markup()


def rules_confirm_kb(product_id: int):
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(
        text="Я прочитал и согласен",
        icon=ico.AGREE,
        callback_data=f"buy_{product_id}",
    ))
    b.row(InlineKeyboardButton(
        text="Отмена", icon=ico.CANCEL, callback_data=f"product_{product_id}",
    ))
    return b.as_markup()


# ---------- оплата ----------
def top_up_methods():
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="Telegram Stars", icon=ico.STARS, callback_data="pay_stars"))
    b.row(InlineKeyboardButton(text="CryptoBot", icon=ico.CRYPTOBOT, callback_data="pay_cryptobot"))
    b.row(InlineKeyboardButton(text="xRocket", icon=ico.XROCKET, callback_data="pay_xrocket"))
    b.row(InlineKeyboardButton(text="Назад", icon=ico.BACK, callback_data="back_main"))
    return b.as_markup()


def cryptobot_invoice_kb(link: str, payment_id: int):
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="Оплатить", icon=ico.CRYPTOBOT, url=link))
    b.row(InlineKeyboardButton(text="Проверить оплату", icon=ico.REPEAT, callback_data=f"cb_check_{payment_id}"))
    b.row(InlineKeyboardButton(text="Меню", icon=ico.MENU, callback_data="back_main"))
    return b.as_markup()


def after_buy_kb(purchase_id: int, can_request_code: bool = True):
    b = InlineKeyboardBuilder()
    if can_request_code:
        b.row(InlineKeyboardButton(text="Я не получил код", icon=ico.REPEAT, callback_data=f"recheck_code_{purchase_id}"))
    b.row(InlineKeyboardButton(text="Мои покупки", icon=ico.PURCHASES, callback_data="my_purchases"))
    b.row(InlineKeyboardButton(text="Меню", icon=ico.MENU, callback_data="back_main"))
    return b.as_markup()


# ---------- поддержка ----------
def support_menu_kb():
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="Написать в поддержку", icon=ico.SUPPORT, url="https://t.me/lickanlord"))
    b.row(InlineKeyboardButton(text="Назад", icon=ico.BACK, callback_data="back_main"))
    return b.as_markup()


# ---------- служебное ----------
def cancel_kb():
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="Отмена", icon=ico.CANCEL, callback_data="cancel"))
    return b.as_markup()


def back_kb(to: str = "back_main"):
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="Назад", icon=ico.BACK, callback_data=to))
    return b.as_markup()


# ---------- админ ----------
def admin_menu():
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="Мои аккаунты", icon=ico.TG, callback_data="admin_my_accounts"))
    b.row(InlineKeyboardButton(text="Добавить аккаунт (tdata)", icon=ico.CATALOG, callback_data="admin_add_tdata"))
    b.row(InlineKeyboardButton(text="Добавить по номеру", icon=ico.TG, callback_data="admin_add_phone"))
    b.row(InlineKeyboardButton(text="Добавить лот вручную", icon=ico.PURCHASES, callback_data="admin_add_product"))
    b.row(InlineKeyboardButton(text="Выдать баланс", icon=ico.TOP_UP, callback_data="admin_give_balance"))
    b.row(InlineKeyboardButton(text="Статистика", icon=ico.CATALOG, callback_data="admin_stats"))
    b.row(InlineKeyboardButton(text="Конкурс", icon=ico.CONTEST, callback_data="admin_set_contest"))
    b.row(InlineKeyboardButton(text="Выйти", icon=ico.BACK, callback_data="back_main"))
    return b.as_markup()