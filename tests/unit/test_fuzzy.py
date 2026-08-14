from app.greek.fuzzy import apply_latin_lookalikes, candidate_search_keys, levenshtein


def test_latin_lookalikes_map_to_greek() -> None:
    assert apply_latin_lookalikes("egeneto") == "εγενετο"
    assert "εγενετο" in candidate_search_keys("egeneto")


def test_nu_upsilon_confusion() -> None:
    keys = candidate_search_keys("εγεuετο")
    assert any(key == "εγενετο" or "εγεν" in key for key in keys)


def test_levenshtein() -> None:
    assert levenshtein("εγενετο", "εγενετο") == 0
    assert levenshtein("εγενετο", "εγεvετο") == 1
