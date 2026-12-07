
from __future__ import annotations

import json
import logging
import re
from typing import Any

from google import genai
from google.genai import types

from app.core.config import get_settings
from app.services.multilingual.language_detector import detect_language

logger = logging.getLogger(__name__)

settings = get_settings()
client = genai.Client(api_key=settings.gemini_api_key)

MODEL = settings.gemini_model
MAX_CLAIMS = 30

VALID_CATEGORIES = {
    "historical",
    "scientific",
    "statistical",
    "geographical",
    "technical",
    "biographical",
    "general",
}


def _parse_json(text: str) -> dict[str, Any]:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    try:
        result = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(
            "Invalid JSON returned during multilingual claim extraction."
        ) from exc

    if not isinstance(result, dict):
        raise ValueError("Expected a JSON object.")

    return result


def extract_multilingual_claims(
    response: str,
) -> dict[str, Any]:
    """
    Extract atomic factual claims while preserving their
    original language and script.

    Supports English, Hindi, and mixed-language responses.
    """

    if not isinstance(response, str) or not response.strip():
        return {
            "status": "success",
            "detected_language": "unknown",
            "total_claims": 0,
            "claims": [],
        }

    response_language = detect_language(response)

    prompt = f"""
You are a multilingual factual claim extraction system.

Extract independently verifiable factual claims from the
AI-generated response.

The response may contain:
- English
- Hindi written in Devanagari
- English and Hindi mixed together
- Other language fragments

IMPORTANT LANGUAGE RULES:

1. Preserve every extracted claim in its ORIGINAL language.
2. Do not translate Hindi claims into English.
3. Do not translate English claims into Hindi.
4. Preserve names, dates, numbers, locations and context.
5. A mixed-language claim may remain mixed-language.
6. Do not invent information or rewrite the meaning.
7. Resolve pronouns only when their references are clear.

CLAIM EXTRACTION RULES:

1. Break compound factual statements into atomic claims.
2. Each claim must express one independently verifiable proposition.
3. Exclude opinions, instructions, greetings, questions,
   recommendations and subjective statements.
4. Exclude bibliography entries and citation metadata.
5. Do not treat every sentence as a factual claim automatically.
6. Keep each claim understandable outside its original sentence.
7. Assign one category to each claim:
   historical, scientific, statistical, geographical,
   technical, biographical, or general.

Return ONLY valid JSON in this format:

{{
  "claims": [
    {{
      "id": "C1",
      "claim": "भारत की राजधानी नई दिल्ली है।",
      "category": "geographical"
    }},
    {{
      "id": "C2",
      "claim": "Python was created by Guido van Rossum.",
      "category": "historical"
    }}
  ]
}}

If no factual claims exist, return:
{{"claims": []}}

RESPONSE-LEVEL LANGUAGE DETECTION:
{json.dumps(response_language, ensure_ascii=False)}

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
            raise ValueError(
                "Gemini returned an empty multilingual extraction response."
            )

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

            if not claim_text:
                continue

            normalized = claim_text.casefold()

            if normalized in seen:
                continue

            seen.add(normalized)

            category = str(
                item.get("category", "general")
            ).lower()

            if category not in VALID_CATEGORIES:
                category = "general"

            language_result = detect_language(claim_text)

            claim_language = language_result.get(
                "language",
                "unknown",
            )

            # For short claims, inherit the response language
            # only when the response has one unambiguous language.
            if (
                claim_language == "unknown"
                and response_language.get("language") in {"en", "hi"}
            ):
                claim_language = response_language["language"]

            claims.append({
                "id": f"C{len(claims) + 1}",
                "claim": claim_text,
                "category": category,
                "language": claim_language,
                "language_confidence": language_result.get(
                    "confidence",
                    0.0,
                ),
            })

            if len(claims) >= MAX_CLAIMS:
                break

        return {
            "status": "success",
            "detected_language": response_language.get(
                "language",
                "unknown",
            ),
            "total_claims": len(claims),
            "claims": claims,
        }

    except Exception:
        logger.exception("Multilingual claim extraction failed")
        raise
