import re
from decimal import Decimal, InvalidOperation

from email_validator import EmailNotValidError, validate_email


def normalize_email(value):
    try:
        return validate_email(value.strip(), check_deliverability=False).normalized
    except (AttributeError, EmailNotValidError):
        return None


def parse_positive_quantity(value):
    try:
        quantity = int(value)
    except (TypeError, ValueError):
        return None
    return quantity if quantity > 0 else None


def parse_nonnegative_quantity(value):
    try:
        quantity = int(value)
    except (TypeError, ValueError):
        return None
    return quantity if quantity >= 0 else None


def parse_price(value):
    try:
        price = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return None
    if not price.is_finite() or price <= 0 or price.as_tuple().exponent < -2:
        return None
    return price.quantize(Decimal("0.01"))


def valid_password(password):
    return (
        len(password) >= 10
        and re.search(r"[a-z]", password)
        and re.search(r"[A-Z]", password)
        and re.search(r"\d", password)
    )


def make_slug(value):
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:160] or "listing"
