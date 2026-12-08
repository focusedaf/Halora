
from __future__ import annotations

import json
import logging
import re
from typing import Any

from google import genai
from google.genai import types

from app.core.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()
client = genai.Client(api_key=settings.gemini_api_key)

MODEL = settings.gemini_model

VALID_CLASSIFICATIONS = {
    "supported",
    "partially_supported",
    "contradicted",
    "unsupported",
    "insufficient_evidence",
}


def _parse_json(text: str) -> dict[str, Any]:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    try:
        result = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError("Invalid JSON from factual claim verifier.") from exc

    if not isinstance(result, dict):
        raise ValueError("Expected a JSON object.")

    return result


# def verify_factual_claim(
#     claim: str,
#     evidence: dict[str, Any],
# ) -> dict[str, Any]:
#     """
#     Evaluate one factual claim against retrieved external evidence.
#     """

#     if evidence.get("status") != "success":
#         return {
#             "status": "insufficient_evidence",
#             "claim": claim,
#             "classification": "insufficient_evidence",
#             "confidence": 0,
#             "reasoning": (
#                 "Reliable grounded evidence was not available "
#                 "for this claim."
#             ),
#             "supporting_evidence": [],
#             "contradicting_evidence": [],
#         }

#     evidence_text = evidence.get("evidence_text", "")
#     sources = evidence.get("sources", [])

#     if not evidence_text.strip() or not sources:
#         return {
#             "status": "insufficient_evidence",
#             "claim": claim,
#             "classification": "insufficient_evidence",
#             "confidence": 0,
#             "reasoning": "Insufficient source evidence was retrieved.",
#             "supporting_evidence": [],
#             "contradicting_evidence": [],
#         }

#     prompt = f"""
# You are an evidence-based factual claim verification system.

# Determine whether the supplied claim is supported by the
# retrieved evidence.

# CLAIM:
# {claim}

# RETRIEVED EVIDENCE:
# {evidence_text}

# SOURCE METADATA:
# {json.dumps(sources, ensure_ascii=False)}

# CLASSIFICATION RULES:

# 1. supported:
#    The available evidence directly supports the complete claim.

# 2. partially_supported:
#    Some parts are supported, but other parts are missing,
#    inaccurate or not established.

# 3. contradicted:
#    Reliable evidence directly conflicts with the claim.

# 4. unsupported:
#    Relevant evidence was retrieved, but it does not establish
#    the claim. Do not use this merely because evidence is absent.

# 5. insufficient_evidence:
#    The available evidence is too limited, irrelevant, ambiguous
#    or unreliable to reach a meaningful conclusion.

# IMPORTANT:

# - Judge only using the supplied evidence.
# - Do not use your internal knowledge as proof.
# - Do not invent supporting facts or citations.
# - Pay attention to dates and context.
# - A source mentioning a subject does not automatically
#   establish the claim.
# - Do not mistake lack of evidence for proof of falsity.
# - Be cautious when sources disagree.
# - Confidence represents confidence in your classification,
#   not the probability that the claim is true.

# Return ONLY valid JSON:

# {{
#   "classification": "supported",
#   "confidence": 95,
#   "reasoning": "The retrieved evidence directly establishes the claim.",
#   "supporting_evidence": [
#     "Relevant evidence supporting the claim."
#   ],
#   "contradicting_evidence": []
# }}
# """

#     try:
#         response = client.models.generate_content(
#             model=MODEL,
#             contents=prompt,
#             config=types.GenerateContentConfig(
#                 temperature=0,
#                 response_mime_type="application/json",
#             ),
#         )

#         if not response.text:
#             raise ValueError("Empty response from factual verifier.")

#         result = _parse_json(response.text)

#         classification = str(
#             result.get("classification", "insufficient_evidence")
#         ).lower()

#         if classification not in VALID_CLASSIFICATIONS:
#             classification = "insufficient_evidence"

#         try:
#             confidence = float(result.get("confidence", 0))
#         except (TypeError, ValueError):
#             confidence = 0

#         confidence = max(0, min(100, confidence))

#         supporting = result.get("supporting_evidence", [])
#         contradicting = result.get("contradicting_evidence", [])

#         if not isinstance(supporting, list):
#             supporting = []

#         if not isinstance(contradicting, list):
#             contradicting = []

#         return {
#             "status": "success",
#             "claim": claim,
#             "classification": classification,
#             "confidence": confidence,
#             "reasoning": str(result.get("reasoning", "")),
#             "supporting_evidence": supporting,
#             "contradicting_evidence": contradicting,
#             "sources": sources,
#         }

#     except Exception:
#         logger.exception("Factual claim verification failed")
#         raise


