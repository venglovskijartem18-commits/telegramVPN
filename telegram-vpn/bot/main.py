import asyncio
import logging

import httpx
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    CallbackQuery,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
)

from config import PLANS, TEXTS, config
from keyboards import (
    device_actions_keyboard,
    devices_keyboard,
    main_menu,
    platform_keyboard,
    plans_keyboard,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = Bot(token=config.bot_token)
dp = Dispatcher()

user_langs: dict[int, str] = {}


def t(user_id: int, key: str, **kwargs) -> str:
    lang = user_langs.get(user_id, "uk")
    text = TEXTS.get(lang, TEXTS["uk"]).get(key, key)
    return text.format(**kwargs) if kwargs else text


async def api_request(method: str, path: str, **kwargs) -> dict | list | None:
    async with httpx.AsyncClient(base_url=config.api_url, timeout=30) as client:
        try:
            resp = await client.request(method, f"/api/v1{path}", **kwargs)
            if resp.status_code == 200:
                return resp.json()
            logger.warning("API %s %s -> %s", method, path, resp.status_code)
        except Exception as e:
            logger.error("API error: %s", e)
    return None


async def get_user_token(telegram_id: int, user_data: dict) -> str | None:
    auth_data = {
        "id": telegram_id,
        "first_name": user_data.get("first_name", ""),
        "last_name": user_data.get("last_name"),
        "username": user_data.get("username"),
        "auth_date": int(asyncio.get_event_loop().time()),
        "hash": "bot_internal",
    }
    async with httpx.AsyncClient(base_url=config.api_url, timeout=30) as client:
        resp = await client.post("/api/v1/auth/telegram/bot", json={
            "telegram_id": telegram_id,
            "first_name": user_data.get("first_name", ""),
            "username": user_data.get("username"),
        })
        if resp.status_code == 200:
            return resp.json().get("access_token")
    return None


@dp.message(CommandStart())
async def cmd_start(message: Message):
    user_langs[message.from_user.id] = "uk"
    await message.answer(t(message.from_user.id, "welcome"), reply_markup=main_menu("uk"))
    await message.answer(t(message.from_user.id, "menu"))


@dp.message(F.text.in_(["🌐 English", "🌐 Українська"]))
async def switch_language(message: Message):
    lang = "en" if message.text == "🌐 English" else "uk"
    user_langs[message.from_user.id] = lang
    await message.answer(t(message.from_user.id, "language_changed"), reply_markup=main_menu(lang))


@dp.message(F.text.in_(["🔐 Моя підписка", "🔐 My Subscription"]))
async def show_subscription(message: Message):
    lang = user_langs.get(message.from_user.id, "uk")
    data = await api_request("GET", f"/bot/subscription/{message.from_user.id}")
    if not data or not data.get("is_active"):
        await message.answer(t(message.from_user.id, "no_sub"))
        return
    traffic_gb = data.get("traffic_used_bytes", 0) / (1024 ** 3)
    await message.answer(t(
        message.from_user.id, "sub_active",
        date=data["expires_at"][:10],
        plan=data["plan"],
        traffic=f"{traffic_gb:.2f} GB",
    ))


@dp.message(F.text.in_(["💳 Купити VPN", "💳 Buy VPN"]))
async def buy_vpn(message: Message):
    lang = user_langs.get(message.from_user.id, "uk")
    await message.answer(t(message.from_user.id, "choose_plan"), reply_markup=plans_keyboard(lang))


@dp.callback_query(F.data.startswith("switch_pay:"))
async def switch_payment_type(callback: CallbackQuery):
    pay_type = callback.data.split(":")[1]
    lang = user_langs.get(callback.from_user.id, "uk")
    use_stars = pay_type == "stars"
    await callback.message.edit_reply_markup(reply_markup=plans_keyboard(lang, use_stars=use_stars))
    await callback.answer()


@dp.callback_query(F.data.startswith("plan:"))
async def select_plan(callback: CallbackQuery):
    parts = callback.data.split(":")
    plan_id, pay_method = parts[1], parts[2]
    plan = PLANS.get(plan_id)
    if not plan:
        await callback.answer("Invalid plan")
        return

    lang = user_langs.get(callback.from_user.id, "uk")
    user_id = callback.from_user.id

    if pay_method == "stars":
        await callback.message.answer_invoice(
            title=f"TelegramVPN — {plan[f'label_{lang}']}",
            description=f"VPN subscription for {plan['days']} days",
            payload=f"{user_id}:{plan_id}:stars",
            currency="XTR",
            prices=[LabeledPrice(label=plan[f"label_{lang}"], amount=plan["price_stars"])],
        )
    else:
        if not config.payment_provider_token:
            await callback.answer("Card payments not configured", show_alert=True)
            return
        await callback.message.answer_invoice(
            title=f"TelegramVPN — {plan[f'label_{lang}']}",
            description=f"VPN subscription for {plan['days']} days",
            payload=f"{user_id}:{plan_id}:card",
            provider_token=config.payment_provider_token,
            currency="UAH",
            prices=[LabeledPrice(label=plan[f"label_{lang}"], amount=plan["price_uah"])],
        )
    await callback.answer()


@dp.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery):
    await query.answer(ok=True)


