"""Regional routing. Missing destinations never fall back to another branch."""
from bot.config import ARCHIVE_GROUP, BRAND_GROUP, DRIVER_GROUPS
from bot.route_settings import destination

NAMANGAN = "namangan"
TASHKENT = "tashkent"
REGION_NAMES = {TASHKENT: "Toshkent shahri", NAMANGAN: "Namangan shahri"}


def get_region(context) -> str | None:
    region = context.user_data.get("region")
    return region if region in REGION_NAMES else None


def region_name(region: str) -> str:
    from bot.branding import BRAND_NAME
    if region not in REGION_NAMES:
        raise KeyError(region)
    return BRAND_NAME


def clear_application(context) -> None:
    region = get_region(context)
    context.user_data.clear()
    if region:
        context.user_data["region"] = region


def single_group() -> str:
    """APPLICATION_GROUP: one group that receives every application type
    from both cities. When it is set, the per-city groups are not used."""
    return destination("APPLICATION_GROUP")


def driver_groups(region: str) -> list[str]:
    if region not in REGION_NAMES:
        return []
    if single := single_group():
        return [single]
    if region == NAMANGAN:
        return [group for group in DRIVER_GROUPS if group]
    if region == TASHKENT:
        return [value for i in (1, 2)
                if (value := destination(f"TASHKENT_DRIVER_GROUP_{i}"))]
    return []


def application_group(region: str, kind: str) -> str:
    if region not in REGION_NAMES:
        return ""
    shared_key = {"brand": "BRAND_APPLICATION_GROUP", "spectre": "SPECTRE_APPLICATION_GROUP",
                  "konkurs": "KONKURS_GROUP"}.get(kind)
    if shared_key and (shared := destination(shared_key)):
        return shared
    if region in REGION_NAMES and kind in ("brand", "spectre") and (single := single_group()):
        return single
    if region == NAMANGAN and kind == "brand":
        return BRAND_GROUP
    if region == NAMANGAN and kind == "spectre":
        return destination("NAMANGAN_SPECTRE_GROUP")
    if region == TASHKENT and kind in ("brand", "spectre"):
        key = "TASHKENT_BRAND_GROUP" if kind == "brand" else "TASHKENT_SPECTRE_GROUP"
        return destination(key)
    return ""


def archive_group(region: str) -> str:
    """One ARCHIVE_GROUP serves both cities unless a Tashkent override is set."""
    if region in REGION_NAMES and (shared := destination("ARCHIVE_GROUP")):
        return shared
    if region == NAMANGAN:
        return ARCHIVE_GROUP
    if region == TASHKENT:
        return destination("TASHKENT_ARCHIVE_GROUP") or (ARCHIVE_GROUP if single_group() else "")
    return ""
