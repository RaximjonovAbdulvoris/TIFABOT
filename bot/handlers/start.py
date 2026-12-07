from hashlib import sha256
from bot.presentation import menu_button, premium_markup, send_brand_sticker
from html import escape
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, Update
from telegram.ext import CallbackQueryHandler, ContextTypes, ConversationHandler, MessageHandler, filters

from bot.branding import BRAND_NAME, CONTACTS, OFFICES, PENDING_INFO
from bot.regions import (
    NAMANGAN, TASHKENT, clear_application, get_region, region_name,
)

MENU_DRIVER = "Ulanish uchun Ariza"
MENU_BRAND = "Brend Ariza"
MENU_CONTACT = "Bog'lanish uchun"
MENU_OFFICE = "Ofis manzili"
MENU_SPECTRE = "Spectre Energyga ariza"
MENU_REGION = "Hududni almashtirish"
MENU_KONKURS = "Konkurs🎁"
OFFICE_PHOTO = Path(__file__).resolve().parents[1] / "templates" / "office.png"
TASHKENT_OFFICE_PHOTO = OFFICE_PHOTO.with_name("office_tashkent.png")


def office_text(region: str) -> str:
    office = OFFICES.get(region, {})
    lines = [f"📍 <b>{escape(BRAND_NAME)} — ofis manzili</b>"]
    if office.get("address"):
        lines.append(f"Manzil: {escape(office['address'])}")
    if office.get("landmark"):
        lines.append(f"Mo‘ljal: {escape(office['landmark'])}")
    if len(lines) == 1:
        lines.append(PENDING_INFO)
    elif office.get("map_url"):
        lines.append("👇 Manzilni ko‘rish uchun «Xaritada ochish» tugmasini bosing.")
    return "\n\n".join(lines)


def office_keyboard(region: str):
    url = OFFICES.get(region, {}).get("map_url")
    return InlineKeyboardMarkup([[InlineKeyboardButton("📍 Xaritada ochish", url=url)]]) if url else None


def contact_text(region: str) -> str:
    info = CONTACTS.get(region, {})
    lines = []
    if info.get("phone"):
        lines.append(f"📞 Aloqa: {escape(info['phone'])}")
    if info.get("telegram"):
        lines.append(f"✈️ Telegram: {escape(info['telegram'])}")
    if info.get("channel_url"):
        lines.append(f"📢 Telegram kanal: {escape(info['channel_url'])}")
    if info.get("instagram"):
        handle = info["instagram"].lstrip("@")
        lines.append(f'📸 Instagram: <a href="https://www.instagram.com/{escape(handle)}/">@{escape(handle)}</a>')
    return "\n".join(lines) or PENDING_INFO


def main_keyboard(region: str) -> ReplyKeyboardMarkup:
    rows = [[menu_button(MENU_DRIVER, "success", icon="DRIVER", emoji="🚕")],
            [menu_button(MENU_KONKURS)],
            [menu_button(MENU_BRAND, icon="BRAND", emoji="🎨"),
             menu_button(MENU_SPECTRE, icon="SPECTRE", emoji="⚡")],
            [menu_button(MENU_CONTACT, icon="CONTACT", emoji="📞"),
             menu_button(MENU_OFFICE, icon="LOCATION", emoji="📍")]]
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)


# Compatibility for imports outside the regional flows.
MAIN_KEYBOARD = main_keyboard(NAMANGAN)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.effective_chat.type != "private":
        return ConversationHandler.END
    context.user_data.clear()
    context.user_data["region"] = NAMANGAN
    if update.effective_user:
        context.bot_data.get("pending_user_replies", {}).pop(update.effective_user.id, None)
    await send_brand_sticker(update.effective_message, "WELCOME")
    return await show_menu(update, context)


def _region_choices(nonce: str) -> InlineKeyboardMarkup:
    # Compatibility only: old imports must never recreate a city selector.
    return InlineKeyboardMarkup([])


