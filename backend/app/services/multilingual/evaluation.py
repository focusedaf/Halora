
from __future__ import annotations

import argparse
import json
import logging
import random
from pathlib import Path
from typing import Any


from app.services.multilingual.metrics import (
    classification_metrics,
    retrieval_metrics,
)


logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parents[3]
DATA_DIR = BACKEND_DIR / "evaluation_data"
REPORT_DIR = DATA_DIR / "reports"

HALUEVAL_DIR = DATA_DIR / "halueval_general"
MIRACL_DIR = DATA_DIR / "miracl_hi_dev"

REPORT_PATH = REPORT_DIR / "multilingual_evaluation_results.json"

LABELS = ["no", "yes"]




def save_evaluation_report(
    dataset_key: str,
    report: dict[str, Any],
) -> None:
    """
    Save or update one dataset's results in the shared JSON report.

    Existing results for other datasets are preserved.
    """

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    if REPORT_PATH.exists():
        try:
            with REPORT_PATH.open("r", encoding="utf-8") as file:
                all_results = json.load(file)
        except (json.JSONDecodeError, OSError):
            logger.warning(
                "Existing evaluation report could not be read. "
                "Starting a new report."
            )
            all_results = {}
    else:
        all_results = {}

    all_results[dataset_key] = report

    with REPORT_PATH.open("w", encoding="utf-8") as file:
        json.dump(
            all_results,
            file,
            indent=4,
            ensure_ascii=False,
        )

    print(f"\nShared report updated: {REPORT_PATH}")



def load_halueval():
    """Load the locally downloaded HaluEval General dataset."""

    from datasets import load_from_disk

    if not HALUEVAL_DIR.exists():
        raise FileNotFoundError(
            f"HaluEval dataset not found: {HALUEVAL_DIR}"
        )

    dataset = load_from_disk(str(HALUEVAL_DIR))

    required_columns = {
        "user_query",
        "chatgpt_response",
        "hallucination",
    }

    missing = required_columns - set(dataset.column_names)

    if missing:
        raise ValueError(
            f"HaluEval is missing required columns: {missing}"
        )

    return dataset


def predict_response_label(
    verification_result: dict[str, Any],
) -> str | None:
    """
    Convert claim-level verification results into a response-level label.

    Returns:
        yes  -> hallucination detected
        no   -> all extracted claims supported
        None -> abstention / insufficient evidence
    """

    results = verification_result.get("results", [])

    if not results:
        return None

    classifications = []

    for item in results:
        verification = item.get("verification", {})

        classification = verification.get(
            "classification",
            "error",
        )

        classifications.append(classification)

    # A contradicted claim is sufficient to flag the response.
    if "contradicted" in classifications:
        return "yes"

    # Only classify as non-hallucinated if all claims are supported.
    if all(
        classification == "supported"
        for classification in classifications
    ):
        return "no"

    # Unsupported, partially supported, insufficient evidence,
    # and errors are conservatively treated as abstentions.
    return None


