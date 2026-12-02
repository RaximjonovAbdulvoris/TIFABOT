"""Shared input normalisation for every application form."""
from datetime import date
import re

_PLATE_SEPARATORS = re.compile(r"[\s\-_.]+")
_PLATE_ALLOWED = re.compile(r"[0-9A-Z]{5,10}")
# Users sometimes type a plate with a Cyrillic keyboard; these letters look
# identical to the Latin ones printed on Uzbek plates.
_CYRILLIC_LOOKALIKES = str.maketrans("АВЕКМНОРСТУХ", "ABEKMHOPCTYX")


def normalize_phone(value: str | None) -> str | None:
    """Return an Uzbek mobile number as ``998XXXXXXXXX`` or ``None``.

    Accepts Telegram contact numbers, ``+998 90 123-45-67`` style text and the
    nine-digit local form ``901234567``.
    """
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 9:
        digits = "998" + digits
    return digits if re.fullmatch(r"998[0-9]{9}", digits) else None


def normalize_plate(value: str | None) -> str | None:
    """Uppercase a vehicle plate and drop spaces/separators.

    ``01 a 123-bc`` becomes ``01A123BC``. Only Latin letters and digits are
    accepted so operators and Google Sheets always receive one spelling.
    """
    plate = _PLATE_SEPARATORS.sub("", (value or "").strip().upper())
    plate = plate.translate(_CYRILLIC_LOOKALIKES)
    return plate if _PLATE_ALLOWED.fullmatch(plate) else None


def valid_vehicle_year(value: str | None, today: date | None = None) -> bool:
    year = (value or "").strip()
    if not year.isdigit():
        return False
    latest = (today or date.today()).year + 1
    return 1980 <= int(year) <= latest
