"""Everything the applicant sees about the company lives here.

Edit this file (or set the matching environment variables) to change the
name, phone number, social links and office addresses. Empty values are
simply left out of the messages.
"""
import os


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


BRAND_NAME = _env("BRAND_NAME", "TIFA TAXI")
SUPPORT_PHONE = _env("SUPPORT_PHONE") or "+998 78 113-00-17"

# Per-city contact details shown by «Bog'lanish uchun».
CONTACTS = {
    "tashkent": {
        "phone": _env("TASHKENT_CONTACT_PHONE") or SUPPORT_PHONE,
        "telegram": _env("TASHKENT_CONTACT_TELEGRAM") or "@Yandextifa193",
        "channel_url": _env("TASHKENT_CONTACT_CHANNEL_URL"),
        "instagram": _env("TASHKENT_CONTACT_INSTAGRAM"),
    },
    "namangan": {
        "phone": _env("NAMANGAN_CONTACT_PHONE") or SUPPORT_PHONE,
        "telegram": _env("NAMANGAN_CONTACT_TELEGRAM") or "@Yandextifa193",
        "channel_url": _env("NAMANGAN_CONTACT_CHANNEL_URL"),
        "instagram": _env("NAMANGAN_CONTACT_INSTAGRAM"),
    },
}

# Per-city office shown by «Ofis manzili».
OFFICES = {
    "tashkent": {
        "address": _env("TASHKENT_OFFICE_ADDRESS"),
        "landmark": _env("TASHKENT_OFFICE_LANDMARK"),
        "map_url": _env("TASHKENT_OFFICE_MAP_URL"),
    },
    "namangan": {
        "address": _env("NAMANGAN_OFFICE_ADDRESS"),
        "landmark": _env("NAMANGAN_OFFICE_LANDMARK"),
        "map_url": _env("NAMANGAN_OFFICE_MAP_URL"),
    },
}

PENDING_INFO = "Ma’lumot tez orada qo‘shiladi."


def support_line(prefix: str = "Savollar uchun") -> str:
    """``"\\n\\nSavollar uchun: +998 ..."`` or an empty string."""
    return f"\n\n{prefix}: {SUPPORT_PHONE}" if SUPPORT_PHONE else ""
