import os

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
if not BOT_TOKEN:
    raise SystemExit(
        "TELEGRAM_BOT_TOKEN sozlanmagan. .env faylini to'ldiring yoki "
        "muhit o'zgaruvchisini eksport qiling."
    )

CHANNEL = os.environ.get("CHANNEL", "@WB_HUMO_TAXI")

# Namangan destinations. Missing values are allowed: the bot then tells the
# applicant that the destination is not configured instead of crashing at boot.
DRIVER_GROUPS = [
    os.environ.get("DRIVER_GROUP_1", "").strip(),
    os.environ.get("DRIVER_GROUP_2", "").strip(),
]

BRAND_GROUP = os.environ.get("BRAND_GROUP", "").strip()

ARCHIVE_GROUP = os.environ.get("ARCHIVE_GROUP", "").strip()

TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "templates")


def template_path(name: str) -> str | None:
    from bot.template_cards import generated_directory
    # Original sample images installed on the server take precedence over the
    # synthetic cards. The four-sided car sample is a single legacy image.
    original_names = (name, 'car_sides') if name.startswith('car_') else (name,)
    for original_name in original_names:
        for ext in ('jpg', 'jpeg', 'png', 'webp'):
            path = os.path.join(TEMPLATES_DIR, f'{original_name}.{ext}')
            if os.path.isfile(path):
                return path
    generated = generated_directory() / f"{name}.png"
    if generated.exists():
        return str(generated)
    return None
