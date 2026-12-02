from hashlib import sha256
from bot.presentation import menu_button, premium_markup, send_brand_sticker
from html import escape
from pathlib import Path
from uuid import uuid4

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, ReplyKeyboardRemove, Update
from telegram.ext import CallbackQueryHandler, ContextTypes, ConversationHandler, MessageHandler, filters

from bot.branding import BRAND_NAME, CONTACTS, OFFICES, PENDING_INFO
from bot.regions import (
    NAMANGAN, TASHKENT, REGION_NAMES, clear_application, get_region, region_name,
)
from bot import subscription
from bot.subscription import are_subscribed, subscription_keyboard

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
    lines = [f"📍 <b>{escape(REGION_NAMES.get(region, ''))} — ofis manzili</b>"]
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
             menu_button(MENU_OFFICE, icon="LOCATION", emoji="📍")],
            [menu_button(MENU_REGION, icon="REGION", emoji="🔄")]]
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)


# Compatibility for imports outside the regional flows.
MAIN_KEYBOARD = main_keyboard(NAMANGAN)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.effective_chat.type != "private":
        return ConversationHandler.END
    context.user_data.clear()
    if update.effective_user:
        context.bot_data.get("pending_user_replies", {}).pop(update.effective_user.id, None)
    nonce = uuid4().hex[:10]
    context.user_data["region_choice_nonce"] = nonce
    await send_brand_sticker(update.effective_message, "WELCOME")
    await update.effective_message.reply_text(
        f"<b>{escape(BRAND_NAME)}</b>\nHaydovchilar uchun ariza markazi\n\n"
        "Ulanish, avtomobilni brendlash yoki Spectre Energy bo‘yicha "
        "murojaatingizni shu yerda qoldiring.\n\n"
        "<b>1-qadam · Shaharni tanlang</b>\n"
        "Arizangiz tanlangan shahardagi operatorga yuboriladi.",
        parse_mode="HTML",
        reply_markup=ReplyKeyboardRemove(),
    )
    await update.effective_message.reply_text(
        "Qaysi hududda ishlamoqchisiz?",
        reply_markup=_region_choices(nonce),
    )
    return ConversationHandler.END


def _region_choices(nonce: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(name, callback_data=f"region:pick:{region}:{nonce}")]
        for region, name in REGION_NAMES.items()
    ])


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
        "Arizangiz tanlangan shahardagi operatorlarga yuboriladi.\n\n"
        f"{details}\n\nKerakli bo‘limni tanlang:",
        parse_mode="HTML", reply_markup=main_keyboard(region),
    )
    return ConversationHandler.END


async def on_region_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not query or update.effective_chat.type != "private":
        return ConversationHandler.END
    parts = (query.data or "").split(":")
    if len(parts) == 4 and parts[:3] == ["region", "namangan", "subscription"]:
        nonce = parts[3]
        if (
            get_region(context) != NAMANGAN
            or context.user_data.get("namangan_subscription_nonce") != nonce
        ):
            await query.answer(
                "Bu obuna tekshiruvi eskirgan. /start orqali qayta boshlang.",
                show_alert=True,
            )
            return ConversationHandler.END
        joined = await are_subscribed(
            context.bot, update.effective_user.id, subscription.NAMANGAN_REQUIRED_CHATS
        )
        if joined is None:
            await query.answer(
                "Obunani tekshirib bo‘lmadi. Birozdan keyin qayta urinib ko‘ring.",
                show_alert=True,
            )
            return ConversationHandler.END
        if not joined:
            await query.answer(
                "Avval kanal va Namangan guruhiga obuna bo‘ling.",
                show_alert=True,
            )
            return ConversationHandler.END
        context.user_data.pop("namangan_subscription_nonce", None)
        await query.answer()
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except Exception:
            pass
        await show_menu(update, context)
        return ConversationHandler.END
    if (len(parts) != 4 or parts[2] not in REGION_NAMES
            or parts[3] != context.user_data.get("region_choice_nonce")):
        await query.answer("Bu tanlov eskirgan. Hududni almashtirish uchun /start bosing.", show_alert=True)
        return ConversationHandler.END
    _, action, region, nonce = parts
    if action == "pick":
        context.user_data["pending_region"] = region
        await query.answer()
        await query.edit_message_text(
            f"📍 <b>{region_name(region)}</b>\n\n"
            f"Siz <b>{region_name(region)}</b> uchun ariza yubormoqchisiz.\n"
            "Arizangiz faqat shu shahardagi operatorlarga boradi.\n\n"
            "Tanlovingizni tasdiqlaysizmi?",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"region:confirm:{region}:{nonce}")],
                [InlineKeyboardButton("⬅️ Ortga", callback_data=f"region:back:{region}:{nonce}")],
            ]),
        )
    elif action == "back":
        context.user_data.pop("pending_region", None)
        await query.answer()
        await query.edit_message_text(
            "Qaysi hududda ishlamoqchisiz?", reply_markup=_region_choices(nonce),
        )
    elif action == "confirm" and context.user_data.get("pending_region") == region:
        context.user_data.clear()
        context.user_data["region"] = region
        await query.answer()
        if region == NAMANGAN and len(subscription.NAMANGAN_REQUIRED_CHATS) > len(subscription.DEFAULT_REQUIRED_CHATS):
            context.user_data["namangan_subscription_nonce"] = nonce
            await query.edit_message_text(
                f"✅ {region_name(region)} tanlandi.\n\n"
                "Namangan bo‘yicha ariza yuborish uchun avval quyidagi "
                "kanal va guruhga obuna bo‘ling:",
                parse_mode="HTML",
                reply_markup=subscription_keyboard(
                    f"region:namangan:subscription:{nonce}",
                    subscription.NAMANGAN_REQUIRED_CHATS,
                ),
            )
            return ConversationHandler.END
        await query.edit_message_text(f"✅ Tanlandi: {region_name(region)}")
        await show_menu(update, context)
    else:
        await query.answer("Avval hududni qayta tanlang.", show_alert=True)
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
