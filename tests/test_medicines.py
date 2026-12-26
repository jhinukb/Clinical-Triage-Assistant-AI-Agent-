import json

import pytest

import medicines


def medicine(name, classes=(), typed=None, **sections):
    labels = [{"set_id": "abc", "sections": sections}] if sections else []
    return {"name": typed or name, "suggestion": None,
            "ingredients": [{"name": name, "classes": list(classes), "labels": labels}]}


NSAID = ["Nonsteroidal Anti-inflammatory Drug"]


@pytest.mark.parametrize("text, other, severity", [
    ("Warfarin and ibuprofen together raise the risk of serious bleeding.", medicine("ibuprofen"), "severe"),
    ("Ibuprofen may raise the level of this medicine.", medicine("ibuprofen"), "moderate"),
    ("NSAIDs may raise the level of this medicine.", medicine("ibuprofen", NSAID), "moderate"),
    ("Ibuprofen did not affect the level of this medicine.", medicine("ibuprofen"), "none"),
    ("Aspirin may raise the level of this medicine.", medicine("ibuprofen"), "none"),
    ("Taking it with St. John's Wort may lower its level.", medicine("st. john's wort extract"), "moderate"),
    ("Avoid strong CYP3A4 inhibitors.", medicine("clarithromycin", ["Cytochrome P450 3A4 Inhibitors"]), "moderate"),
    ("Rifampin, an inducer of CYP3A4 and inhibitor of OATP1B1, lowers its level.",
     medicine("clarithromycin", ["Cytochrome P450 3A4 Inhibitors"]), "none"),
    ("For contraindications of amoxicillin indicated in combination with this medicine, see its label.",
     medicine("amoxicillin"), "none"),
])
def test_severity_comes_from_the_label_text(text, other, severity):
    first = medicine("warfarin", drug_interactions=text)
    assert medicines.compare(first, other)["severity"] == severity
    assert medicines.compare(other, first)["severity"] == severity


def test_contraindications_are_severe_unless_about_allergy():
    first = medicine("sildenafil", contraindications="Use with nitroglycerin.")
    assert medicines.compare(first, medicine("nitroglycerin"))["severity"] == "severe"
    first = medicine("ibuprofen", contraindications="Patients who had asthma or urticaria after aspirin.")
    assert medicines.compare(first, medicine("aspirin"))["severity"] == "none"


def test_a_labels_own_group_only_counts_for_a_second_medicine():
    alone = medicine("ibuprofen", NSAID, boxed_warning="NSAIDs can cause fatal heart attacks.")
    both = medicine("ibuprofen", NSAID, drug_interactions="Concomitant use with other NSAIDs is not recommended.")
    assert medicines.compare(alone, medicine("naproxen", NSAID))["severity"] == "none"
    assert medicines.compare(both, medicine("naproxen", NSAID))["severity"] == "severe"


def no_more_labels(ingredient, naming):
    return []


def test_other_copies_of_a_label_are_searched():
    def find(ingredient, naming):
        return [{"set_id": "x", "sections": {"drug_interactions": "Trimethoprim can cause severe marrow suppression."}}] if ingredient == "methotrexate" else []

    first = medicine("methotrexate", drug_interactions="Antifolate drugs.")
    assert medicines.compare(first, medicine("trimethoprim"))["severity"] == "none"
    assert medicines.compare_more_labels(first, medicine("trimethoprim"), find)["severity"] == "severe"


def checker(*known):
    known = {m["name"]: m for m in known}
    return lambda name: known.get(name, {"name": name, "suggestion": "Did you mean ibuprofen?", "ingredients": []})


def test_check_uses_the_ai_only_to_explain():
    look_up = checker(medicine("warfarin", drug_interactions="Ibuprofen raises bleeding."), medicine("ibuprofen"),
                      medicine("zinc"), medicine("iron"))
    answer = json.dumps([{"id": 0, "effect": "More bleeding.", "advice": "Ask.", "severity": "none"}, {"id": 9}])
    result = medicines.check(["warfarin", "ibuprofen", "zinc", "iron", "ibuprofin", "Warfarin"][:5], lambda p: answer, look_up, no_more_labels)
    [pair] = result["pairs"]
    assert (pair["drugs"], pair["severity"], pair["effect"]) == (["warfarin", "ibuprofen"], "moderate", "More bleeding.")
    assert pair["quotes"][0]["quote"] == "Ibuprofen raises bleeding."
    assert result["clear"] == [["warfarin", "zinc"], ["warfarin", "iron"]]
    # The rest had no label to look in, or no such medicine
    assert [n["name"] for n in result["not_checked"]] == ["ibuprofin", "ibuprofen + zinc", "ibuprofen + iron", "zinc + iron"]


def test_warnings_stay_when_the_ai_cannot_answer():
    look_up = checker(medicine("warfarin", drug_interactions="Ibuprofen raises bleeding."), medicine("ibuprofen"))
    result = medicines.check(["warfarin", "ibuprofen"], lambda p: "", look_up, no_more_labels)
    assert result["pairs"][0]["quotes"] and "effect" not in result["pairs"][0]


def test_same_ingredient_twice():
    look_up = checker(medicine("acetaminophen", typed="Tylenol"), medicine("acetaminophen", typed="paracetamol", warnings="Liver."))
    [pair] = medicines.check(["Tylenol", "paracetamol"], lambda p: "", look_up, no_more_labels)["pairs"]
    assert pair["severity"] == "severe" and "acetaminophen" in pair["effect"]


def test_names_from_a_message():
    assert medicines.read_names("x", lambda p: '["warfarin", "", 3, " Advil "]') == ["warfarin", "Advil"]
    assert medicines.read_names("x", lambda p: "none") == []
    assert medicines.read_names("x", lambda p: "") is None


def test_unknown_names_get_a_suggestion_and_are_not_guessed():
    def get(url, **params):
        if url.endswith("approximateTerm.json"):
            return {"approximateGroup": {"candidate": [{"name": "Ibuprofen"}]}}
        return {}

    assert medicines.find_ingredients("ibuprofin", get) == ([], "Did you mean ibuprofen?")
    assert medicines.find_ingredients("qqq", get) == ([], None)
