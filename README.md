# Relevant Priors API

HTTP API for the "relevant priors" build challenge. The service accepts one or more cases, each with a current study and a list of prior studies, and returns a relevance prediction for every prior study.

## What is included

- FastAPI app with `POST /predict`
- Deterministic heuristic relevance engine
- Structured request logging for evaluator debugging
- Local evaluation script for the public labeled JSON
- `experiments.md` write-up starter

## Project layout

```text
app/
  main.py
  models.py
  relevance.py
scripts/
  evaluate.py
```

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

The prediction endpoint will be available at:

```text
http://localhost:8000/predict
```

## Request example

```bash
curl -X POST http://localhost:8000/predict \
  -H "Content-Type: application/json" \
  -d '{
    "challenge_id": "relevant-priors-v1",
    "schema_version": 1,
    "generated_at": "2026-04-16T12:00:00.000Z",
    "cases": [
      {
        "case_id": "1001016",
        "patient_id": "606707",
        "patient_name": "Andrews, Micheal",
        "current_study": {
          "study_id": "3100042",
          "study_description": "MRI BRAIN STROKE LIMITED WITHOUT CONTRAST",
          "study_date": "2026-03-08"
        },
        "prior_studies": [
          {
            "study_id": "2453245",
            "study_description": "MRI BRAIN STROKE LIMITED WITHOUT CONTRAST",
            "study_date": "2020-03-08"
          },
          {
            "study_id": "992654",
            "study_description": "CT HEAD WITHOUT CNTRST",
            "study_date": "2021-03-08"
          }
        ]
      }
    ]
  }'
```

## Local evaluation

Place the downloaded public evaluation JSON at:

```text
./public_eval.json
```

Then run:

```bash
python3 scripts/evaluate.py --input public_eval.json --output public_eval_predictions.json
```

If the file includes labels using `is_relevant`, `label`, or `ground_truth`, the script will also compute accuracy.

## Heuristic approach

The baseline tries to mimic common radiology prior-selection intuition:

- Strongly favor exact or near-exact study matches
- Favor same modality and same body region
- Boost neurologic and stroke-related cross-modality comparisons like `MRI BRAIN` vs `CT HEAD`
- Reward recency, especially within 2 years
- Slightly prefer studies containing contrast relationship hints, follow-up language, or angiographic similarity

This is intentionally fast, transparent, and cheap to host. It is a solid baseline and a clean foundation for later improvements.

## Deployment options

This app can be deployed to any service that supports ASGI apps, including:

- Render
- Railway
- Fly.io
- AWS ECS or App Runner
- Google Cloud Run

Use a start command similar to:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

### Render quick deploy

This repository includes [render.yaml](/Users/aneeshkasam/Documents/Coalition_Technologies_Skills_Test/relevant-priors-api/render.yaml), so you can deploy it on Render with minimal setup.

According to Render's FastAPI deployment docs, a Python web service can be created with a build command of `pip install -r requirements.txt` and a start command of `uvicorn ... --port $PORT`. This repo is already configured for that pattern.

Steps:

1. Push this folder to a GitHub repo.
2. In Render, create a new Blueprint or Web Service from that repo.
3. Let Render use the repo's `render.yaml`, or enter the same build/start commands manually.
4. Once deployed, use the public URL plus `/predict` for the challenge submission.

Example endpoint:

```text
https://your-service-name.onrender.com/predict
```
