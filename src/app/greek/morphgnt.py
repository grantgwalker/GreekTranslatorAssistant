"""MorphGNT parsing-code translation into the app's morphology fields."""

from __future__ import annotations

from app.models.domain import MorphologicalAnalysis

POS_CODES = {
    "N": "noun",
    "A": "adjective",
    "T": "article",
    "V": "verb",
    "P": "preposition",
    "D": "adverb",
    "C": "conjunction",
    "I": "interjection",
    "R": "pronoun",
    "X": "particle",
    "M": "numeral",
}

TENSE = {
    "P": "present",
    "I": "imperfect",
    "F": "future",
    "A": "aorist",
    "X": "perfect",
    "Y": "pluperfect",
}
VOICE = {"A": "active", "M": "middle", "P": "passive", "E": "middle/passive"}
MOOD = {
    "I": "indicative",
    "D": "imperative",
    "S": "subjunctive",
    "O": "optative",
    "N": "infinitive",
    "P": "participle",
}
CASE = {"N": "nominative", "G": "genitive", "D": "dative", "A": "accusative", "V": "vocative"}
NUMBER = {"S": "singular", "P": "plural", "D": "dual"}
GENDER = {"M": "masculine", "F": "feminine", "N": "neuter"}
DEGREE = {"C": "comparative", "S": "superlative"}
PERSON = {"1": 1, "2": 2, "3": 3}


def parse_pos(code: str) -> str | None:
    if not code:
        return None
    return POS_CODES.get(code[0])


def parse_morphgnt_code(pos_code: str, parsing: str) -> dict:
    """Decode MorphGNT POS + 8-character parsing code."""
    parsing = (parsing + "--------")[:8]
    person_ch, tense_ch, voice_ch, mood_ch, case_ch, number_ch, gender_ch, degree_ch = parsing
    return {
        "pos": parse_pos(pos_code),
        "person": PERSON.get(person_ch),
        "tense": TENSE.get(tense_ch),
        "voice": VOICE.get(voice_ch),
        "mood": MOOD.get(mood_ch),
        "case": CASE.get(case_ch),
        "number": NUMBER.get(number_ch),
        "gender": GENDER.get(gender_ch),
        "degree": DEGREE.get(degree_ch),
    }


def analysis_from_morphgnt(
    lemma: str, pos_code: str, parsing: str, source: str | None = None
) -> MorphologicalAnalysis:
    fields = parse_morphgnt_code(pos_code, parsing)
    return MorphologicalAnalysis(
        lemma=lemma,
        pos=fields["pos"],
        tense=fields["tense"],
        voice=fields["voice"],
        mood=fields["mood"],
        person=fields["person"],
        number=fields["number"],
        case=fields["case"],
        gender=fields["gender"],
        degree=fields["degree"],
        source=source,
    )


def parse_morphgnt_line(line: str) -> dict | None:
    """
    Parse a MorphGNT SBLGNT line:

        010101 N- ----NSF- Βίβλος βίβλος βίβλος βιβλος
    """
    text = line.strip()
    if not text or text.startswith("#"):
        return None
    parts = text.split()
    if len(parts) < 7:
        return None
    ref, pos, parsing, _surface, word, _normalized, lemma = parts[:7]
    fields = parse_morphgnt_code(pos, parsing)
    return {
        "ref": ref,
        "form": word,
        "lemma": lemma,
        **fields,
    }
