import re
from decimal import Decimal, InvalidOperation

MONEY_PATTERN = re.compile(r"^[0-9]+\.[0-9]{2}$")


def parse_money(value):
    if not isinstance(value, str) or not MONEY_PATTERN.fullmatch(value):
        raise ValueError("amount")
    try:
        amount = Decimal(value)
    except InvalidOperation:
        raise ValueError("amount") from None
    if amount <= 0:
        raise ValueError("amount")
    return amount


def money_to_cents(value):
    amount = parse_money(value) if isinstance(value, str) else Decimal(str(value))
    return int(amount * 100)


def cents_to_money(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def to_float(value):
    if isinstance(value, str):
        value = parse_money(value)
    else:
        raise ValueError("amount")
    return float(value)


def round_rupees(value):
    return float(parse_money(value))


def as_money(value):
    if isinstance(value, str):
        return cents_to_money(money_to_cents(value))
    cents = int(round(float(value) * 100))
    return cents_to_money(cents)
