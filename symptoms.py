"""Decides which OpenFDA report terms belong in the symptom list."""
import re

# OpenFDA counts everything reported about a drug, including how it was used and the outcome.
NOT_SYMPTOMS = re.compile(
    r"\b(death|off label|product|dose|dosage|ineffective|technique|medication error|therapy|treatment|no adverse event|"
    r"condition aggravated|disease progression|drug (interaction|exposure|abuse|dependence))\b", re.IGNORECASE)

def is_symptom(term):
    return not NOT_SYMPTOMS.search(term)
