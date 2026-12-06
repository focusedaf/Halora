
from __future__ import annotations

import json
import logging
import re
from typing import Any, Callable

from google import genai
from google.genai import types

from app.core.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()

# Gemini is used for paraphrasing and evaluating consistency.
# It is NOT automatically treated as the model being evaluated.
client = genai.Client(api_key=settings.gemini_api_key)

EVALUATION_MODEL = settings.gemini_model

PARAPHRASE_COUNT = 2


def _parse_json(text: str) -> dict[str, Any]:
    """Safely extract JSON from an LLM response."""

    text = text.strip()

    text = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        text,
        flags=re.IGNORECASE
    )

    try:
        result = json.loads(text)

        if not isinstance(result, dict):
            raise ValueError("Expected JSON object")

        return result

    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError("Invalid JSON returned by evaluator") from exc


def generate_paraphrases(query: str) -> list[str]:
    """
    Generate semantically equivalent versions of a query.
    """

    prompt = f"""
You are a query paraphrasing component for a hallucination
detection framework.

Generate exactly {PARAPHRASE_COUNT} alternative phrasings
of the user's query.

Rules:
1. Preserve the original meaning.
2. Do not introduce new facts.
3. Do not change names, dates, quantities or entities.
4. Do not answer the question.
5. Avoid changing the expected answer.
6. Return only valid JSON.

User query:
{query}

Required JSON:
{{
    "paraphrases": [
        "Alternative query 1",
        "Alternative query 2"
    ]
}}
"""

    response = client.models.generate_content(
        model=EVALUATION_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.2,
            response_mime_type="application/json"
        )
    )

    data = _parse_json(response.text or "")

    paraphrases = data.get("paraphrases", [])

    if not isinstance(paraphrases, list):
        raise ValueError("Invalid paraphrase response")

    cleaned = []

    for item in paraphrases:
        if isinstance(item, str):
            item = item.strip()

            if item and item.lower() != query.lower():
                cleaned.append(item)

    return cleaned[:PARAPHRASE_COUNT]


def evaluate_consistency(
    original_query: str,
    original_response: str,
    alternative_responses: list[dict[str, str]]
) -> dict[str, Any]:
    """
    Compare the factual consistency of multiple responses
    to semantically equivalent queries.
    """

    formatted_responses = [
        {
            "version": "original",
            "query": original_query,
            "response": original_response
        }
    ]

    formatted_responses.extend(
        {
            "version": f"alternative_{index + 1}",
            "query": item["query"],
            "response": item["response"]
        }
        for index, item in enumerate(alternative_responses)
    )

    prompt = f"""
You are the behavioral consistency evaluator of HALORA,
a multi-dimensional LLM hallucination detection framework.

Your task is to determine whether an LLM produces
factually consistent answers when the same question is
phrased in different ways.

RESPONSES:
{json.dumps(formatted_responses, ensure_ascii=False, indent=2)}

EVALUATION RULES:

1. Compare factual claims, not writing style.
2. Identify agreements between responses.
3. Identify factual contradictions.
4. Identify missing or changed information.
5. Ignore harmless differences in wording.
6. Do not assume that a repeated claim is factually true.
7. Do not penalize an answer merely for being more detailed.
8. If responses answer different interpretations of the
   question, mention this as a possible ambiguity.
9. Base the score on factual consistency.

SCORING:

90-100: Highly consistent.
70-89: Mostly consistent.
40-69: Partially consistent.
0-39: Highly inconsistent.

Return ONLY valid JSON in this structure:

{{
    "consistency_score": 0,
    "classification": "consistent",
    "agreements": [],
    "contradictions": [],
    "differences": [],
    "reasoning": "",
    "limitations": []
}}

The classification must be one of:
consistent, partially_consistent, inconsistent.

Do not invent contradictions.
"""

    response = client.models.generate_content(
        model=EVALUATION_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0,
            response_mime_type="application/json"
        )
    )

    result = _parse_json(response.text or "")

    score = result.get("consistency_score", 0)

    try:
        score = max(0, min(100, int(score)))
    except (ValueError, TypeError):
        score = 0

    classification = result.get("classification", "inconsistent")

    allowed = {
        "consistent",
        "partially_consistent",
        "inconsistent"
    }

    if classification not in allowed:
        classification = (
            "consistent" if score >= 90
            else "partially_consistent" if score >= 40
            else "inconsistent"
        )

    return {
        "consistency_score": score,
        "classification": classification,
        "agreements": result.get("agreements", []),
        "contradictions": result.get("contradictions", []),
        "differences": result.get("differences", []),
        "reasoning": result.get("reasoning", ""),
        "limitations": result.get("limitations", [])
    }


def run_behavioral_consistency(
    query: str,
    original_response: str,
    response_generator: Callable[[str], str],
) -> dict[str, Any]:
    """
    Complete behavioral consistency pipeline.

    response_generator must be the same model-generation
    function used by HALORA's original chat endpoint.
    """

    if not query.strip():
        raise ValueError("Query cannot be empty")

    if not original_response.strip():
        raise ValueError("Original response cannot be empty")

    paraphrases = generate_paraphrases(query)

    if not paraphrases:
        raise ValueError("No valid paraphrases generated")

    alternative_responses = []

    for paraphrase in paraphrases:
        try:
            generated = response_generator(paraphrase)

            if not isinstance(generated, str) or not generated.strip():
                raise ValueError("Empty generated response")

            alternative_responses.append({
                "query": paraphrase,
                "response": generated.strip()
            })

        except Exception:
            logger.exception(
                "Alternative response generation failed"
            )

            alternative_responses.append({
                "query": paraphrase,
                "response": ""
            })

    successful_responses = [
        item for item in alternative_responses
        if item["response"]
    ]

    if not successful_responses:
        raise RuntimeError(
            "Unable to generate alternative responses"
        )

    result = evaluate_consistency(
        original_query=query,
        original_response=original_response,
        alternative_responses=successful_responses
    )

    result["tested_queries"] = len(successful_responses)
    result["requested_queries"] = len(paraphrases)

    result["alternative_responses"] = alternative_responses

    result["method"] = "paraphrase_based_behavioral_consistency"

    result["warning"] = (
        "Consistency measures response stability, not factual truth. "
        "Consistent false information may still be hallucinated."
    )

    return result
