"""Tolerant matching for common Greek OCR mistakes."""

from __future__ import annotations

from app.greek.normalize import search_form

# Latin/digit glyphs Tesseract often emits instead of Greek.
_LATIN_TO_GREEK = str.maketrans(
    {
        "A": "Α",
        "B": "Β",
        "E": "Ε",
        "H": "Η",
        "I": "Ι",
        "K": "Κ",
        "M": "Μ",
        "N": "Ν",
        "O": "Ο",
        "P": "Ρ",
        "T": "Τ",
        "X": "Χ",
        "Y": "Υ",
        "Z": "Ζ",
        "a": "α",
        "e": "ε",
        "i": "ι",
        "k": "κ",
        "o": "ο",
        "p": "ρ",
        "u": "υ",
        "v": "ν",
        "w": "ω",
        "n": "ν",
        "c": "σ",
        "s": "σ",
        "y": "υ",
        "g": "γ",
        "t": "τ",
        "d": "δ",
        "l": "λ",
        "r": "ρ",
        "f": "φ",
        "h": "η",
        "m": "μ",
        "b": "β",
        "z": "ζ",
        "x": "χ",
        "0": "ο",
        "1": "ι",
    }
)

# Visually confusable Greek letters after diacritics are stripped.
_CONFUSIONS: dict[str, tuple[str, ...]] = {
    "ν": ("υ",),
    "υ": ("ν",),
    "ο": ("σ", "θ", "ω"),
    "σ": ("ο", "ς"),
    "θ": ("ο",),
    "ω": ("ο",),
    "ι": ("η",),
    "η": ("ι",),
    "ρ": ("φ",),
}


def apply_latin_lookalikes(text: str) -> str:
    return text.translate(_LATIN_TO_GREEK)


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        curr = [i]
        for j, cb in enumerate(b, start=1):
            ins = curr[j - 1] + 1
            delete = prev[j] + 1
            sub = prev[j - 1] + (ca != cb)
            curr.append(min(ins, delete, sub))
        prev = curr
    return prev[-1]


def candidate_search_keys(surface: str, max_keys: int = 160) -> list[str]:
    """
    Generate lookup keys for an observed (possibly OCR-garbled) surface form.

    Exact search_form is always first. Later keys are Latin-lookalike and
    single-edit confusion variants — not a general spellchecker.
    """
    seen: set[str] = set()
    ordered: list[str] = []

    def add(key: str) -> None:
        if not key or key in seen or len(ordered) >= max_keys:
            return
        seen.add(key)
        ordered.append(key)

    mapped = apply_latin_lookalikes(surface)
    add(search_form(surface))
    add(search_form(mapped))

    base = search_form(mapped)
    for i, char in enumerate(base):
        for alt in _CONFUSIONS.get(char, ()):
            add(base[:i] + alt + base[i + 1 :])
        add(base[:i] + base[i + 1 :])  # deletion (extra OCR stroke)
        if i + 1 < len(base):
            add(base[:i] + base[i + 1] + base[i] + base[i + 2 :])  # transpose
    return ordered
