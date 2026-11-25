import math
import re
from collections.abc import Iterable, Sequence
from difflib import SequenceMatcher


def _tokens(text: str) -> set[str]:
    return {
        token.lower()
        for token in re.findall(r"[\wáéíóúüñ]+", str(text or "").lower(), re.UNICODE)
        if len(token) > 2
    }


def dcg(relevance_grades: Sequence[float]) -> float:
    return sum(
        (2 ** float(grade) - 1) / math.log2(rank + 2)
        for rank, grade in enumerate(relevance_grades)
    )


def precision_at_k(relevant_ids: set, retrieved_ids: Sequence, k: int) -> float:
    top = list(retrieved_ids[: max(1, k)])
    if not top:
        return 0.0
    return sum(item in relevant_ids for item in top) / k


def recall_at_k(relevant_ids: set, retrieved_ids: Sequence, k: int) -> float:
    if not relevant_ids:
        return 0.0
    top = set(retrieved_ids[: max(1, k)])
    return len(top & relevant_ids) / len(relevant_ids)


def reciprocal_rank(relevant_ids: set, retrieved_ids: Sequence) -> float:
    for rank, item in enumerate(retrieved_ids, start=1):
        if item in relevant_ids:
            return 1.0 / rank
    return 0.0


def mean_reciprocal_rank(relevant_ids: set, rankings: Iterable[Sequence]) -> float:
    rankings_list = list(rankings)
    if not rankings_list:
        return 0.0
    return sum(reciprocal_rank(relevant_ids, ranking) for ranking in rankings_list) / len(rankings_list)


def ndcg_at_k(relevance_grades: dict, retrieved_ids: Sequence, k: int) -> float:
    grades = [float(relevance_grades.get(item, 0.0)) for item in retrieved_ids[:k]]
    ideal = sorted(relevance_grades.values(), reverse=True)[:k]
    if not ideal:
        return 0.0
    denominator = dcg(ideal)
    if denominator == 0:
        return 0.0
    return dcg(grades) / denominator


def context_relevance(query: str, context: str) -> float:
    query_tokens = _tokens(query)
    context_tokens = _tokens(context)
    if not query_tokens or not context_tokens:
        return 0.0
    overlap = len(query_tokens & context_tokens) / len(query_tokens)
    phrase = SequenceMatcher(None, str(query).lower(), str(context).lower()).ratio()
    return round(min(1.0, (overlap * 0.75) + (phrase * 0.25)), 6)


def fidelity(answer: str, context: str) -> float:
    answer_tokens = _tokens(answer)
    context_tokens = _tokens(context)
    if not answer_tokens:
        return 0.0
    if not context_tokens:
        return 0.0
    supported = len(answer_tokens & context_tokens) / len(answer_tokens)
    return round(supported, 6)


def answer_relevance(answer: str, query: str) -> float:
    answer_tokens = _tokens(answer)
    query_tokens = _tokens(query)
    if not answer_tokens or not query_tokens:
        return 0.0
    overlap = len(answer_tokens & query_tokens) / len(query_tokens)
    similarity = SequenceMatcher(None, str(answer).lower(), str(query).lower()).ratio()
    return round(min(1.0, (overlap * 0.75) + (similarity * 0.25)), 6)


def coverage(answer: str, expected_terms: Sequence[str] | None) -> float:
    terms = [str(term).lower() for term in (expected_terms or [])]
    if not terms:
        return 1.0 if answer.strip() else 0.0
    answer_lower = str(answer or "").lower()
    covered = sum(term in answer_lower for term in terms)
    return round(covered / len(terms), 6)


def classify_fidelity(fidelity_score: float, answer_relevance_score: float) -> str:
    if fidelity_score >= 0.45 and answer_relevance_score >= 0.35:
        return "supported"
    if fidelity_score >= 0.25:
        return "partially_supported"
    return "not_supported_or_missing_evidence"


def evaluate_answer_quality(
    answer: str,
    context: str,
    query: str,
    expected_terms: Sequence[str] | None = None,
) -> dict:
    fidelity_score = fidelity(answer, context)
    relevance_score = answer_relevance(answer, query)
    context_score = context_relevance(query, context)
    coverage_score = coverage(answer, expected_terms)
    classification = classify_fidelity(fidelity_score, relevance_score)
    return {
        "fidelity": fidelity_score,
        "answer_relevance": relevance_score,
        "context_relevance": context_score,
        "coverage": coverage_score,
        "classification": classification,
    }


NEGATIVE_CONTRADICTION_MARKERS = (
    " no ", " nunca ", " ninguna ", " ningún ", " sin ", " falso ", " incorrecto ",
)


def evaluate_claim_support(claim: str, evidence_items: Sequence[str]) -> dict:
    claim_text = str(claim or "").strip()
    evidence_text = " ".join(str(item or "") for item in evidence_items if str(item or "").strip())
    if not claim_text:
        return {"classification": "NOT_MENTIONED", "supported_ratio": 0.0, "unsupported_tokens": []}

    claim_tokens = _tokens(claim_text)
    evidence_tokens = _tokens(evidence_text)
    if not evidence_tokens:
        return {"classification": "NOT_MENTIONED", "supported_ratio": 0.0, "unsupported_tokens": sorted(claim_tokens)}

    supported = claim_tokens & evidence_tokens
    unsupported = claim_tokens - evidence_tokens
    ratio = len(supported) / max(len(claim_tokens), 1)
    negative_claim = any(marker in f" {claim_text.lower()} " for marker in NEGATIVE_CONTRADICTION_MARKERS)

    if negative_claim:
        classification = "CONTRADICTORY"
    elif ratio >= 0.45:
        classification = "SUPPORTED"
    else:
        classification = "NOT_MENTIONED"

    return {
        "classification": classification,
        "supported_ratio": round(ratio, 6),
        "unsupported_tokens": sorted(unsupported),
    }


def is_evasive_answer(answer: str) -> bool:
    text = str(answer or "").lower()
    evasive_markers = (
        "depende del contexto",
        "necesito más información",
        "no tengo suficiente información",
        "no puedo responder",
        "no estoy seguro",
    )
    return any(marker in text for marker in evasive_markers)


def evaluate_consistency(responses: Sequence[str]) -> dict:
    normalized = [str(response or "").strip().lower() for response in responses if str(response or "").strip()]
    if not normalized:
        return {"consistency": 0.0, "error_category": "major_variation", "pair_count": 0}
    if len(normalized) == 1:
        return {"consistency": 1.0, "error_category": "none", "pair_count": 0}

    similarities = []
    for index, first in enumerate(normalized):
        for second in normalized[index + 1:]:
            similarities.append(SequenceMatcher(None, first, second).ratio())

    consistency_score = sum(similarities) / len(similarities)
    if consistency_score >= 0.95:
        error_category = "none"
    elif consistency_score >= 0.75:
        error_category = "minor_variation"
    else:
        error_category = "major_variation"

    return {
        "consistency": round(consistency_score, 6),
        "error_category": error_category,
        "pair_count": len(similarities),
    }
