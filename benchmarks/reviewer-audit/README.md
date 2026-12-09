# AI evaluation dataset audit

Can the inspector flag the right records *and explain why*? This example compares its actual review queue against a fixed answer key. It exercises the local Python audit and needs no API key.

## Observed result

| Measure | Expected | Observed | Missed | Unexpected |
| --- | ---: | ---: | ---: | ---: |
| Records queued for review | 11 | 11 | 0 | 0 |
| Records marked for exact prompt–response repeats | 9 | 9 | 0 | 0 |
| Records marked for conflicting valid ratings | 5 | 5 | 0 | 0 |
| Records marked for an out-of-range rating | 3 | 3 | 0 | 0 |

The 19 clean controls all stayed out of the queue. The three reason counts sum to 17 because some of the 11 queued records have more than one reason. The nine repeat flags span four distinct groups. The five conflict flags span two groups. These are outcomes on this fixture.

[Input CSV](benchmark.csv) · [Answer key with rationales](answer_key.csv) · [Recorded scorecard](scorecard.json) · [Inspector output](observed-report.json)

![Review queue from the synthetic benchmark](review-queue.png)

## Reproduce

From the repository root, use Python 3.11 or newer:

```sh
python3 benchmarks/reviewer-audit/run.py
```

The runner uses the same Python inspection, audit, and report-export functions as the app. It checks the actual flags against the separate answer key and exits with an error if the records or reasons differ. The run prints the output location for the review queue, native report, and scored comparison.

## How to read the benchmark

The fixture contains 30 synthetic evaluation records with ratings on an inclusive 1–5 scale. Each row has a stable ID. The synthetic fixture and separate answer key were prepared with AI assistance before running the inspector. The key gives the expected labels and a rationale for every ID. The inspector reads only the fixture. The scoring step compares its output to the key.

| Case | Expected behavior |
| --- | --- |
| E03 and E21 have the same prompt and answer, scored 4 and 2 | Queue both for an exact repeat and conflicting valid scores. |
| E02 and E08 ask the same question but give different answers | Leave both out of the queue. Repeating a question by itself is allowed. |
| E09 and E24 share a prompt and answer, scored 7 and 3 | Flag both for the repeat and E09 for its out-of-range score. Only one score is valid for a disagreement check. |
| E11 gives a wrong arithmetic answer and receives a 1 | Leave it out of the queue. A low score is valid, and factual correctness is outside this audit. |

We count a record once in the queue and once per applicable reason in the issue totals. For example, E03 counts as one queued record and two correct reasons if the inspector assigns both expected labels.

This is a deterministic regression benchmark for three explicit review rules. It uses synthetic records and measures agreement with a fixed answer key. Production accuracy, reviewer time savings, semantic duplicates, and the optional model-assisted scorer would each require separate evaluation.

Baseline inspector source: [569e08c](https://github.com/slekehs/Data-Quality-Inspector/tree/569e08cb12f68d9f54d2c48da83e5b7d31fd1162).
