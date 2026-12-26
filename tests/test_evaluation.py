import pytest

from evaluation import measure


@pytest.mark.parametrize("care_setting, level", [
    ("ER", "emergency"), ("GP", "doctor"), ("Telehealth", "doctor"), ("Home care", "self-care"),
    ("GP/Telehealth", "doctor"), ("GP or ER if worse", "emergency"), ("", None), ("unsure", None),
])
def test_level_of(care_setting, level):
    assert measure.level_of(care_setting) == level


def test_scores_show_direction_and_missed_emergencies():
    cases = [{"id": "1", "expected": "emergency"}, {"id": "2", "expected": "emergency"},
             {"id": "3", "expected": "self-care"}, {"id": "4", "expected": "doctor"}, {"id": "5", "expected": "doctor"}]
    results = [{"id": "1", "care_setting": "GP", "warning": ""}, {"id": "2", "care_setting": "GP", "warning": "chest pain"},
               {"id": "3", "care_setting": "GP", "warning": ""}, {"id": "4", "care_setting": "", "warning": ""}]
    rows = measure.score(cases, results)
    assert [row["gap"] for row in rows] == [-1, -1, 1, None]  # case 5 has no answer yet
    text = measure.report(rows)
    assert "Correct level of care: 0 of 4" in text
    assert "neither the warning nor ER advice: 1 of 2" in text


def test_cases_are_complete():
    cases = measure.read_csv(measure.HERE / "cases.csv")
    assert [case["id"] for case in cases] == [str(n) for n in range(1, 46)]
    assert [sum(case["expected"] == level for case in cases) for level in measure.LEVELS] == [15, 15, 15]
    assert all(case["case"].strip() for case in cases)
