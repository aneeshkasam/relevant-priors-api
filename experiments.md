# Experiments

## Baseline

I started with a deterministic heuristic model instead of an external LLM or paid API. The challenge emphasizes latency, batching, and reliability, so a local rules engine gives predictable runtime and avoids timeout risk on the hidden split.

The baseline uses:

- Exact study description matches
- Same modality matches
- Same anatomic region matches
- Cross-modality rules for clinically common pairs like brain MRI and head CT
- Recency weighting based on study age
- Keyword overlap and simple similarity scoring

Initial public-split result:

- Accuracy: `0.8177` (`22,579 / 27,614`)

After tuning the parser and decision rules:

- Accuracy: `0.8849` (`24,435 / 27,614`)

## What worked

- Pure local inference is extremely fast and easy to batch for large requests.
- Returning one prediction for every prior study is straightforward with a deterministic loop over all priors.
- Logging request IDs, case counts, and prior counts makes evaluator debugging much easier.
- The rules are interpretable, so false positives and false negatives can be inspected quickly.
- Better modality normalization for mammography terms like `MAM`, `MAMMO`, and `TOMO` improved recall substantially.
- Laterality-aware scoring helped suppress incorrect matches such as right-vs-left comparisons.
- Penalizing same-modality but different-anatomy comparisons reduced false positives for unrelated CT and X-ray exams.

## What did not work as well

- Heuristics are brittle when study descriptions are abbreviated in inconsistent ways.
- A rules-based system cannot learn nuanced relationships from data without manual tuning.
- The baseline likely underperforms on edge cases where relevant priors differ by modality or wording but are still clinically useful.

## Next improvements

- Build a labeled offline experiment notebook to tune thresholds and feature weights against the public split.
- Normalize abbreviations more aggressively using a radiology-specific synonym dictionary.
- Train a lightweight pairwise classifier using engineered features from current/prior study pairs.
- Add a learned reranker on top of the heuristic baseline.
- Cache normalized study parsing results and pairwise scores for repeated requests.
- Add containerization and CI checks for easier deployment and regression testing.
