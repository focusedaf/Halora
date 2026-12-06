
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
MAX_SOURCES = 10


def _parse_json(text: str) -> dict[str, Any]:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    result = json.loads(text)

    if not isinstance(result, dict):
        raise ValueError("Expected a JSON object.")

    return result


def _get_grounding_sources(response: Any) -> list[dict[str, str]]:
    sources = []
    seen_urls = set()

    candidates = getattr(response, "candidates", None) or []

    for candidate in candidates:
        metadata = getattr(candidate, "grounding_metadata", None)

        if not metadata:
            continue

        chunks = getattr(metadata, "grounding_chunks", None) or []

        for chunk in chunks:
            web_source = getattr(chunk, "web", None)

            if not web_source:
                continue

            url = getattr(web_source, "uri", None)
            title = getattr(web_source, "title", None)

            if not url or url in seen_urls:
                continue

            seen_urls.add(url)

            sources.append({
                "title": title or "Untitled source",
                "url": url,
            })

            if len(sources) >= MAX_SOURCES:
                return sources

    return sources


def retrieve_factual_evidence_batch(
    claims: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """
    Retrieve search-grounded evidence for multiple claims
    using one Gemini request.

    Grounding sources are shared at the batch level.
    Individual evidence summaries remain claim-specific.
    """

    results = {}

    valid_claims = [
        item for item in claims
        if item.get("id") is not None
        and isinstance(item.get("claim"), str)
        and item["claim"].strip()
    ]

    if not valid_claims:
        return results

    claims_text = "\n".join(
        f"ID: {item['id']}\nCLAIM: {item['claim']}"
        for item in valid_claims
    )

    prompt = f"""
Research EACH of the following factual claims using Google Search.

CLAIMS:
{claims_text}

For every claim:
1. Search for reliable sources that directly address it.
2. Prefer primary sources, official documentation,
   academic institutions, government sources and reputable
   publications.
3. Look for both supporting and contradicting evidence.
4. Pay attention to dates, context, definitions and quantities.
5. Do not assume a claim is true because it appears in search results.
6. Do not invent sources, quotations or URLs.
7. Keep evidence for different claims separate.
8. If sufficient evidence is unavailable, say so explicitly.

Return ONLY valid JSON in this structure:

{{
  "results": [
    {{
      "id": "claim ID",
      "evidence_text": "Concise evidence summary for this claim.",
      "assessment": "Evidence supports, contradicts, or does not establish the claim."
    }}
  ]
}}

Include every supplied claim ID exactly once.
Do not invent additional claims.
"""

    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.1,
                response_mime_type="application/json",
                tools=[
                    types.Tool(
                        google_search=types.GoogleSearch()
                    )
                ],
            ),
        )

        if not response.text:
            raise ValueError("Empty response from evidence retrieval.")

        parsed = _parse_json(response.text)
        grounded_sources = _get_grounding_sources(response)

        returned_results = parsed.get("results", [])

        if not isinstance(returned_results, list):
            raise ValueError("Invalid batch evidence response.")

        by_id = {
            str(item.get("id")): item
            for item in returned_results
            if isinstance(item, dict) and item.get("id") is not None
        }

        for claim_item in valid_claims:
            claim_id = str(claim_item["id"])
            claim_text = claim_item["claim"]

            evidence_item = by_id.get(claim_id, {})
            evidence_text = evidence_item.get("evidence_text", "")

            if (
                not isinstance(evidence_text, str)
                or not evidence_text.strip()
                or not grounded_sources
            ):
                results[claim_id] = {
                    "status": "insufficient_evidence",
                    "claim": claim_text,
                    "evidence_text": (
                        evidence_text
                        if isinstance(evidence_text, str)
                        else ""
                    ),
                    "sources": [],
                    "message": (
                        "Insufficient grounded evidence was available "
                        "for this claim."
                    ),
                }
                continue

            results[claim_id] = {
                "status": "success",
                "claim": claim_text,
                "evidence_text": evidence_text,
                "assessment": str(
                    evidence_item.get("assessment", "")
                ),
                "sources": grounded_sources,
                "source_scope": "shared_batch_search",
            }

        return results

    except Exception as exc:
        logger.exception("Batch factual evidence retrieval failed")

        for item in valid_claims:
            claim_id = str(item["id"])

            results[claim_id] = {
                "status": "error",
                "claim": item["claim"],
                "evidence_text": "",
                "sources": [],
                "message": str(exc),
            }

        return results


def retrieve_factual_evidence(claim: str) -> dict[str, Any]:
    """Backward-compatible single-claim retrieval."""

    result = retrieve_factual_evidence_batch([
        {"id": "1", "claim": claim}
    ])

    return result.get("1", {
        "status": "error",
        "claim": claim,
        "evidence_text": "",
        "sources": [],
        "message": "Evidence retrieval failed.",
    })
