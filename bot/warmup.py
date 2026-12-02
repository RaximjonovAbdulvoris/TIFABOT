"""Pre-upload all template images on bot startup so conversations are instant.

Each template is uploaded once to a "warmup" chat (the first driver group),
the resulting Telegram file_id is cached in `bot_data["template_file_ids"]`,
and the temporary message is deleted right after.
After this, every photo prompt during a conversation reuses the cached
file_id instead of re-uploading from disk — much faster and immune to
local network slowness.
"""
import logging
import os
from hashlib import sha256
from io import BytesIO

from telegram.ext import Application

from bot.config import DRIVER_GROUPS, template_path

logger = logging.getLogger(__name__)

# Only the documents the current driver form asks for.
TEMPLATE_NAMES = [
    "license_front",
    "tech_front",
    "tech_back",
]


async def warmup_templates(app: Application) -> None:
    """Pre-upload templates and cache file_ids."""
    from bot.route_settings import destination
    warmup_chat = (destination("APPLICATION_GROUP")
                   or next((group for group in DRIVER_GROUPS if group), None)
                   or destination("TASHKENT_DRIVER_GROUP_1") or None)
    if not warmup_chat:
        logger.warning("warmup: no driver group configured, skipping")
        return

    cache: dict[str, str] = app.bot_data.setdefault("template_file_ids", {})
    hashes: dict[str, str] = app.bot_data.setdefault("template_file_hashes", {})
    cache.pop("passport_back", None)
    hashes.pop("passport_back", None)

    for name in TEMPLATE_NAMES:
        path = template_path(name)
        if not path or not os.path.exists(path):
            logger.warning("warmup: template '%s' not found, skipping", name)
            continue

        with open(path, "rb") as template_file:
            data = template_file.read()
        file_hash = sha256(data).hexdigest()
        if cache.get(name) and hashes.get(name) == file_hash:
            continue

        # Do not let a persisted file_id for an older image survive a change.
        cache.pop(name, None)
        hashes.pop(name, None)
        try:
            upload = BytesIO(data)
            upload.name = os.path.basename(path)
            msg = await app.bot.send_photo(
                chat_id=warmup_chat,
                photo=upload,
                caption="🔄 _warmup_",
                parse_mode="Markdown",
                disable_notification=True,
            )
            if msg and msg.photo:
                cache[name] = msg.photo[-1].file_id
                hashes[name] = file_hash
                logger.info("warmup: '%s' cached", name)
            # Try to delete the warmup message — if it fails, no big deal
            try:
                await app.bot.delete_message(
                    chat_id=warmup_chat, message_id=msg.message_id
                )
            except Exception as e:
                logger.warning("warmup: could not delete temp message: %s", e)
        except Exception as e:
            logger.warning("warmup: '%s' upload failed: %s", name, e)

    logger.info("warmup: %d/%d templates cached",
                len(cache), len(TEMPLATE_NAMES))
