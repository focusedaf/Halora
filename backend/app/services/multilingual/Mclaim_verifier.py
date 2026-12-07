
from __future__ import annotations

import logging
from typing import Any

from app.services.multilingual.Mclaim_extractor import (
    extract_multilingual_claims,
)

from app.services.factcheck.factual_evidence_retriever import (
    retrieve_factual_evidence_batch,
)

from app.services.factcheck.factual_claim_verifier import (
    verify_factual_claims_batch,
)

logger = logging.getLogger(__name__)

CLASSIFICATIONS = [
    "supported",
    "partially_supported",
    "contradicted",
    "unsupported",
    "insufficient_evidence",
    "error",
]


def verify_multilingual_facts(
    response: str,
) -> dict[str, Any]:
    """
    Perform multilingual factual claim verification.

    Pipeline:
    1. Detect response language.
    2. Extract original-language factual claims.
    3. Retrieve evidence for the claims.
    4. Verify claims against retrieved evidence.
    5. Return language-aware results.

    Existing factcheck services are reused without modification.
    """

    if not isinstance(response, str) or not response.strip():
        return {
            "status": "success",
            "detected_language": "unknown",
            "total_claims": 0,
            "summary": {
                key: 0 for key in CLASSIFICATIONS
            },
            "results": [],
        }

    try:
        # Step 1: Extract multilingual claims.
        extraction = extract_multilingual_claims(response)

        claims = extraction.get("claims", [])

        if not claims:
            return {
                "status": "success",
                "detected_language": extraction.get(
                    "detected_language",
                    "unknown",
                ),
                "total_claims": 0,
                "summary": {
                    key: 0 for key in CLASSIFICATIONS
                },
                "results": [],
                "message": "No factual claims were identified.",
            }

        # Step 2: Prepare claims for the existing evidence retriever.
        retrieval_input = [
            {
                "id": item["id"],
                "claim": item["claim"],
            }
            for item in claims
        ]

        evidence_by_id = retrieve_factual_evidence_batch(
            retrieval_input
        )

        claims_with_evidence = []

        for item in claims:
            claim_id = str(item["id"])

            evidence = evidence_by_id.get(claim_id, {
                "status": "error",
                "claim": item["claim"],
                "evidence_text": "",
                "sources": [],
                "message": "Evidence retrieval returned no result.",
            })

            claims_with_evidence.append({
                "id": claim_id,
                "claim": item["claim"],
                "category": item.get("category", "general"),
                "language": item.get("language", "unknown"),
                "evidence": evidence,
            })

        # Step 3: Verify claims against their retrieved evidence.
        verification_by_id = verify_factual_claims_batch(
            claims_with_evidence
        )

        # Step 4: Consolidate language-aware results.
        results = []

        for item in claims_with_evidence:
            claim_id = item["id"]

            verification = verification_by_id.get(claim_id, {
                "status": "error",
                "claim": item["claim"],
                "classification": "error",
                "confidence": 0,
                "reasoning": "No verification result was returned.",
                "supporting_evidence": [],
                "contradicting_evidence": [],
                "sources": [],
            })

            results.append({
                "id": claim_id,
                "claim": item["claim"],
                "category": item["category"],
                "language": item["language"],
                "evidence": item["evidence"],
                "verification": verification,
            })

        # Step 5: Summarize classifications.
        summary = {
            key: 0 for key in CLASSIFICATIONS
        }

        for item in results:
            classification = item["verification"].get(
                "classification",
                "error",
            )

            if classification not in summary:
                classification = "error"

            summary[classification] += 1

        total_claims = len(results)

        if summary["error"] == total_claims:
            status = "error"
        elif summary["error"] or summary["insufficient_evidence"]:
            status = "partial"
        else:
            status = "success"

        return {
            "status": status,
            "detected_language": extraction.get(
                "detected_language",
                "unknown",
            ),
            "total_claims": total_claims,
            "summary": summary,
            "results": results,
            "method": (
                "multilingual_atomic_claim_extraction_"
                "and_grounded_batch_verification"
            ),
            "limitations": [
                "Language detection is currently optimized for English and Hindi.",
                "Romanized Hindi may not be identified reliably.",
                "Evidence retrieval uses the original claim text.",
                "Google Search grounding may provide uneven coverage across languages.",
                "Grounding sources are shared across the retrieval batch.",
                "Unsupported does not necessarily mean false.",
                "This pipeline does not independently establish translation accuracy.",
            ],
        }

    except Exception:
        logger.exception("Multilingual factual verification failed")
        raise