def evaluate_halueval(
    limit: int | None = 20,
    seed: int = 42,
) -> dict[str, Any]:
    """
    Evaluate HALORA against HaluEval General.

    This invokes Gemini-based claim extraction and verification.
    It consumes API quota.

    Set limit=None to evaluate the complete dataset.
    """
    from app.services.multilingual.Mclaim_verifier import (
    verify_multilingual_facts,
    )
    dataset = load_halueval()

    if limit is not None:
        if limit <= 0:
            raise ValueError("limit must be greater than zero.")

        sample_size = min(limit, len(dataset))

        indices = random.Random(seed).sample(
            range(len(dataset)),
            sample_size,
        )

        dataset = dataset.select(indices)

    y_true = []
    y_pred = []

    abstentions = 0
    errors = 0
    processed = 0
    invalid_labels = 0

    for index, example in enumerate(dataset):
        processed += 1

        response = example["chatgpt_response"]

        actual_label = str(
            example["hallucination"]
        ).strip().lower()

        if actual_label not in LABELS:
            logger.warning(
                "Skipping example with unexpected label: %s",
                actual_label,
            )
            invalid_labels += 1
            continue

        try:
            verification = verify_multilingual_facts(response)

            predicted_label = predict_response_label(
                verification
            )

            if predicted_label is None:
                abstentions += 1
            else:
                y_true.append(actual_label)
                y_pred.append(predicted_label)

        except Exception:
            errors += 1
            abstentions += 1

            logger.exception(
                "HaluEval example %s failed",
                index,
            )

        if (index + 1) % 5 == 0:
            print(
                f"Processed {index + 1}/{len(dataset)} "
                f"| Scored: {len(y_true)} "
                f"| Abstentions: {abstentions} "
                f"| Errors: {errors}"
            )

    total = processed
    scored = len(y_true)

    coverage = scored / total if total else 0.0

    report = {
        "dataset": "HaluEval General",
        "evaluation_type": "response_level_hallucination_detection",
        "verification_method": "HALORA multilingual claim verification",
        "sample_limit": limit,
        "random_seed": seed,
        "total_examples": total,
        "scored_examples": scored,
        "abstentions": abstentions,
        "errors": errors,
        "invalid_labels": invalid_labels,
        "coverage": coverage,
        "coverage_percentage": coverage * 100,
        "prediction_policy": {
            "contradicted": "yes",
            "all_claims_supported": "no",
            "other_classifications": "abstain",
        },
        "limitations": [
            "HaluEval labels apply to complete responses, while HALORA verifies extracted claims.",
            "The original user query is not currently passed into the verification pipeline.",
            "Unsupported claims are treated as abstentions, not automatically as hallucinations.",
            "Results depend on Gemini extraction and verification behavior.",
        ],
    }

    if scored:
        report["classification_metrics"] = classification_metrics(
            y_true,
            y_pred,
            labels=LABELS,
        )
    else:
        report["classification_metrics"] = None

    save_evaluation_report("halueval_general", report)

    print("\n========== HALUEVAL RESULTS ==========")
    print(json.dumps(report, indent=4, ensure_ascii=False))

    return report




def load_miracl():
    """Load the locally downloaded MIRACL Hindi dev dataset."""

    from datasets import load_from_disk

    if not MIRACL_DIR.exists():
        raise FileNotFoundError(
            f"MIRACL dataset not found: {MIRACL_DIR}"
        )

    dataset = load_from_disk(str(MIRACL_DIR))

    required_columns = {
        "query_id",
        "query",
        "positive_passages",
        "negative_passages",
    }

    missing = required_columns - set(dataset.column_names)

    if missing:
        raise ValueError(
            f"MIRACL is missing required columns: {missing}"
        )

    return dataset


def prepare_passage_text(passage: dict[str, Any]) -> str:
    """Combine passage title and text."""

    title = passage.get("title", "") or ""
    text = passage.get("text", "") or ""

    return f"{title} {text}".strip()


