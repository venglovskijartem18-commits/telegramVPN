import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    api_url: str = os.getenv("API_URL", "http://backend:8000")
    payment_provider_token: str = os.getenv("TELEGRAM_PAYMENT_PROVIDER_TOKEN", "")
    admin_ids: list[int] = None

    def __post_init__(self):
        ids = os.getenv("ADMIN_TELEGRAM_IDS", "")
        self.admin_ids = [int(x.strip()) for x in ids.split(",") if x.strip()]


config = Config()

PLANS = {
    "1_month": {"days": 30, "price_uah": 9900, "price_stars": 50, "label_uk": "1 місяць", "label_en": "1 month"},
    "3_months": {"days": 90, "price_uah": 24900, "price_stars": 120, "label_uk": "3 місяці", "label_en": "3 months"},
    "6_months": {"days": 180, "price_uah": 44900, "price_stars": 220, "label_uk": "6 місяців", "label_en": "6 months"},
    "12_months": {"days": 365, "price_uah": 79900, "price_stars": 400, "label_uk": "12 місяців", "label_en": "12 months"},
}

TEXTS = {
    "uk": {
        "welcome": "👋 Вітаємо в TelegramVPN!\n\nШвидкий та безпечний VPN з підтримкою WireGuard.",
        "menu": "Оберіть дію:",
        "no_sub": "❌ У вас немає активної підписки.",
        "sub_active": "✅ Підписка активна до {date}\n📦 План: {plan}\n📊 Трафік: {traffic}",
        "choose_plan": "Оберіть план підписки:",
        "payment_success": "✅ Оплату отримано! VPN активовано до {date}.",
        "devices": "📱 Ваші пристрої ({count}/5):",
        "no_devices": "У вас ще немає пристроїв.",
        "config_sent": "📄 Конфігурація WireGuard надіслана.",
        "expiring_soon": "⚠️ Ваша підписка закінчується {date}. Продовжіть зараз!",
        "referral": "🔗 Ваш реферальний код: `{code}`\nЗапросіть друга — отримайте 7 днів безкоштовно!",
        "language_changed": "🌐 Мову змінено на українську.",
        "support_sent": "✅ Звернення надіслано. Ми відповімо найближчим часом.",
    },
    "en": {
        "welcome": "👋 Welcome to TelegramVPN!\n\nFast and secure VPN with WireGuard support.",
        "menu": "Choose an action:",
        "no_sub": "❌ You don't have an active subscription.",
        "sub_active": "✅ Subscription active until {date}\n📦 Plan: {plan}\n📊 Traffic: {traffic}",
        "choose_plan": "Choose a subscription plan:",
        "payment_success": "✅ Payment received! VPN activated until {date}.",
        "devices": "📱 Your devices ({count}/5):",
        "no_devices": "You don't have any devices yet.",
        "config_sent": "📄 WireGuard configuration sent.",
        "expiring_soon": "⚠️ Your subscription expires on {date}. Renew now!",
        "referral": "🔗 Your referral code: `{code}`\nInvite a friend — get 7 days free!",
        "language_changed": "🌐 Language changed to English.",
        "support_sent": "✅ Ticket submitted. We'll respond soon.",
    },
}
