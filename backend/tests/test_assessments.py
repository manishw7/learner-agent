def test_registry_exposes_all_subjects():
    from app.services import assessments

    specs = {spec.key: spec for spec in assessments.all_specs()}
    assert {"ielts", "gre", "german", "mathematics", "machine_learning"} <= set(specs)
    for spec in specs.values():
        assert spec.criteria, spec.key
        assert spec.prompt_fragment().startswith("Assessment framework")


def test_ielts_feedback_is_explicitly_not_official():
    from app.services.assessments import ielts

    assert ielts.SPEC.official is False
    assert "NOT an official" in ielts.SPEC.disclaimer
    assert "examiner" in ielts.SPEC.disclaimer.lower()
    assert {criterion.id for criterion in ielts.SPEC.criteria} >= {"task_response", "coherence", "lexical", "grammar"}


def test_gre_quant_validation():
    from app.services.assessments import gre

    assert gre.validate_quant_item("42")["valid"] is True
    assert gre.validate_quant_item("not a number")["valid"] is False
    assert gre.validate_quant_item("42", ["41", "42", "43"])["valid"] is True
    assert gre.validate_quant_item("42", ["1", "2"])["valid"] is False
    assert gre.validate_quant_item("42", ["only one"])["valid"] is False
    assert gre.validate_quant_item("inf")["valid"] is False


def test_german_cefr_levels():
    from app.services.assessments.german import CEFR_LEVELS, normalize_level

    assert CEFR_LEVELS == ["A1", "A2", "B1", "B2", "C1", "C2"]
    assert normalize_level("b2") == "B2"
    assert normalize_level("nonsense") == "A1"
    assert normalize_level(None) == "A1"


def test_kind_mapping():
    from app.services import assessments

    assert assessments.spec_for_kind("ielts_writing").key == "ielts"
    assert assessments.spec_for_kind("ielts_speaking").key == "ielts"
    assert assessments.spec_for_kind("gre_quant").key == "gre"
    assert assessments.spec_for_kind("german_dialogue").key == "german"
    assert assessments.spec_for_kind("math").key == "mathematics"
    assert assessments.spec_for_kind("coding") is None


def test_assessments_endpoint(client):
    response = client.get("/api/assessments")
    assert response.status_code == 200
    keys = {item["key"] for item in response.json()["assessments"]}
    assert "ielts" in keys and "gre" in keys
    ielts = next(item for item in response.json()["assessments"] if item["key"] == "ielts")
    assert ielts["official"] is False
