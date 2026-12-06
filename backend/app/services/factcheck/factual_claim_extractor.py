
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

MAX_CLAIMS = 30


def _parse_json(text: str) -> dict[str, Any]:
    """Safely parse Gemini's JSON response."""

    text = text.strip()

    # Remove Markdown code fences if present.
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    try:
        result = json.loads(text)
    except json.JSONDecodeError as exc:
        logger.error("Could not parse factual claim extraction JSON")
        raise ValueError("Invalid JSON returned during claim extraction.") from exc

    if not isinstance(result, dict):
        raise ValueError("Claim extraction response must be a JSON object.")

    return result


def extract_atomic_claims(response: str) -> dict[str, Any]:
    """
    Extract independently verifiable factual claims from an LLM response.

    Each claim should express one standalone factual proposition.
    Opinions, instructions, greetings, and subjective statements are excluded.
    """

    if not response or not response.strip():
        return {
            "status": "success",
            "total_claims": 0,
            "claims": [],
        }

    prompt = f"""
You are an expert factual claim extraction system.

Your task is to identify independently verifiable factual claims
from the supplied AI-generated response.

RULES:

1. Break compound factual statements into individual atomic claims.
2. Each claim must express ONE independently verifiable proposition.
3. Preserve important context, including names, dates, locations,
   quantities, and relationships.
4. Resolve pronouns when the referenced entity is clear.
5. Do not invent or add information that is absent from the response.
6. Exclude opinions, subjective statements, greetings, instructions,
   questions, recommendations, and purely conversational content.
7. Exclude bibliography entries and citation metadata. Those are
   handled by HALORA's separate academic citation verification module.
8. Do not treat every sentence as a factual claim automatically.
9. Avoid splitting a single proposition unnecessarily.
10. Keep claims understandable outside their original sentence.

For each extracted claim, assign one category:
- historical
- scientific
- statistical
- geographical
- technical
- biographical
- general

Return ONLY valid JSON in this format:

{{
  "claims": [
    {{
      "id": "C1",
      "claim": "Python was created by Guido van Rossum.",
      "category": "historical"
    }}
  ]
}}

If no verifiable factual claims exist, return:
{{"claims": []}}

AI-GENERATED RESPONSE:

{response}
"""

    try:
        result = client.models.generate_content(
            model=MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.1,
                response_mime_type="application/json",
            ),
        )

        if not result.text:
            raise ValueError("Gemini returned an empty extraction response.")

        parsed = _parse_json(result.text)

        raw_claims = parsed.get("claims", [])

        if not isinstance(raw_claims, list):
            raise ValueError("Invalid claims format.")

        claims = []
        seen = set()

        for item in raw_claims:
            if not isinstance(item, dict):
                continue

            claim_text = item.get("claim")

            if not isinstance(claim_text, str):
                continue

            claim_text = claim_text.strip()

            if not claim_text or claim_text.lower() in seen:
                continue

            seen.add(claim_text.lower())

            claims.append({
                "id": f"C{len(claims) + 1}",
                "claim": claim_text,
                "category": str(
                    item.get("category", "general")
                ).lower(),
            })

            if len(claims) >= MAX_CLAIMS:
                break

        return {
            "status": "success",
            "total_claims": len(claims),
            "claims": claims,
        }

    except Exception:
        logger.exception("Atomic factual claim extraction failed")
        raise
