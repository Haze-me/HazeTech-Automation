"""Turn differently-typed versions of the same value into one comparable key."""
import re
from urllib.parse import urlsplit

# On these sites the host is shared by many businesses, so the path identifies the page.
SHARED_HOSTS = {
    "facebook.com", "instagram.com", "twitter.com", "x.com", "linkedin.com", "tiktok.com",
    "youtube.com", "wa.me", "linktr.ee", "sites.google.com", "business.site",
}


def phone_key(value: str) -> str | None:
    """International digits without '+'. Local Nigerian numbers get the 234 prefix."""
    value = (value or "").strip()
    if not value or not re.fullmatch(r"\+?[\d\s().-]+", value):
        return None
    international = value.startswith("+")
    digits = re.sub(r"\D", "", value)
    if not international and digits.startswith("00"):
        digits, international = digits[2:], True
    if digits.startswith("2340"):  # "+234 0803..." is a common mistake
        digits = "234" + digits[4:]
    elif not international:
        if len(digits) == 11 and digits.startswith("0"):
            digits = "234" + digits[1:]
        elif len(digits) == 10 and digits[0] in "789":
            digits = "234" + digits
    if digits.startswith("234"):
        return digits if 11 <= len(digits) <= 13 else None
    return digits if international and 8 <= len(digits) <= 15 else None


def text_key(value: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", (value or "").casefold()).split())


def website_key(url: str) -> str | None:
    if not url:
        return None
    parts = urlsplit(url if "://" in url else f"https://{url}")
    host = (parts.hostname or "").lower().removeprefix("www.")
    if not host:
        return None
    if host in SHARED_HOSTS:
        path = parts.path.rstrip("/").lower()
        query = f"?{parts.query}" if parts.query else ""
        return f"{host}{path}{query}" if path else None
    return host
