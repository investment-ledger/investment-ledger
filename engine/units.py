"""Validate explicit amount and share scales at the Lite input boundary."""

from decimal import Decimal, InvalidOperation
import re

SCALES = {"unit": 1, "million": 1_000_000, "hundred_million": 100_000_000}


def number(value, label):
    """Read a finite decimal without accepting booleans, nulls or nonnumeric values."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise ValueError(f"{label} must be a finite number")
    try:
        result = Decimal(str(value))
    except InvalidOperation:
        raise ValueError(f"{label} must be a finite number") from None
    if not result.is_finite():
        raise ValueError(f"{label} must be a finite number")
    return result


def positive(value, label):
    result = number(value, label)
    if result <= 0:
        raise ValueError(f"{label} must be positive")
    return result


def scale(value, label):
    if value not in SCALES:
        raise ValueError(f"{label} must be one of {', '.join(SCALES)}")
    return SCALES[value]


def currency(value):
    if not isinstance(value, str) or re.fullmatch(r"[A-Z]{3}", value) is None:
        raise ValueError("currency must be a three-letter uppercase code")
    return value
