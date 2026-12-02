"""A text-only contest submission to its own group; no Sheets or review export."""
from datetime import datetime
from html import escape
import logging

from telegram import ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.error import BadRequest, NetworkError
from telegram.ext import CommandHandler, ConversationHandler, MessageHandler, filters

from bot.application_ids import application_code
from bot.branding import BRAND_NAME
from bot.handlers.start import MENU_KONKURS, cancel, main_keyboard, require_region
from bot.presentation import contact_button
from bot.queue_moves import checkpoint
from bot.regions import REGION_NAMES, application_group, clear_application, get_region, region_name
from bot.validation import normalize_phone

logger = logging.getLogger(__name__)
CITY, NAME, PHONE, ORDERS, DATE = range(200, 205)
CITIES = {"Toshkent": "tashkent", "Namangan": "namangan"}


async def start_konkurs(update, context):
    if not await require_region(update, context):
        return ConversationHandler.END
    clear_application(context)
    if not application_group(get_region(context), "konkurs"):
        await update.effective_message.reply_text(
            "Konkurs guruhi hali sozlanmagan. Birozdan keyin urinib ko‘ring.",
            reply_markup=main_keyboard(get_region(context)),
        )
        return ConversationHandler.END
    await update.effective_message.reply_text(
        "🎁 Konkursda qatnashish uchun shahringizni tanlang:",
        reply_markup=ReplyKeyboardMarkup(
            [["Toshkent", "Namangan"]], resize_keyboard=True, one_time_keyboard=True,
        ),
    )
    return CITY


async def get_city(update, context):
    region = CITIES.get((update.message.text or "").strip())
    if region is None:
        await update.message.reply_text("Pastdagi «Toshkent» yoki «Namangan» tugmasini bosing.")
        return CITY
    context.user_data["k_region"] = region
    await update.message.reply_text(
        "Ism va familiyangizni yozing:", reply_markup=ReplyKeyboardRemove(),
    )
    return NAME


async def get_name(update, context):
    name = (update.message.text or "").strip()
    if not 3 <= len(name) <= 100:
        await update.message.reply_text("To‘liq ism-familiyangizni yozing (3–100 belgi):")
        return NAME
    context.user_data["k_name"] = name
    await update.message.reply_text(
        "Telefon raqamingizni yuboring:",
        reply_markup=ReplyKeyboardMarkup(
            [[contact_button("Raqamni jo‘natish")]],
            resize_keyboard=True, one_time_keyboard=True,
        ),
    )
    return PHONE


async def get_phone(update, context):
    contact = update.message.contact
    if contact and contact.user_id is not None and contact.user_id != update.effective_user.id:
        await update.message.reply_text("O‘zingizning telefon raqamingizni yuboring.")
        return PHONE
    phone = normalize_phone(contact.phone_number if contact else update.message.text)
    if phone is None:
        await update.message.reply_text("To‘g‘ri raqam kiriting: +998901234567")
        return PHONE
    context.user_data["k_phone"] = phone
    await update.message.reply_text(
        "Nechta buyurtma bajardingiz? «100» tugmasini bosing:",
        reply_markup=ReplyKeyboardMarkup(
            [["100"]], resize_keyboard=True, one_time_keyboard=True,
        ),
    )
    return ORDERS


async def get_orders(update, context):
    if (update.message.text or "").strip() != "100":
        await update.message.reply_text("Faqat «100» tugmasini tanlang.")
        return ORDERS
    context.user_data["k_orders"] = "100"
    await update.message.reply_text(
        "Buyurtmalarni qaysi sanada bajardingiz?\nSanani kun.oy.yil shaklida yozing (masalan: 02.12.2026):",
        reply_markup=ReplyKeyboardRemove(),
    )
    return DATE


async def get_date(update, context):
    data = context.user_data
    status = data.get("_konkurs_delivery")
    if status in ("sending", "uncertain"):
        await update.message.reply_text(
            "Oldingi yuborish natijasi tasdiqlanmadi. Takroriy ariza yubormasdan operator bilan bog‘laning."
        )
        return DATE
    if status != "delivered":
        raw = (update.message.text or "").strip()
        try:
            parsed = datetime.strptime(raw, "%d.%m.%Y")
            if parsed.strftime("%d.%m.%Y") != raw:
                raise ValueError
        except ValueError:
            await update.message.reply_text("Mavjud sanani kun.oy.yil shaklida yozing: 02.12.2026")
            return DATE
        region = data.get("k_region")
        if region not in REGION_NAMES:
            return await start_konkurs(update, context)
        destination = application_group(region, "konkurs")
        if not destination:
            await update.message.reply_text("Konkurs guruhi sozlanmagan. Ma’lumotlaringiz saqlandi.")
            return DATE
        data["k_date"] = raw
        code = application_code(data)
        user = update.effective_user
        display = "@" + user.username if user.username else user.full_name
        text = (
            f"🎁 <b>{escape(BRAND_NAME)} · KONKURS ARIZASI</b>\n"
            f"Ariza: <code>{escape(code)}</code>\n\n"
            f'Arizachi: <a href="tg://user?id={user.id}">{escape(display)}</a>\n'
            f"Shahar: {escape(region_name(region))}\n"
            f"Ism-familiya: {escape(data['k_name'])}\n"
            f"Telefon: +{escape(data['k_phone'])}\n"
            f"Buyurtmalar soni: {data['k_orders']}\n"
            f"Sana: {escape(raw)}"
        )
        data["_konkurs_delivery"] = "sending"
        if not await checkpoint(context):
            data.pop("_konkurs_delivery", None)
            await update.message.reply_text("Holat saqlanmadi. Sanani qayta yuborib urinib ko‘ring.")
            return DATE
        try:
            sent = await context.bot.send_message(
                chat_id=destination, text=text, parse_mode="HTML",
            )
        except Exception as error:
            uncertain = isinstance(error, NetworkError) and not isinstance(error, BadRequest)
            data["_konkurs_delivery"] = "uncertain" if uncertain else "pending"
            await checkpoint(context)
            logger.warning("Contest delivery failed (%s)", type(error).__name__)
            await update.message.reply_text(
                "Yuborish natijasi tasdiqlanmadi. Qayta yuborishdan oldin operator bilan bog‘laning."
                if uncertain else "Ariza yuborilmadi. Ma’lumotlar saqlandi. Sanani qayta yuborib urinib ko‘ring."
            )
            return DATE
        data["_konkurs_message_id"] = sent.message_id
        data["_konkurs_delivery"] = "delivered"
        await checkpoint(context)
    await update.message.reply_text(
        f"✅ Konkurs arizangiz yuborildi.\nAriza kodi: {data['_application_code']}",
        reply_markup=main_keyboard(get_region(context)),
    )
    clear_application(context)
    return ConversationHandler.END


def build_konkurs_conversation():
    text = filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND
    return ConversationHandler(
        entry_points=[MessageHandler(
            text & filters.Regex(rf"^(?:{MENU_KONKURS}|Konkurs|🎁 Konkurs)$"), start_konkurs,
        )],
        states={
            CITY: [MessageHandler(text, get_city)],
            NAME: [MessageHandler(text, get_name)],
            PHONE: [MessageHandler(filters.ChatType.PRIVATE & (filters.CONTACT | text), get_phone)],
            ORDERS: [MessageHandler(text, get_orders)],
            DATE: [MessageHandler(text, get_date)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True,
    )
