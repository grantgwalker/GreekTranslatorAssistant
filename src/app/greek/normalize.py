"""Unicode-safe Greek form normalization for lookup keys."""

from __future__ import annotations

import unicodedata

_COMBINING_GREEK = {
    "\u0342",  # combining perispomeni
    "\u0345",  # ypogegrammeni
    "\u0300",
    "\u0301",
    "\u0308",
    "\u0313",
    "\u0314",
    "\u0344",
}

# Precomposed characters that NFD does not always fully decompose for lookup.
_FINAL_SIGMA = str.maketrans({"ς": "σ", "Ϲ": "σ", "ϲ": "σ"})


def to_nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text.strip())


def strip_diacritics(text: str) -> str:
    """Remove accents, breathings, diaeresis, and iota subscript. Preserve letters."""
    nfd = unicodedata.normalize("NFD", text)
    chars: list[str] = []
    for char in nfd:
        if unicodedata.category(char) == "Mn" or char in _COMBINING_GREEK:
            continue
        chars.append(char)
    stripped = "".join(chars)
    # Remaining precomposed Greek with tonos that failed to decompose.
    stripped = unicodedata.normalize("NFC", stripped)
    return stripped.translate(
        str.maketrans(
            {
                "ά": "α",
                "έ": "ε",
                "ή": "η",
                "ί": "ι",
                "ό": "ο",
                "ύ": "υ",
                "ώ": "ω",
                "Ά": "Α",
                "Έ": "Ε",
                "Ή": "Η",
                "Ί": "Ι",
                "Ό": "Ο",
                "Ύ": "Υ",
                "Ώ": "Ω",
                "ϊ": "ι",
                "ϋ": "υ",
                "ΐ": "ι",
                "ΰ": "υ",
            }
        )
    )


def search_form(text: str) -> str:
    """Diacritic-stripped, case-folded key used for tolerant lookup."""
    folded = strip_diacritics(to_nfc(text)).casefold().translate(_FINAL_SIGMA)
    return "".join(char for char in folded if not char.isspace())


def normalize_form(text: str) -> str:
    """Canonical stored surface form: NFC, trimmed, punctuation stripped."""
    nfc = to_nfc(text)
    cleaned = "".join(
        char
        for char in nfc
        if unicodedata.category(char)[0] not in {"P", "S"} or char in {"ʼ", "᾽"}
    )
    return cleaned.strip()


def forms_for_lookup(text: str) -> tuple[str, str, str]:
    """Return (display_form, normalized_form, search_form)."""
    display = to_nfc(text)
    normalized = normalize_form(display)
    return display, normalized, search_form(normalized)
