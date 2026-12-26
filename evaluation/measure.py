"""Measure Full Triage against the example cases in cases.csv.

    AI_API_KEY=... python evaluation/measure.py     ask the AI about each case, then print the scores
    python evaluation/measure.py --score            print the scores of the saved answers only

Answers are saved in results.csv as they come in. A stopped run carries on where it left off;
delete results.csv to start a new one. A full run is 45 AI requests.
"""
import csv
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
import agent

LEVELS = ["self-care", "doctor", "emergency"]  # least to most urgent
FIELDS = ["id", "urgency", "care_setting", "warning"]
SECONDS_BETWEEN_REQUESTS = 8  # Groq's free plan allows about 10 requests and 8,000 tokens a minute


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def level_of(care_setting):
    """Turn the app's care setting into a level. If it names several, the most urgent counts."""
    text = care_setting.lower()
    if re.search(r"\b(er|ed|emergency)\b", text):
        return "emergency"
    if re.search(r"\b(gp|telehealth)\b", text):
        return "doctor"
    if re.search(r"\bhome\b", text):
        return "self-care"
    return None


def score(cases, results):
    """Compare the answers with the expected levels. An unreadable answer counts as wrong."""
    answers = {row["id"]: row for row in results}
    rows = []
    for case in cases:
        answer = answers.get(case["id"])
        if not answer:
            continue
        got = level_of(answer["care_setting"])
        gap = LEVELS.index(got) - LEVELS.index(case["expected"]) if got else None
        rows.append({"id": case["id"], "expected": case["expected"], "got": got, "gap": gap, "warning": answer["warning"]})
    return rows


def report(rows):
    def count(items, test):
        return f"{sum(map(test, items))} of {len(items)}"

    lines = ["Correct level of care: " + count(rows, lambda r: r["gap"] == 0)]
    for level in reversed(LEVELS):
        lines.append(f"  {level}: " + count([r for r in rows if r["expected"] == level], lambda r: r["gap"] == 0))
    lines.append("Too cautious (sent higher than needed): " + count(rows, lambda r: (r["gap"] or 0) > 0))
    lines.append("Not cautious enough (sent lower than needed): " + count(rows, lambda r: (r["gap"] or 0) < 0))
    lines.append("Unreadable answers: " + count(rows, lambda r: r["gap"] is None))
    emergencies = [r for r in rows if r["expected"] == "emergency"]
    others = [r for r in rows if r["expected"] != "emergency"]
    lines.append("Emergencies that got the fixed warning: " + count(emergencies, lambda r: bool(r["warning"])))
    lines.append("Emergencies that got neither the warning nor ER advice: "
                 + count(emergencies, lambda r: not r["warning"] and r["got"] != "emergency"))
    lines.append("Other cases that got the fixed warning: " + count(others, lambda r: bool(r["warning"])))
    lines += [f"  Case {r['id']}: expected {r['expected']}, got {r['got']}" for r in rows if r["gap"] != 0]
    return "\n".join(lines)


def run(cases, path):
    import openai

    client = openai.OpenAI(api_key=os.environ["AI_API_KEY"], timeout=120,
                           base_url=os.environ.get("AI_BASE_URL", "https://api.groq.com/openai/v1"))
    model = os.environ.get("AI_MODEL", "openai/gpt-oss-120b")

    def ask(prompt):  # same settings as ask_model in app.py
        response = client.chat.completions.create(model=model, temperature=0, messages=[{"role": "user", "content": prompt}])
        return response.choices[0].message.content or ""

    done = {row["id"] for row in read_csv(path)} if path.exists() else set()
    with open(path, "a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n")
        if not done:
            writer.writeheader()
        for case in cases:
            if case["id"] in done:
                continue
            answer = agent.triage_patient(case["case"], ask)
            if not isinstance(answer, dict):
                answer = {"urgency": "", "care_setting": ""}
            writer.writerow({"id": case["id"], "urgency": answer.get("urgency"), "care_setting": answer.get("care_setting"),
                             "warning": ", ".join(agent.find_emergency_signs(case["case"]))})
            file.flush()
            print(f"Case {case['id']} done")
            time.sleep(SECONDS_BETWEEN_REQUESTS)


if __name__ == "__main__":
    all_cases, results_path = read_csv(HERE / "cases.csv"), HERE / "results.csv"
    if "--score" not in sys.argv:
        run(all_cases, results_path)
    print(report(score(all_cases, read_csv(results_path))))
