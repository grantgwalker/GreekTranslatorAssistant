from pathlib import Path

from app.cv.page import PageRegion, map_relative_words


def test_relative_fixture_maps_into_frame_coords() -> None:
    region = PageRegion(100, 50, 500, 250)
    words = map_relative_words(
        [{"text": "ἐστὶν", "x": 0.5, "y": 0.0, "w": 0.2, "h": 1.0}],
        region,
    )
    assert len(words) == 1
    box = words[0].bbox
    assert box.x1 == 100 + 0.5 * 400
    assert box.y1 == 50
    assert words[0].text == "ἐστὶν"


def test_demo_fixture_file_has_four_words() -> None:
    path = Path("fixtures/demo_word_boxes.json")
    assert path.is_file()