def evaluate_miracl() -> dict[str, Any]:
    """
    Evaluate Hindi candidate-passage ranking using TF-IDF.

    This is a local evaluation and does not call Gemini.

    IMPORTANT:
    This evaluates ranking among supplied positive and negative
    passages, not retrieval over the complete MIRACL corpus.
    """
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    
    dataset = load_miracl()

    queries = []
    candidate_documents = []
    relevant_documents = []

    total_candidates = 0
    skipped_queries = 0

    for example in dataset:
        query = example["query"]

        positives = example["positive_passages"]
        negatives = example["negative_passages"]

        # Combine positive and negative candidate passages.
        candidates = positives + negatives

        # Remove duplicate document IDs while preserving order.
        unique_candidates = {}

        for passage in candidates:
            docid = passage["docid"]
            unique_candidates.setdefault(docid, passage)

        candidates = list(unique_candidates.values())

        positive_ids = {
            passage["docid"]
            for passage in positives
        }

        candidate_ids = {
            passage["docid"]
            for passage in candidates
        }

        relevant_ids = positive_ids.intersection(candidate_ids)

        if not query or not candidates or not relevant_ids:
            skipped_queries += 1

            logger.warning(
                "Skipping invalid MIRACL query: %s",
                example["query_id"],
            )
            continue

        queries.append(query)

        candidate_documents.append([
            {
                "docid": passage["docid"],
                "text": prepare_passage_text(passage),
            }
            for passage in candidates
        ])

        relevant_documents.append(sorted(relevant_ids))
        total_candidates += len(candidates)

    if not queries:
        raise ValueError("No valid MIRACL queries found.")

    # Character n-grams are a lightweight lexical baseline
    # suitable for handling some Hindi spelling variations.
    vectorizer = TfidfVectorizer(
        analyzer="char",
        ngram_range=(2, 5),
        sublinear_tf=True,
        max_features=200000,
    )

    all_texts = list(queries)

    for documents in candidate_documents:
        all_texts.extend(
            document["text"]
            for document in documents
        )

    vectorizer.fit(all_texts)

    ranked_results = []

    for query, documents in zip(queries, candidate_documents):
        query_vector = vectorizer.transform([query])

        document_texts = [
            document["text"]
            for document in documents
        ]

        document_vectors = vectorizer.transform(document_texts)

        scores = cosine_similarity(
            query_vector,
            document_vectors,
        ).flatten()

        ranked_indices = sorted(
            range(len(scores)),
            key=lambda index: (-scores[index], index),
        )

        ranked_docids = [
            documents[index]["docid"]
            for index in ranked_indices
        ]

        ranked_results.append(ranked_docids)

    metrics = retrieval_metrics(
        ranked_results,
        relevant_documents,
        k_values=(5, 10),
    )

    report = {
        "dataset": "MIRACL Hindi Dev",
        "evaluation_type": "candidate_passage_ranking",
        "retrieval_method": "TF-IDF character n-grams",
        "ngram_range": [2, 5],
        "total_dataset_queries": len(dataset),
        "evaluated_queries": len(queries),
        "skipped_queries": skipped_queries,
        "total_candidate_passages": total_candidates,
        "average_candidates_per_query": (
            total_candidates / len(queries)
        ),
        "metrics": metrics,
        "limitations": [
            "Ranks only the supplied positive and negative candidate passages.",
            "Does not measure retrieval over the complete MIRACL corpus.",
            "Uses lexical character n-gram similarity, not semantic embeddings.",
            "Does not directly evaluate HALORA's live Google Search grounding.",
        ],
    }

    save_evaluation_report("miracl_hindi", report)

    print("\n========== MIRACL HINDI RESULTS ==========")
    print(json.dumps(report, indent=4, ensure_ascii=False))

    return report




def main():
    parser = argparse.ArgumentParser(
        description="HALORA multilingual evaluation pipeline"
    )

    parser.add_argument(
        "--halueval",
        action="store_true",
        help="Run HaluEval evaluation (uses Gemini API)",
    )

    parser.add_argument(
        "--miracl",
        action="store_true",
        help="Run MIRACL Hindi retrieval evaluation (local)",
    )

    parser.add_argument(
        "--all",
        action="store_true",
        help="Run all currently available local evaluations",
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="HaluEval sample size (default: 20)",
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for HaluEval sampling",
    )

    args = parser.parse_args()

    if not (args.halueval or args.miracl or args.all):
        parser.print_help()
        return

    if args.limit <= 0:
        parser.error("--limit must be greater than zero.")

    if args.all:
        # Local evaluations only. HaluEval requires Gemini API calls.
        evaluate_miracl()
        return

    if args.miracl:
        evaluate_miracl()

    if args.halueval:
        evaluate_halueval(
            limit=args.limit,
            seed=args.seed,
        )


if __name__ == "__main__":
    main()
