from app.cv.selection import StabilizedSelector, distance_to_box, select_word
from app.models.domain import BoundingBox, OCRWord


def _word(text: str, x1: float, y1: float, x2: float, y2: float) -> OCRWord:
    return OCRWord(text=text, bbox=BoundingBox(x1, y1, x2, y2), confidence=1.0)


WORDS = [
    _word("ὁ", 80, 200, 140, 260),
    _word("ἄνθρωπος", 160, 200, 420, 260),
    _word("ἐστὶν", 440, 200, 560, 260),
    _word("ἀγαθός", 580, 200, 760, 260),
]


PURE = {"padding_px": 0.0, "contact_offset_y": 0.0}


def test_select_inside_unique_box() -> None:
    selected, score = select_word((500, 230), WORDS, **PURE)
    assert selected is not None
    assert selected.text == "ἐστὶν"
    assert score == 1.0


def test_select_near_box_within_tolerance() -> None:
    selected, score = select_word((578, 230), WORDS, tolerance_px=30, **PURE)
    assert selected is not None
    assert selected.text == "ἀγαθός"
    assert score < 1.0


def test_select_none_when_far() -> None:
    selected, score = select_word((10, 10), WORDS, tolerance_px=12, **PURE)
    assert selected is None
    assert score == 0.0


def test_overlapping_picks_closest_center() -> None:
    overlapping = [
        _word("left", 0, 0, 50, 50),
        _word("right", 30, 0, 80, 50),
    ]
    selected, _ = select_word((45, 25), overlapping, **PURE)
    assert selected is not None
    assert selected.text == "right"


def test_contact_offset_shifts_hit_upward() -> None:
    selected, _ = select_word((500, 268), WORDS, padding_px=0, contact_offset_y=-12)
    assert selected is not None
    assert selected.text == "ἐστὶν"


def test_distance_inside_is_zero() -> None:
    assert distance_to_box(100, 220, WORDS[0].bbox) == 0.0


def test_stabilized_selector_requires_persistence() -> None:
    selector = StabilizedSelector(persist_frames=3)
    a = WORDS[2]
    b = WORDS[3]
    assert selector.update(a) is None
    assert selector.update(a) is None
    assert selector.update(a) is a
    assert selector.update(b) is a
    assert selector.update(b) is a
    assert selector.update(b) is b
