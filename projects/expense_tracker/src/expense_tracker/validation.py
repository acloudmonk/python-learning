"""Validate dates and amounts from command arguments and CSV files."""

import argparse
import re
from datetime import date


def parse_amount(text: str) -> int:
    """Convert a positive amount with up to two decimal places to cents."""
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?|\.[0-9]{1,2}", text):
        raise argparse.ArgumentTypeError("use a positive amount with up to two decimal places")

    whole, _, fraction = text.partition(".")
    whole = whole.lstrip("0")
    if len(whole) > 17:
        raise argparse.ArgumentTypeError("amount is too large")

    cents = int(whole or "0") * 100 + int(fraction.ljust(2, "0"))
    if cents < 1:
        raise argparse.ArgumentTypeError("amount must be greater than zero")
    if cents > 2**63 - 1:
        raise argparse.ArgumentTypeError("amount is too large")
    return cents


def parse_date(text: str) -> date:
    try:
        parsed = date.fromisoformat(text)
        if parsed.isoformat() == text:
            return parsed
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("use a valid date in YYYY-MM-DD format")
