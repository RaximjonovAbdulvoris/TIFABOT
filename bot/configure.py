"""Configure local Telegram destination overrides from a terminal."""
import argparse
import asyncio
import logging
import os

from bot.route_settings import (
    NAMANGAN_KEYS, TASHKENT_KEYS, destination, read_settings, save_settings,
    settings_path, validate,
)

LABELS = {
    "driver1": "Haydovchi 1-guruh",
    "driver2": "Haydovchi 2-guruh (ixtiyoriy; o'chirish uchun none)",
    "brand": "Brend guruhi",
    "spectre": "Spectre Energy guruhi",
    "archive": "Arxiv guruhi",
    "application": "Yagona ariza guruhi (barcha arizalar, ikkala shahar)",
}
LABELS["konkurs"] = "Konkurs guruhi"
SINGLE_KEYS = {"application": "APPLICATION_GROUP", "brand": "BRAND_APPLICATION_GROUP",
               "spectre": "SPECTRE_APPLICATION_GROUP", "konkurs": "KONKURS_GROUP",
               "archive": "ARCHIVE_GROUP"}
SINGLE_CHECK_KEYS = SINGLE_KEYS
OPTIONAL = ("driver2",)


async def check_routes(scope: str = "tashkent") -> int:
    """Read-only Telegram checks; never poll, send applications or reveal tokens."""
    from telegram import Bot
    from telegram.error import InvalidToken, TelegramError

    logging.getLogger("httpx").setLevel(logging.WARNING)
    scoped_keys = {
        "tashkent": TASHKENT_KEYS,
        "namangan": NAMANGAN_KEYS,
        "single": SINGLE_CHECK_KEYS,
        "all": {
            **{f"tashkent_{name}": key for name, key in TASHKENT_KEYS.items()},
            **{f"namangan_{name}": key for name, key in NAMANGAN_KEYS.items()},
        },
    }[scope]
    routes = {name: destination(key) for name, key in scoped_keys.items()}
    failures = 0
    for name, value in routes.items():
        if scope == "single" and name != "application" and not value:
            continue
        if not value and name.endswith(OPTIONAL):
            continue
        try:
            validate(scoped_keys[name], value)
        except ValueError as exc:
            print(exc)
            failures += 1
    if failures:
        return 1
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not token:
        print("TELEGRAM_BOT_TOKEN sozlanmagan. Tokenni xavfsiz muhit sozlamasida kiriting.")
        return 1
    try:
        async with Bot(token=token) as bot:
            for name, value in routes.items():
                if not value:
                    continue
                try:
                    chat = await bot.get_chat(int(value))
                    member = await bot.get_chat_member(chat.id, bot.id)
                    if chat.type not in ("group", "supergroup"):
                        raise ValueError("ID guruhga tegishli emas.")
                    if member.status not in ("administrator", "creator"):
                        raise ValueError("Botni guruh administratori qiling.")
                    if not name.endswith("archive") and member.status != "creator" and not getattr(
                        member, "can_delete_messages", False
                    ):
                        raise ValueError("Botga xabarlarni o'chirish ruxsatini bering.")
                    print(f"{scoped_keys[name]}: OK")
                except ValueError as exc:
                    print(f"{scoped_keys[name]}: {exc}")
                    failures += 1
                except TelegramError as exc:
                    print(f"{scoped_keys[name]}: {type(exc).__name__}; ID va bot ruxsatlarini tekshiring.")
                    failures += 1
            try:
                from bot.subscription import required_chats_for_region
                required = required_chats_for_region("namangan" if scope in ("namangan", "all", "single") else "tashkent")
                for chat_id, _, _ in required:
                    channel_member = await bot.get_chat_member(chat_id, bot.id)
                    if channel_member.status not in ("administrator", "creator"):
                        raise ValueError("Bot obuna kanal/guruhida administrator emas.")
                print("Obuna kanal/guruh tekshiruvi: OK")
            except (TelegramError, ValueError):
                print("Obuna kanal/guruh ID va bot administrator huquqini tekshiring.")
                failures += 1
    except InvalidToken:
        print("Telegram tokenni qabul qilmadi. TELEGRAM_BOT_TOKEN ni xavfsiz sozlamada yangilang.")
        return 1
    except TelegramError as exc:
        print(f"Telegram ulanish xatosi: {type(exc).__name__}.")
        return 1
    return 1 if failures else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Guruhlarni terminaldan sozlash.")
    commands = parser.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("tashkent", help="IDlarni kiritish yoki o'zgartirish")
    for name in TASHKENT_KEYS:
        setup.add_argument(f"--{name}", help=LABELS[name])
    namangan = commands.add_parser(
        "namangan", help="Namangan Spectre Energy guruhi ID sini kiritish yoki o'zgartirish"
    )
    namangan.add_argument("--spectre", help=LABELS["spectre"])
    single = commands.add_parser("single", help="Barcha arizalar uchun bitta guruh ID sini kiritish")
    for name in SINGLE_KEYS:
        single.add_argument(f"--{name}", help=LABELS[name])
    commands.add_parser("show", help="Amaldagi IDlar va ularning manbasini ko'rish")
    check = commands.add_parser("check", help="Token, guruhlar va bot ruxsatlarini tekshirish")
    check.add_argument(
        "--scope", choices=("single", "tashkent", "namangan", "all"), default="single",
        help="Tekshiriladigan sozlama (standart: single — yagona guruh)",
    )
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            return asyncio.run(check_routes(args.scope))
        if args.command == "show":
            local = read_settings()
            print(f"Sozlama fayli: {settings_path()}")
            for key in dict.fromkeys((*SINGLE_KEYS.values(), *TASHKENT_KEYS.values(), *NAMANGAN_KEYS.values())):
                source = "CMD/fayl" if key in local else "muhit"
                print(f"{key}: {destination(key) or 'sozlanmagan'} ({source})")
            return 0
        keys = {"tashkent": TASHKENT_KEYS, "namangan": NAMANGAN_KEYS, "single": SINGLE_KEYS}[args.command]
        changes = {
            key: getattr(args, name) for name, key in keys.items()
            if getattr(args, name) is not None
        }
        if not changes:
            print("Mavjud IDni saqlash uchun Enter bosing. Token kiritmang.")
            for name, key in keys.items():
                current = destination(key)
                answer = input(f"{LABELS[name]} [{current or 'sozlanmagan'}]: ").strip()
                changes[key] = answer or current
        for key, value in changes.items():
            if key == TASHKENT_KEYS["driver2"] and value.lower() == "none":
                changes[key] = ""
        # Validate the complete effective setup before saving any change.
        for name, key in keys.items():
            if args.command == "single" and name != "application" and not changes.get(key, destination(key)):
                continue
            validate(key, changes.get(key, destination(key)))
        save_settings(changes)
        print(f"Saqlandi: {settings_path()}")
        print("Bu IDlar muhit sozlamalaridan ustun. Bot shu kompyuterda ishlashi kerak.")
        print(f"Tekshirish: python -m bot.configure check --scope {args.command}")
        return 0
    except (ValueError, OSError) as exc:
        print(f"Sozlash xatosi: {exc}")
        return 1
    except (EOFError, KeyboardInterrupt):
        print("\nBekor qilindi; IDlar o'zgartirilmadi.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
