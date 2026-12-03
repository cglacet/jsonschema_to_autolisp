from __future__ import annotations

import re
import unicodedata

SEPARATORS = (":", "_", "-")


def _words(value: str) -> list[str]:
    """Split a JSON name into lowercase words.

    Handles camelCase, PascalCase, acronyms, spaces, dots, slashes, and accents.
    """
    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", value)
    value = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", value)
    parts = re.split(r"[^0-9A-Za-z]+", value)
    return [part.lower() for part in parts if part]


def identifier(value: str, separator: str = ":") -> str:
    """Normalize a JSON name into an AutoLISP symbol component."""
    if separator not in SEPARATORS:
        raise ValueError(f"unsupported separator: {separator!r}")

    words = _words(value) or ["unnamed"]
    result = separator.join(words)
    if result[0].isdigit():
        result = "n" + result
    return result


def pascal(value: str) -> str:
    """Return a human-readable PascalCase name."""
    return "".join(word.capitalize() for word in _words(value)) or "Value"


def unique(base: str, used: set[str], separator: str = ":") -> str:
    """Return BASE, or BASE<sep>2, BASE<sep>3, ... when it is already used."""
    candidate = base
    counter = 2
    while candidate in used:
        candidate = f"{base}{separator}{counter}"
        counter += 1
    used.add(candidate)
    return candidate
