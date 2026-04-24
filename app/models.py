from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator


class Study(BaseModel):
    study_id: str
    study_description: str
    study_date: date

    @field_validator("study_description")
    @classmethod
    def normalize_description(cls, value: str) -> str:
        return value.strip()


class Case(BaseModel):
    case_id: str
    patient_id: str
    patient_name: str
    current_study: Study
    prior_studies: list[Study] = Field(default_factory=list)


class PredictRequest(BaseModel):
    challenge_id: str
    schema_version: int
    generated_at: datetime | None = None
    cases: list[Case] = Field(default_factory=list)

    model_config = {
        "extra": "ignore",
    }


class Prediction(BaseModel):
    case_id: str
    study_id: str
    predicted_is_relevant: bool


class PredictResponse(BaseModel):
    predictions: list[Prediction]
