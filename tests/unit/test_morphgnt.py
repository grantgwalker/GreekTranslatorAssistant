from app.greek.morphgnt import analysis_from_morphgnt, parse_morphgnt_line


def test_parse_egeneto_line() -> None:
    line = "010101 V- 3AMI-S-- ἐγένετο ἐγένετο ἐγένετο γινομαι"
    parsed = parse_morphgnt_line(line)
    assert parsed is not None
    assert parsed["form"] == "ἐγένετο"
    assert parsed["lemma"] == "γινομαι"
    assert parsed["tense"] == "aorist"
    assert parsed["voice"] == "middle"
    assert parsed["mood"] == "indicative"
    assert parsed["person"] == 3
    assert parsed["number"] == "singular"


def test_analysis_label() -> None:
    analysis = analysis_from_morphgnt("γίνομαι", "V-", "3AMI-S--")
    label = analysis.label()
    assert "Aorist" in label
    assert "Middle" in label
    assert "3rd" in label
