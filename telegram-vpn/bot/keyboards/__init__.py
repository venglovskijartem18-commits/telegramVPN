from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup

from config import PLANS


def main_menu(lang: str = "uk") -> ReplyKeyboardMarkup:
    if lang == "uk":
        buttons = [
            [KeyboardButton(text="🔐 Моя підписка"), KeyboardButton(text="💳 Купити VPN")],
            [KeyboardButton(text="📱 Пристрої"), KeyboardButton(text="⚙️ Конфігурація")],
            [KeyboardButton(text="🔗 Реферали"), KeyboardButton(text="🆘 Підтримка")],
            [KeyboardButton(text="🌐 English")],
        ]
    else:
        buttons = [
            [KeyboardButton(text="🔐 My Subscription"), KeyboardButton(text="💳 Buy VPN")],
            [KeyboardButton(text="📱 Devices"), KeyboardButton(text="⚙️ Configuration")],
            [KeyboardButton(text="🔗 Referrals"), KeyboardButton(text="🆘 Support")],
            [KeyboardButton(text="🌐 Українська")],
        ]
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)


def plans_keyboard(lang: str = "uk", use_stars: bool = False) -> InlineKeyboardMarkup:
    buttons = []
    for plan_id, plan in PLANS.items():
        label = plan[f"label_{lang}"]
        price = plan["price_stars"] if use_stars else plan["price_uah"] // 100
        currency = "⭐" if use_stars else "₴"
        buttons.append([InlineKeyboardButton(
            text=f"{label} — {price} {currency}",
            callback_data=f"plan:{plan_id}:{'stars' if use_stars else 'card'}",
        )])
    pay_label = "⭐ Telegram Stars" if not use_stars else "💳 Карта / Card"
    pay_type = "stars" if not use_stars else "card"
    buttons.append([InlineKeyboardButton(text=pay_label, callback_data=f"switch_pay:{pay_type}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def devices_keyboard(devices: list[dict], lang: str = "uk") -> InlineKeyboardMarkup:
    buttons = []
    for d in devices:
        buttons.append([InlineKeyboardButton(
            text=f"{'🟢' if d.get('is_active') else '🔴'} {d['name']} ({d['platform']})",
            callback_data=f"device:{d['id']}",
        )])
    add_label = "➕ Додати пристрій" if lang == "uk" else "➕ Add device"
    buttons.append([InlineKeyboardButton(text=add_label, callback_data="device:add")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def device_actions_keyboard(device_id: int, lang: str = "uk") -> InlineKeyboardMarkup:
    if lang == "uk":
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📄 Отримати конфіг", callback_data=f"config:{device_id}")],
            [InlineKeyboardButton(text="🗑 Видалити", callback_data=f"del_device:{device_id}")],
        ])
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📄 Get config", callback_data=f"config:{device_id}")],
        [InlineKeyboardButton(text="🗑 Delete", callback_data=f"del_device:{device_id}")],
    ])


def platform_keyboard(lang: str = "uk") -> InlineKeyboardMarkup:
    platforms = [
        ("windows", "🖥 Windows"),
        ("linux", "🐧 Linux"),
        ("android", "📱 Android"),
    ]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=label, callback_data=f"platform:{pid}")]
        for pid, label in platforms
    ])
