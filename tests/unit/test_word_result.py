from app.models.domain import (
    BoundingBox,
    Confidence,
    LexicalEntry,
    MorphologicalAnalysis,
    OCRWord,
    ResultState,
    WordResult,
)


def test_word_result_event_shape() -> None:
    result = WordResult(
        surface_form="ἐγένετο",
        state=ResultState.LOOKUP_SUCCESS,
        lemma="γίνομαι",
        morphology=MorphologicalAnalysis(
            lemma="γίνομαι",
            tense="aorist",
            voice="middle",
            mood="indicative",
            person=3,
            number="singular",
        ),
        definitions=[
            LexicalEntry(lemma="γίνομαι", gloss="to become", source_name="Demo Koine seed")
        ],
        source="Demo Koine seed",
        confidence=Confidence(ocr=0.96, selection=0.98, morphology=0.93),
    )
    event = result.to_event()
    assert event["type"] == "word_selected"
    assert event["surface"] == "ἐγένετο"
    assert event["lemma"] == "γίνομαι"
    assert event["morphology"]["tense"] == "aorist"
    assert "to become" in event["definitions"]
    assert event["confidence"]["ocr"] == 0.96
    assert event["state"] == "LOOKUP_SUCCESS"
    assert event["match_mode"] == "exact"
    assert event["search_key"] == "εγενετο"


def test_ocr_word_bbox_roundtrip() -> None:
    word = OCRWord("λόγος", BoundingBox(1, 2, 3, 4), 0.9, line_id=1)
    assert word.bbox.as_int_tuple() == (1, 2, 3, 4)
