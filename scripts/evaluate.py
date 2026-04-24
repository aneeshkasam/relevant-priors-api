from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.models import PredictRequest
from app.relevance import predict_case


LABEL_KEYS = ("is_relevant", "label", "ground_truth", "expected_is_relevant")


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def extract_label(prior: dict) -> bool | None:
    for key in LABEL_KEYS:
        if key in prior:
            return bool(prior[key])
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate local predictions on the public JSON split.")
    parser.add_argument("--input", required=True, help="Path to public evaluation JSON")
    parser.add_argument(
        "--output",
        default="predictions.json",
        help="Where to write API-style predictions",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)

    raw_payload = load_json(input_path)
    payload = PredictRequest.model_validate(raw_payload)

    predictions = []
    truth_map: dict[tuple[str, str], bool] = {}

    for truth_row in raw_payload.get("truth", []):
        case_id = str(truth_row.get("case_id", ""))
        study_id = str(truth_row.get("study_id", ""))
        if not case_id or not study_id:
            continue
        if "is_relevant_to_current" in truth_row:
            truth_map[(case_id, study_id)] = bool(truth_row["is_relevant_to_current"])

    for raw_case, case in zip(raw_payload["cases"], payload.cases):
        for raw_prior in raw_case.get("prior_studies", []):
            label = extract_label(raw_prior)
            if label is not None:
                truth_map[(case.case_id, str(raw_prior["study_id"]))] = label

        predictions.extend(
            predict_case(
                case_id=case.case_id,
                current_study=case.current_study,
                prior_studies=case.prior_studies,
            )
        )

    serialized = {"predictions": [prediction.model_dump() for prediction in predictions]}
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(serialized, handle, indent=2)

    print(f"Wrote {len(predictions)} predictions to {output_path}")

    if truth_map:
        correct = 0
        incorrect = 0
        for prediction in predictions:
            key = (prediction.case_id, prediction.study_id)
            if key not in truth_map:
                continue
            if prediction.predicted_is_relevant == truth_map[key]:
                correct += 1
            else:
                incorrect += 1

        denominator = correct + incorrect
        accuracy = (correct / denominator) if denominator else 0.0
        print(f"Accuracy: {accuracy:.4f} ({correct} correct / {denominator} labeled)")
    else:
        print("No labels found in input JSON, so accuracy was not computed.")


if __name__ == "__main__":
    main()
