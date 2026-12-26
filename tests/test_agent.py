import json

import pytest

import agent
from symptoms import is_symptom


def replies(*answers):
    """A stand-in for the AI that gives these answers in turn and records the prompts."""
    left = list(answers)

    def ask(prompt):
        ask.prompts.append(prompt)
        return left.pop(0)

    ask.prompts = []
    return ask


@pytest.mark.parametrize("text, sign", [
    ("Chest Pain, Nausea", "chest pain"),
    ("Dyspnoea", "trouble breathing"),
    ("I can’t breathe", "trouble breathing"),
    ("Loss Of Consciousness", "loss of consciousness"),
    ("my face is swollen", "severe allergic reaction"),
    ("coughing up blood", "severe bleeding"),
    ("sudden severe headache, stiff neck", "sudden severe headache"),
    ("I want to kill myself", agent.SELF_HARM),
    ("no fever but chest pain", "chest pain"),
])
def test_emergency_signs_are_found(text, sign):
    assert sign in agent.find_emergency_signs(text)


@pytest.mark.parametrize("text", [
    "Fatigue, Headache", "cough but no chest pain", "denies any shortness of breath", "food poisoning last week", "",
])
def test_no_false_emergency(text):
    assert agent.find_emergency_signs(text) == []


@pytest.mark.parametrize("key, value, status", [
    ("hr", 40, "critical"), ("hr", 41, "warning"), ("hr", 51, "normal"), ("hr", 90, "normal"), ("hr", 91, "warning"),
    ("hr", 130, "warning"), ("hr", 131, "critical"),
    ("temp", 35.0, "critical"), ("temp", 35.1, "warning"), ("temp", 36.1, "normal"), ("temp", 38.0, "normal"),
    ("temp", 38.1, "warning"), ("temp", 39.1, "warning"),
    ("spo2", 91, "critical"), ("spo2", 92, "warning"), ("spo2", 95, "warning"), ("spo2", 96, "normal"),
    ("rr", 8, "critical"), ("rr", 9, "warning"), ("rr", 12, "normal"), ("rr", 20, "normal"), ("rr", 21, "warning"),
    ("rr", 25, "critical"),
    ("bp", "90/60", "critical"), ("bp", "91/60", "warning"), ("bp", "110/70", "warning"), ("bp", "111/70", "normal"),
    ("bp", "129/79", "normal"), ("bp", "130/79", "warning"), ("bp", "120/80", "warning"), ("bp", "180/120", "warning"),
    ("bp", "181/90", "critical"), ("bp", "150/121", "critical"),
])
def test_vital_ranges(key, value, status):
    [result] = agent.rate_vitals({key: value})
    assert result["status"] == status


def test_unreadable_vitals_are_left_out():
    assert agent.rate_vitals({"bp": "high", "hr": "fast", "temp": 98.6, "spo2": None}) == []


def test_symptoms_reads_json_inside_other_text():
    answer = {"emergency": "true", "emergency_reason": "x", "conditions": [{"condition": "Flu"}, "junk"]}
    result = agent.check_symptoms("fever", replies(f"Sure:\n```json\n{json.dumps(answer)}\n```"))
    assert result["emergency"] is True
    assert result["conditions"] == [{"condition": "Flu"}]


@pytest.mark.parametrize("tool", [agent.check_symptoms, agent.check_drug_interactions, agent.triage_patient])
def test_unreadable_answers_come_back_as_text(tool):
    assert tool("x", replies("I'm not sure.")) == "I'm not sure."
    assert tool("x", replies("")) == ""


def test_router_can_choose_several_tools():
    question = "I take warfarin and ibuprofen, heart rate 112"
    answer = {"tools": [{"tool": "check_drug_interactions", "input": "warfarin"},
                        {"tool": "assess_vitals", "input": {"hr": 112}}, {"tool": "made_up", "input": "x"}]}
    assert agent.choose_tools(question, replies(json.dumps(answer))) == [
        ("check_drug_interactions", question), ("assess_vitals", {"hr": 112})]


def test_router_fallbacks():
    assert agent.choose_tools("dizzy", replies("no idea")) == [("check_symptoms", "dizzy")]
    assert agent.choose_tools("dizzy", replies('{"tools": [{"tool": "assess_vitals", "input": {}}]}')) == [("check_symptoms", "dizzy")]
    assert agent.choose_tools("best pizza?", replies('{"tools": []}')) == []
    assert agent.choose_tools("dizzy", replies("")) is None


def test_symptom_list_leaves_out_reports_that_are_not_symptoms():
    not_symptoms = ["DRUG INEFFECTIVE", "OFF LABEL USE", "DEATH", "CONDITION AGGRAVATED", "PRODUCT DOSE OMISSION ISSUE",
                    "PRODUCT USE IN UNAPPROVED INDICATION", "INCORRECT DOSE ADMINISTERED",
                    "WRONG TECHNIQUE IN PRODUCT USAGE PROCESS", "PRODUCT USE ISSUE"]
    symptoms = ["NAUSEA", "PAIN IN EXTREMITY", "DRUG HYPERSENSITIVITY", "INJECTION SITE PAIN", "OVERDOSE", "FALL",
                "FEELING ABNORMAL", "BLOOD GLUCOSE INCREASED"]
    assert [term for term in not_symptoms + symptoms if is_symptom(term)] == symptoms
