
from __future__ import annotations

import logging
from typing import Any

from app.services.factcheck.factual_claim_extractor import (
    extract_atomic_claims,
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


def verify_general_facts(
    response: str,
) -> dict[str, Any]:

    if not response or not response.strip():
        return {
            "status": "success",
            "total_claims": 0,
            "summary": {key: 0 for key in CLASSIFICATIONS},
            "results": [],
        }

    try:
        # Step 1: Extract claims.
        extraction = extract_atomic_claims(response)
        claims = extraction.get("claims", [])

        if not claims:
            return {
                "status": "success",
                "total_claims": 0,
                "summary": {
                    key: 0 for key in CLASSIFICATIONS
                },
                "results": [],
                "message": "No factual claims were identified.",
            }

        # Step 2: Retrieve evidence for all claims in one request.
        evidence_by_id = retrieve_factual_evidence_batch(claims)

        claims_with_evidence = []

        for item in claims:
            claim_id = str(item["id"])

            claims_with_evidence.append({
                "id": claim_id,
                "claim": item["claim"],
                "category": item.get("category", "general"),
                "evidence": evidence_by_id.get(claim_id, {
                    "status": "error",
                    "evidence_text": "",
                    "sources": [],
                    "message": "Evidence retrieval returned no result.",
                }),
            })

        # Step 3: Verify all eligible claims in one request.
        verification_by_id = verify_factual_claims_batch(
            claims_with_evidence
        )

        # Step 4: Consolidate results.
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
                "evidence": item["evidence"],
                "verification": verification,
            })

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
            "total_claims": total_claims,
            "summary": summary,
            "results": results,
            "method": "batched_atomic_claim_extraction_and_grounded_verification",
            "limitations": [
                "Verification depends on the quality and availability of retrieved sources.",
                "Search grounding sources are shared across the retrieval batch.",
                "Unsupported does not necessarily mean false.",
                "Behavioral consistency is evaluated separately.",
                "Academic citation verification is handled by a separate module.",
            ],
        }

    except Exception as exc:
        logger.exception("General factual verification failed")

        return {
            "status": "error",
            "total_claims": 0,
            "summary": {
                key: 0 for key in CLASSIFICATIONS
            },
            "results": [],
            "error": (
                "Factual verification is temporarily unavailable. "
                "Please try again later."
            ),
            "limitations": [
                "Claim extraction or verification could not be completed.",
                "No factual verdicts were produced for this request.",
            ],
        }
