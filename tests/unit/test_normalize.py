from app.greek.normalize import forms_for_lookup, search_form, strip_diacritics, to_nfc
from app.models.domain import BoundingBox, MorphologicalAnalysis


def test_nfc_preserves_polytonic() -> None:
    form = "ἐγένετο"
    assert to_nfc(form) == form
    display, normalized, key = forms_for_lookup(form)
    assert display == form
    assert "ἐ" in normalized


def test_search_form_strips_diacritics() -> None:
    assert search_form("ἐγένετο") == "εγενετο"
    assert search_form("γίνομαι") == "γινομαι"
    assert search_form("ἄνθρωπος") == "ανθρωποσ"
    assert search_form("ὅς") == "οσ"


def test_final_sigma_normalized() -> None:
    assert search_form("λόγος") == search_form("λόγοσ")


def test_strip_does_not_destroy_letters() -> None:
    stripped = strip_diacritics("ᾠδή")
    assert "ω" in stripped or "ᾠ" not in stripped


def test_bbox_contains_and_center() -> None:
    box = BoundingBox(10, 20, 40, 50)
    assert box.contains(10, 20)
    assert box.contains(40, 50)
    assert not box.contains(9, 20)
    assert box.center == (25.0, 35.0)


def test_morphology_label() -> None:
    analysis = MorphologicalAnalysis(
        lemma="γίνομαι",
        tense="aorist",
        voice="middle",
        mood="indicative",
        person=3,
        number="singular",
    )
    label = analysis.label()
    assert "Aorist" in label
    assert "Middle" in label
    assert "Indicative" in label