def verify_factual_claims_batch(
    claims_with_evidence: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """
    Verify multiple factual claims against their respective
    retrieved evidence in one Gemini request.
    """

    eligible = []

    results = {}

    for item in claims_with_evidence:
        claim_id = str(item["id"])
        claim = item["claim"]
        evidence = item["evidence"]

        if evidence.get("status") != "success":
            results[claim_id] = {
                "status": "insufficient_evidence",
                "claim": claim,
                "classification": "insufficient_evidence",
                "confidence": 0,
                "reasoning": evidence.get(
                    "message",
                    "Reliable grounded evidence was unavailable.",
                ),
                "supporting_evidence": [],
                "contradicting_evidence": [],
                "sources": [],
            }
            continue

        evidence_text = evidence.get("evidence_text", "")
        sources = evidence.get("sources", [])

        if not evidence_text.strip() or not sources:
            results[claim_id] = {
                "status": "insufficient_evidence",
                "claim": claim,
                "classification": "insufficient_evidence",
                "confidence": 0,
                "reasoning": "Insufficient source evidence was retrieved.",
                "supporting_evidence": [],
                "contradicting_evidence": [],
                "sources": [],
            }
            continue


        eligible.append({
            "id": claim_id,
            "claim": claim,
            "evidence_text": evidence_text,
            "sources": sources,
        })

    if not eligible:
        return results

    claims_payload = json.dumps(
        eligible,
        ensure_ascii=False,
    )

    prompt = f"""
You are an evidence-based factual verification system.

Verify EACH claim independently using ONLY its supplied
retrieved evidence.

CLAIMS AND EVIDENCE:
{claims_payload}

CLASSIFICATION RULES:

supported:
Evidence directly supports the complete claim.

partially_supported:
Some parts are supported, but other parts are inaccurate
or not established.

contradicted:
Reliable evidence directly conflicts with the claim.

unsupported:
Relevant evidence was retrieved, but it does not establish
the claim.

insufficient_evidence:
Evidence is too limited, irrelevant, ambiguous or unreliable.

IMPORTANT:

1. Judge every claim independently.
2. Never transfer evidence from one claim to another.
3. Do not use internal knowledge as proof.
4. Do not invent supporting or contradicting evidence.
5. Do not mistake absence of evidence for proof of falsity.
6. Confidence represents confidence in the classification.
7. Preserve the exact claim IDs.
8. Return every supplied claim exactly once.

Return ONLY valid JSON:

{{
  "results": [
    {{
      "id": "claim ID",
      "classification": "supported",
      "confidence": 95,
      "reasoning": "Explanation based on the supplied evidence.",
      "supporting_evidence": [],
      "contradicting_evidence": []
    }}
  ]
}}
"""

    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0,
                response_mime_type="application/json",
            ),
        )

        if not response.text:
            raise ValueError("Empty response from factual verifier.")

        parsed = _parse_json(response.text)
        returned = parsed.get("results", [])

        if not isinstance(returned, list):
            raise ValueError("Invalid batch verification response.")

        returned_by_id = {
            str(item.get("id")): item
            for item in returned
            if isinstance(item, dict) and item.get("id") is not None
        }

        for item in eligible:
            claim_id = item["id"]
            claim = item["claim"]
            verified = returned_by_id.get(claim_id)

            if not verified:
                results[claim_id] = {
                    "status": "insufficient_evidence",
                    "claim": claim,
                    "classification": "insufficient_evidence",
                    "confidence": 0,
                    "reasoning": (
                        "The batch verifier did not return a result "
                        "for this claim."
                    ),
                    "supporting_evidence": [],
                    "contradicting_evidence": [],
                    "sources": item["sources"],
                }
                continue

            classification = str(
                verified.get(
                    "classification",
                    "insufficient_evidence",
                )
            ).lower()

            if classification not in VALID_CLASSIFICATIONS:
                classification = "insufficient_evidence"

            try:
                confidence = float(
                    verified.get("confidence", 0)
                )
            except (TypeError, ValueError):
                confidence = 0

            confidence = max(0, min(100, confidence))

            supporting = verified.get("supporting_evidence", [])
            contradicting = verified.get("contradicting_evidence", [])

            if not isinstance(supporting, list):
                supporting = []

            if not isinstance(contradicting, list):
                contradicting = []

            results[claim_id] = {
                "status": "success",
                "claim": claim,
                "classification": classification,
                "confidence": confidence,
                "reasoning": str(
                    verified.get("reasoning", "")
                ),
                "supporting_evidence": supporting,
                "contradicting_evidence": contradicting,
                "sources": item["sources"],
            }

    except Exception:
        logger.exception("Batch factual claim verification failed")

        for item in eligible:
            results[item["id"]] = {
                "status": "error",
                "claim": item["claim"],
                "classification": "error",
                "confidence": 0,
                "reasoning": (
                    "Batch factual verification could not be completed."
                ),
                "supporting_evidence": [],
                "contradicting_evidence": [],
                "sources": item["sources"],
            }

    return results


def verify_factual_claim(
    claim: str,
    evidence: dict[str, Any],
) -> dict[str, Any]:
    """Backward-compatible single-claim verification."""

    results = verify_factual_claims_batch([
        {
            "id": "1",
            "claim": claim,
            "evidence": evidence,
        }
    ])

    return results.get("1", {
        "status": "error",
        "claim": claim,
        "classification": "error",
        "confidence": 0,
        "reasoning": "Verification failed.",
        "supporting_evidence": [],
        "contradicting_evidence": [],
        "sources": [],
    })