async def show_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    region = get_region(context)
    if not region:
        return await start(update, context)
    details = (
        f"{premium_markup('DRIVER', '🚕')} <b>Ulanish uchun ariza</b> — haydovchi sifatida ro‘yxatdan o‘tish.\n"
        f"{premium_markup('BRAND', '🎨')} <b>Brend ariza</b> — avtomobilni brendlash uchun murojaat.\n"
        f"{premium_markup('SPECTRE', '⚡')} <b>Spectre Energyga ariza</b> — avtomobil ma’lumotlarini yuborish.\n"
        "🎁 <b>Konkurs</b> — bajarilgan buyurtmalar bilan qatnashish.\n"
        "📞 Aloqa ma’lumotlari va 📍 ofis manzili ham quyidagi menyuda."
    )
    await update.effective_message.reply_text(
        f"📍 <b>{region_name(region)}</b>\n\n"
        "Arizangiz operatorlarimizga yuboriladi.\n\n"
        f"{details}\n\nKerakli bo‘limni tanlang:",
        parse_mode="HTML", reply_markup=main_keyboard(region),
    )
    return ConversationHandler.END


async def on_region_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.callback_query:
        await update.callback_query.answer(
            "Shahar tanlash olib tashlangan. /start bosing.", show_alert=True,
        )
    return ConversationHandler.END


def build_region_handler() -> CallbackQueryHandler:
    return CallbackQueryHandler(on_region_choice, pattern=r"^region:")


async def require_region(update: Update, context: ContextTypes.DEFAULT_TYPE, allowed_regions=None) -> bool:
    if not update.effective_chat or update.effective_chat.type != "private":
        return False
    region = get_region(context)
    if not region:
        if update.callback_query:
            await update.callback_query.answer()
        await start(update, context)
        return False
    if allowed_regions is not None and region not in allowed_regions:
        await update.effective_message.reply_text(
            "Bu bo‘lim tanlangan shaharda mavjud emas. Quyidagi menyudan tanlang.",
            reply_markup=main_keyboard(region),
        )
        return False
    return True


async def show_contact(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not await require_region(update, context):
        return ConversationHandler.END
    clear_application(context)
    region = get_region(context)
    text = contact_text(region)
    await update.message.reply_text(
        f"<b>{region_name(region)} — bog‘lanish</b>\n\n" + text,
        parse_mode="HTML",
        reply_markup=main_keyboard(region),
        disable_web_page_preview=True,
    )
    return ConversationHandler.END


def build_contact_handler() -> MessageHandler:
    return MessageHandler(filters.ChatType.PRIVATE & filters.Regex(r"^(?:(?:📞|📱) )?Bog'lanish uchun$"), show_contact)


async def show_office(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not await require_region(update, context):
        return ConversationHandler.END
    clear_application(context)
    region = get_region(context)
    caption, keyboard = office_text(region), office_keyboard(region)
    if region == TASHKENT:
        photo_path, cache_key = TASHKENT_OFFICE_PHOTO, "tashkent_office_photo"
    else:
        photo_path, cache_key = OFFICE_PHOTO, "office_photo"
    if not photo_path.is_file():
        await update.message.reply_text(
            caption, parse_mode="HTML", reply_markup=keyboard,
        )
        return ConversationHandler.END
    photo_hash = sha256(photo_path.read_bytes()).hexdigest()
    cached_photo = context.bot_data.get(f"{cache_key}_file_id")
    if cached_photo and context.bot_data.get(f"{cache_key}_hash") == photo_hash:
        await update.message.reply_photo(
            photo=cached_photo, caption=caption,
            parse_mode="HTML", reply_markup=keyboard,
        )
    else:
        with photo_path.open("rb") as photo:
            sent = await update.message.reply_photo(
                photo=photo, caption=caption,
                parse_mode="HTML", reply_markup=keyboard,
            )
        if sent.photo:
            context.bot_data[f"{cache_key}_file_id"] = sent.photo[-1].file_id
            context.bot_data[f"{cache_key}_hash"] = photo_hash
    return ConversationHandler.END


def build_office_handler() -> MessageHandler:
    return MessageHandler(filters.ChatType.PRIVATE & filters.Regex(r"^(?:📍 )?Ofis manzili$"), show_office)


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    clear_application(context)
    if update.effective_user:
        context.bot_data.get("pending_user_replies", {}).pop(update.effective_user.id, None)
    await update.effective_message.reply_text("Ariza to‘ldirish bekor qilindi.")
    return await show_menu(update, context)