@dp.message(F.successful_payment)
async def successful_payment(message: Message):
    payload = message.successful_payment.invoice_payload
    user_id, plan_id, method = payload.split(":")
    result = await api_request("POST", "/bot/payment/complete", json={
        "telegram_id": int(user_id),
        "plan": plan_id,
        "method": method,
        "telegram_payment_id": message.successful_payment.telegram_payment_charge_id,
        "amount": message.successful_payment.total_amount,
    })
    if result:
        await message.answer(t(
            int(user_id), "payment_success",
            date=result.get("expires_at", "")[:10],
        ))
    else:
        await message.answer("✅ Payment received! Activating...")


@dp.message(F.text.in_(["📱 Пристрої", "📱 Devices"]))
async def show_devices(message: Message):
    devices = await api_request("GET", f"/bot/devices/{message.from_user.id}") or []
    lang = user_langs.get(message.from_user.id, "uk")
    if not devices:
        await message.answer(t(message.from_user.id, "no_devices"), reply_markup=devices_keyboard([], lang))
    else:
        await message.answer(
            t(message.from_user.id, "devices", count=len(devices)),
            reply_markup=devices_keyboard(devices, lang),
        )


@dp.callback_query(F.data == "device:add")
async def add_device(callback: CallbackQuery):
    lang = user_langs.get(callback.from_user.id, "uk")
    await callback.message.answer(
        "Оберіть платформу / Choose platform:" if lang == "uk" else "Choose platform:",
        reply_markup=platform_keyboard(lang),
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("platform:"))
async def create_device(callback: CallbackQuery):
    platform = callback.data.split(":")[1]
    lang = user_langs.get(callback.from_user.id, "uk")
    name = f"{platform.capitalize()}-{callback.from_user.id % 1000}"
    result = await api_request("POST", "/bot/devices", json={
        "telegram_id": callback.from_user.id,
        "name": name,
        "platform": platform,
    })
    if result:
        await callback.message.answer(f"✅ Device '{name}' created!")
    else:
        await callback.message.answer("❌ Failed to create device. Check subscription.")
    await callback.answer()


@dp.callback_query(F.data.startswith("config:"))
async def send_config(callback: CallbackQuery):
    device_id = callback.data.split(":")[1]
    config_data = await api_request("GET", f"/bot/devices/{callback.from_user.id}/{device_id}/config")
    if config_data and config_data.get("config_text"):
        await callback.message.answer_document(
            document=("wg0.conf", config_data["config_text"].encode()),
            caption=t(callback.from_user.id, "config_sent"),
        )
    else:
        await callback.message.answer("❌ Config not available")
    await callback.answer()


@dp.callback_query(F.data.startswith("del_device:"))
async def delete_device(callback: CallbackQuery):
    device_id = callback.data.split(":")[1]
    await api_request("DELETE", f"/bot/devices/{callback.from_user.id}/{device_id}")
    await callback.message.answer("🗑 Device removed")
    await callback.answer()


@dp.message(F.text.in_(["🔗 Реферали", "🔗 Referrals"]))
async def show_referral(message: Message):
    data = await api_request("GET", f"/bot/referral/{message.from_user.id}")
    code = data.get("referral_code", "N/A") if data else "N/A"
    await message.answer(t(message.from_user.id, "referral", code=code), parse_mode="Markdown")


@dp.message(F.text.in_(["🆘 Підтримка", "🆘 Support"]))
async def support_prompt(message: Message):
    lang = user_langs.get(message.from_user.id, "uk")
    text = "Напишіть ваше звернення:" if lang == "uk" else "Write your message:"
    await message.answer(text)


@dp.message(F.text & ~F.text.startswith("/"))
async def handle_support(message: Message):
    support_keys = ["🆘"]
    if any(k in message.text for k in [
        "🔐", "💳", "📱", "⚙️", "🔗", "🌐", "My ", "Buy ", "Devices",
    ]):
        return
    await api_request("POST", "/bot/support", json={
        "telegram_id": message.from_user.id,
        "subject": "Support request",
        "message": message.text,
    })
    await message.answer(t(message.from_user.id, "support_sent"))


async def notify_expiring_subscriptions():
    while True:
        expiring = await api_request("GET", "/bot/expiring") or []
        for sub in expiring:
            tg_id = sub.get("telegram_id")
            if tg_id:
                try:
                    await bot.send_message(
                        tg_id,
                        t(tg_id, "expiring_soon", date=sub["expires_at"][:10]),
                    )
                except Exception:
                    pass
        await asyncio.sleep(3600)


async def main():
    if not config.bot_token:
        logger.error("TELEGRAM_BOT_TOKEN not set")
        return
    asyncio.create_task(notify_expiring_subscriptions())
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
