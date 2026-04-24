from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from functools import lru_cache
import re

from app.models import Prediction, Study


MODALITY_KEYWORDS = {
    "MRI": {"MRI", "MR", "MRA", "MRV"},
    "CT": {"CT", "CTA", "CTV"},
    "XR": {"XR", "X-RAY", "RAD"},
    "US": {"US", "ULTRASOUND", "SONO"},
    "NM": {"NM", "PET", "SPECT", "NUC", "NUCLEAR"},
    "MAMMO": {"MAM", "MAMMO", "MAMMOGRAM", "MAMMOGRAPHY", "TOMO"},
}

REGION_KEYWORDS = {
    "BRAIN": {"BRAIN", "HEAD", "STROKE", "NEURO", "SKULL"},
    "CHEST": {"CHEST", "LUNG", "THORAX"},
    "ABDOMEN": {"ABDOMEN", "ABD", "LIVER", "PANCREAS", "GI"},
    "PELVIS": {"PELVIS", "PELVIC"},
    "SPINE": {"SPINE", "CERVICAL", "THORACIC", "LUMBAR"},
    "EXTREMITY": {"SHOULDER", "ELBOW", "WRIST", "HAND", "HIP", "KNEE", "ANKLE", "FOOT"},
    "BREAST": {"BREAST", "MAM", "MAMMO", "MAMMOGRAM", "MAMMOGRAPHY", "TOMO"},
}

CONTRAST_KEYWORDS = {"CONTRAST", "W", "WO", "WITHOUT", "WITH"}
FOLLOW_UP_KEYWORDS = {"FOLLOW", "F/U", "COMPARE", "STROKE", "ANGIO", "SCREENING"}
STOPWORDS = {
    "AND",
    "OF",
    "THE",
    "WITH",
    "WITHOUT",
    "WO",
    "W",
    "CNTRST",
    "CONTRAST",
    "LIMITED",
    "EXAM",
}


@dataclass(frozen=True)
class ParsedStudy:
    normalized: str
    tokens: frozenset[str]
    modality: str | None
    region: str | None
    regions: frozenset[str]
    laterality: str | None
    has_contrast_hint: bool


def _tokenize(text: str) -> list[str]:
    cleaned = re.sub(r"[^A-Z0-9]+", " ", text.upper())
    return [token for token in cleaned.split() if token]


def _detect_laterality(token_set: frozenset[str]) -> str | None:
    if token_set & {"BILAT", "BILATERAL", "BI"}:
        return "BILATERAL"
    if token_set & {"RIGHT", "RT", "R"}:
        return "RIGHT"
    if token_set & {"LEFT", "LT", "L"}:
        return "LEFT"
    return None


@lru_cache(maxsize=4096)
def parse_study_description(description: str) -> ParsedStudy:
    tokens = _tokenize(description)
    token_set = frozenset(tokens)

    modality = None
    for modality_name, keywords in MODALITY_KEYWORDS.items():
        if token_set & keywords:
            modality = modality_name
            break

    matched_regions = []
    for region_name, keywords in REGION_KEYWORDS.items():
        if token_set & keywords:
            matched_regions.append(region_name)

    region = matched_regions[0] if matched_regions else None

    has_contrast_hint = bool(token_set & CONTRAST_KEYWORDS)
    normalized = " ".join(tokens)
    laterality = _detect_laterality(token_set)
    return ParsedStudy(
        normalized=normalized,
        tokens=token_set,
        modality=modality,
        region=region,
        regions=frozenset(matched_regions),
        laterality=laterality,
        has_contrast_hint=has_contrast_hint,
    )


def months_between(older: date, newer: date) -> float:
    return abs((newer - older).days) / 30.4375


def token_overlap_score(current: ParsedStudy, prior: ParsedStudy) -> float:
    current_tokens = current.tokens - STOPWORDS
    prior_tokens = prior.tokens - STOPWORDS
    if not current_tokens or not prior_tokens:
        return 0.0

    intersection = len(current_tokens & prior_tokens)
    union = len(current_tokens | prior_tokens)
    return intersection / union if union else 0.0


def clinical_pair_bonus(current: ParsedStudy, prior: ParsedStudy) -> float:
    if current.region == "BRAIN" and prior.region == "BRAIN":
        if {current.modality, prior.modality} == {"MRI", "CT"}:
            return 0.25
        return 0.15

    if "BREAST" in current.regions and "BREAST" in prior.regions:
        if current.modality == prior.modality:
            return 0.4
        if {current.modality, prior.modality} <= {"MAMMO", "US", "MRI"}:
            return 0.3

    if current.modality == prior.modality and current.region == prior.region and current.region is not None:
        return 0.25

    return 0.0


def recency_score(current_date: date, prior_date: date) -> float:
    months = months_between(prior_date, current_date)
    if months <= 6:
        return 0.35
    if months <= 24:
        return 0.25
    if months <= 60:
        return 0.1
    if months <= 120:
        return 0.0
    return -0.1


def score_pair(current_study: Study, prior_study: Study) -> float:
    current = parse_study_description(current_study.study_description)
    prior = parse_study_description(prior_study.study_description)

    score = 0.0

    if current.normalized == prior.normalized:
        score += 1.0

    if current.modality and current.modality == prior.modality:
        score += 0.35

    if current.region and current.region == prior.region:
        score += 0.35
    elif current.regions and prior.regions:
        if current.regions & prior.regions:
            score += 0.2
        else:
            score -= 0.35

    overlap = token_overlap_score(current, prior)
    score += overlap * 0.6

    score += clinical_pair_bonus(current, prior)
    score += recency_score(current_study.study_date, prior_study.study_date)

    if current.has_contrast_hint == prior.has_contrast_hint:
        score += 0.05

    if current.tokens & FOLLOW_UP_KEYWORDS and prior.region == current.region:
        score += 0.05

    if current.laterality and prior.laterality:
        if current.laterality == prior.laterality:
            score += 0.12
        elif "BILATERAL" in {current.laterality, prior.laterality}:
            score += 0.04
        else:
            score -= 0.35

    if current.modality == prior.modality and current.region != prior.region:
        score -= 0.1

    if current.modality == "XR" and prior.modality == "XR" and current.region == prior.region == "CHEST":
        months_apart = months_between(prior_study.study_date, current_study.study_date)
        if months_apart > 24:
            score -= 0.25
        if months_apart > 60:
            score -= 0.15

    if current_study.study_id == prior_study.study_id:
        score -= 0.5

    return score


def is_relevant(current_study: Study, prior_study: Study) -> bool:
    score = score_pair(current_study, prior_study)
    return score >= 0.75


def predict_case(case_id: str, current_study: Study, prior_studies: list[Study]) -> list[Prediction]:
    predictions: list[Prediction] = []
    for prior in prior_studies:
        predictions.append(
            Prediction(
                case_id=case_id,
                study_id=prior.study_id,
                predicted_is_relevant=is_relevant(current_study, prior),
            )
        )
    return predictions
