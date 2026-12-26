# How accurate is Full Triage?

45 example cases with a known right answer, run through the live app on 2026-12-26 (gpt-oss-120b, one run).

**No clinician has reviewed these cases for this project yet.** The right answers come from published research, described below.

## Results

| Right level of care | Cases | App was right |
|---|---|---|
| Emergency | 15 | 14 |
| See a doctor | 15 | 14 |
| Self-care at home | 15 | 2 |
| **All** | **45** | **30 (67%)** |

- **It rarely sends people too low.** One case was: number 11, a 65-year-old with a cough and a 101°F fever, which the study counts as an emergency. The app said to see a GP urgently.
- **It is too cautious with minor problems.** 13 of the 15 self-care cases, such as a two-day cold, were told to see a GP or use telehealth. One doctor case was sent to the ER.
- **The fixed emergency warning is only a backstop.** Its word list caught 5 of the 15 emergencies. The AI sent 9 of the other 10 to the ER. The warning also appeared for 2 of the 30 other cases. In one of them (number 37) it listed trouble breathing although the case says there is none.

In the study that wrote these versions of the cases, members of the public were right 61% of the time and symptom checker apps 58%. The comparison is rough: those apps were tested in 2015 with shorter versions of the cases.

## Where the cases come from

- The cases and right answers were chosen by Semigran and others from medical teaching material: [Evaluation of symptom checkers for self diagnosis and triage](https://doi.org/10.1136/bmj.h3480), BMJ 2015.
- The plain-English wording and the public's scores are from Schmieding and others: [Benchmarking Triage Capability of Symptom Checkers Against That of Medical Laypersons](https://doi.org/10.2196/24475), Journal of Medical Internet Research 2021, Multimedia Appendix 1, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Only quotation marks and final punctuation were changed.

## How answers are scored

The app's care setting is compared with the right one: ER is emergency, GP or telehealth is doctor, home care is self-care. If the app names several, the most urgent counts. These rules were set before the run.

## Limits

- The cases have been public since 2015, so the AI may have seen them in training. Real use could be less accurate.
- 45 cases is a small set. It has no mental health cases, and the levels reflect care in the US.
- The papers don't say who set each case's right level, and some are debatable. That is what a clinician's review should check.
- Only Full Triage was measured, not the other tabs.

## Reviewing the cases

A clinician can open `cases.csv` in Excel, correct `expected` where they disagree, set `clinician_reviewed` to `yes` and add `clinician_notes`. Then run the scores again.

## Running it again

```bash
AI_API_KEY="your-key" python evaluation/measure.py   # 45 AI requests; delete results.csv first for a new run
python evaluation/measure.py --score                 # scores of the saved answers, no AI
```

The saved answers were collected from the live app's Full Triage tab, which sends the same prompt with the same settings as this script.
