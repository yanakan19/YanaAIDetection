# YanaAIDetection — Calibration Report

Deterministic, offline calibration of the 3-stage pipeline against the labeled
corpus in `calibration/corpus/` (40 samples). Regenerate with
`python3 calibration/calibrate.py`.

## Corpus

- Total samples: 40 (human=20, ai=20)
- Hard cases: 8 (technical / ESL / short human notes, and subtle AI)

## Decision rule

Predict **ai** when `human_confidence_pct < threshold`, else **human**
(positive class = ai). Metrics: precision/recall/F1 for the ai class, plus
overall accuracy.

## Chosen configuration

- Stage weights written to `ai_detector/weights.json`: `{stage1=0.588, stage2=0.294, stage3=0.118}`
- Best decision threshold (human_confidence_pct): **87**
- Tuned weights beat the 25/30/45 defaults? **yes**
- Default weights best F1=0.919 (thr=78); chosen best F1=0.950 (thr=87)

## Metrics at the chosen operating point

| precision | recall | F1 | accuracy |
|-----------|--------|----|----------|
| 0.950 | 0.950 | 0.950 | 0.950 |

### Confusion matrix (positive = ai)

|                 | actual ai | actual human |
|-----------------|-----------|--------------|
| predicted ai    | 19 (TP)     | 1 (FP)        |
| predicted human | 1 (FN)     | 19 (TN)        |

## Threshold sweep (chosen weights)

| threshold | precision | recall | F1 | accuracy |
|-----------|-----------|--------|----|----------|
| 55 | 1.000 | 0.550 | 0.710 | 0.775 |
| 60 | 1.000 | 0.650 | 0.788 | 0.825 |
| 65 | 1.000 | 0.800 | 0.889 | 0.900 |
| 70 | 1.000 | 0.850 | 0.919 | 0.925 |
| 75 | 1.000 | 0.850 | 0.919 | 0.925 |
| 80 | 1.000 | 0.850 | 0.919 | 0.925 |
| 85 | 1.000 | 0.900 | 0.947 | 0.950 |
| 90 | 0.870 | 1.000 | 0.930 | 0.925 |
| 87 | 0.950 | 0.950 | 0.950 | 0.950 |  <- chosen

## Per-hard-case results

Hard cases stress the detector against over-flagging (human technical/ESL/short
prose) and under-flagging (subtle AI). `correct` uses the chosen threshold.

| file | label | human_pct | predicted | correct |
|------|-------|-----------|-----------|---------|
| ai_subtle_coffee.txt | ai | 86 | ai | yes |
| ai_subtle_gardening.txt | ai | 88 | human | NO |
| human_hard_bugreport.txt | human | 87 | human | yes |
| human_hard_commitlog.txt | human | 94 | human | yes |
| human_hard_dbnotes.txt | human | 93 | human | yes |
| human_hard_esl.txt | human | 97 | human | yes |
| human_hard_recipe.txt | human | 94 | human | yes |
| human_hard_shortnote.txt | human | 97 | human | yes |

## Full per-sample table

| file | label | s1 | s2 | s3 | human_pct | predicted |
|------|-------|----|----|----|-----------|-----------|
| ai_ai_ethics.txt | ai | 80 | 20 | 23 | 44 | ai |
| ai_climate_tech.txt | ai | 49 | 20 | 22 | 63 | ai |
| ai_creativity.txt | ai | 50 | 20 | 14 | 63 | ai |
| ai_education.txt | ai | 82 | 20 | 18 | 44 | ai |
| ai_finance.txt | ai | 61 | 20 | 20 | 56 | ai |
| ai_generic_advice.txt | ai | 16 | 20 | 9 | 84 | ai |
| ai_healthcare.txt | ai | 61 | 20 | 18 | 56 | ai |
| ai_history.txt | ai | 100 | 20 | 18 | 33 | ai |
| ai_innovation.txt | ai | 77 | 30 | 24 | 43 | ai |
| ai_leadership.txt | ai | 50 | 20 | 19 | 62 | ai |
| ai_marketing.txt | ai | 100 | 30 | 24 | 30 | ai |
| ai_productivity.txt | ai | 44 | 20 | 17 | 66 | ai |
| ai_remote_work.txt | ai | 68 | 20 | 17 | 52 | ai |
| ai_subtle_coffee.txt | ai | 3 | 40 | 0 | 86 | ai |
| ai_subtle_gardening.txt | ai | 0 | 40 | 6 | 88 | human |
| ai_sustainability.txt | ai | 84 | 20 | 21 | 42 | ai |
| ai_technology.txt | ai | 100 | 30 | 30 | 29 | ai |
| ai_travel.txt | ai | 85 | 20 | 15 | 42 | ai |
| ai_wellness.txt | ai | 99 | 30 | 23 | 30 | ai |
| ai_workplace.txt | ai | 78 | 20 | 28 | 45 | ai |
| human_diary.txt | human | 0 | 30 | 2 | 91 | human |
| human_email_friend.txt | human | 0 | 10 | 3 | 97 | human |
| human_hard_bugreport.txt | human | 0 | 40 | 13 | 87 | human |
| human_hard_commitlog.txt | human | 0 | 20 | 0 | 94 | human |
| human_hard_dbnotes.txt | human | 0 | 20 | 8 | 93 | human |
| human_hard_esl.txt | human | 0 | 10 | 3 | 97 | human |
| human_hard_recipe.txt | human | 0 | 20 | 4 | 94 | human |
| human_hard_shortnote.txt | human | 0 | 10 | 0 | 97 | human |
| human_note_bike.txt | human | 0 | 10 | 6 | 96 | human |
| human_pd_austen.txt | human | 0 | 20 | 14 | 92 | human |
| human_pd_bronte.txt | human | 0 | 40 | 11 | 87 | human |
| human_pd_dickens.txt | human | 0 | 40 | 23 | 86 | ai |
| human_pd_douglass.txt | human | 0 | 20 | 4 | 94 | human |
| human_pd_doyle.txt | human | 0 | 20 | 7 | 93 | human |
| human_pd_lincoln.txt | human | 0 | 20 | 9 | 93 | human |
| human_pd_melville.txt | human | 0 | 10 | 7 | 96 | human |
| human_pd_shelley.txt | human | 0 | 30 | 11 | 90 | human |
| human_pd_thoreau.txt | human | 0 | 20 | 4 | 94 | human |
| human_pd_twain.txt | human | 0 | 10 | 5 | 96 | human |
| human_reddit_rant.txt | human | 0 | 20 | 3 | 94 | human |

## Caveats

- The grid search fits weights and threshold on this ~40-sample corpus with no
  held-out split, so the reported F1/accuracy are in-sample and optimistic. The
  chosen config is only written when it strictly beats the shipped 25/30/45
  defaults, and the bands are left at their defaults, to limit overfitting.
- This calibrates the human-vs-AI *decision*, not proof of authorship. The
  detector remains an estimate; treat borderline `human_pct` values as review flags.
- Re-run after any change to the corpus or the `ai_detector` stages, since the
  per-stage scores (and therefore the best weights) can shift.

