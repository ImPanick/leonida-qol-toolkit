"""Exact integer money parsing, with explicit decimal marks and no grouping."""
from __future__ import annotations

from enum import Enum
import re

from .errors import ToolkitError
from .models import MAX_UNITS, MoneyRules


class AmountFormat(str, Enum):
    DOT = "dot"
    COMMA = "comma"


def parse_amount(text: str, rules: MoneyRules, number_format: AmountFormat = AmountFormat.DOT) -> int:
    if not isinstance(text, str) or not 1 <= len(text) <= 32:
        raise ToolkitError("amount_syntax", "Amount must be 1 to 32 characters.")
    if not isinstance(number_format, AmountFormat):
        raise ToolkitError("amount_locale", "Select dot or comma decimal format explicitly.")
    mark = "." if number_format is AmountFormat.DOT else ","
    pattern = r"[0-9]+" if rules.decimals == 0 else rf"[0-9]+(?:{re.escape(mark)}[0-9]{{1,{rules.decimals}}})?"
    if not re.fullmatch(pattern, text):
        raise ToolkitError("amount_syntax", "Use ASCII digits and the selected decimal mark; grouping is not accepted.")
    whole, _, fraction = text.partition(mark)
    units = int(whole) * (10**rules.decimals) + int(fraction.ljust(rules.decimals, "0") or "0")
    if units > MAX_UNITS:
        raise ToolkitError("amount_overflow", "Amount exceeds the integer transaction range.")
    rules.validate(units)
    return units
