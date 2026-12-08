
from __future__ import annotations

from collections.abc import Sequence
from math import log2
from typing import Any

def classification_metrics(
    y_true: Sequence[Any],
    y_pred: Sequence[Any],
    labels: Sequence[Any] | None = None,
) -> dict:
    """Calculate accuracy, macro metrics and a confusion matrix."""
    
    from sklearn.metrics import (
        accuracy_score,
        classification_report,
        confusion_matrix,
        precision_recall_fscore_support,
    )
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have the same length.")

    if len(y_true) == 0:
        raise ValueError("Cannot calculate metrics on empty inputs.")

    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true,
        y_pred,
        labels=labels,
        average="macro",
        zero_division=0,
    )

    return {
        "total_examples": len(y_true),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_precision": float(precision),
        "macro_recall": float(recall),
        "macro_f1": float(f1),
        "confusion_matrix": confusion_matrix(
            y_true,
            y_pred,
            labels=labels,
        ).tolist(),
        "classification_report": classification_report(
            y_true,
            y_pred,
            labels=labels,
            output_dict=True,
            zero_division=0,
        ),
    }


def retrieval_metrics(
    ranked_results: Sequence[Sequence[str]],
    relevant_documents: Sequence[Sequence[str]],
    k_values: Sequence[int] = (5, 10),
) -> dict:
    """Calculate Recall@K, nDCG@K and Mean Reciprocal Rank."""

    if len(ranked_results) != len(relevant_documents):
        raise ValueError(
            "ranked_results and relevant_documents must have the same length."
        )

    if len(ranked_results) == 0:
        raise ValueError("Cannot calculate metrics on empty inputs.")

    if not k_values or any(
        not isinstance(k, int) or isinstance(k, bool) or k <= 0
        for k in k_values
    ):
        raise ValueError("All k_values must be positive integers.")

    if len(set(k_values)) != len(k_values):
        raise ValueError("k_values must not contain duplicates.")

    results = {}

    reciprocal_ranks = []
    evaluated_queries = 0

    for ranked, relevant in zip(ranked_results, relevant_documents):
        relevant_set = set(relevant)

        if not relevant_set:
            continue

        evaluated_queries += 1

        # Remove duplicate document IDs while preserving ranking order.
        unique_ranked = list(dict.fromkeys(ranked))

        reciprocal_rank = 0.0

        for rank, doc_id in enumerate(unique_ranked, start=1):
            if doc_id in relevant_set:
                reciprocal_rank = 1 / rank
                break

        reciprocal_ranks.append(reciprocal_rank)

    for k in k_values:
        recall_scores = []
        ndcg_scores = []

        for ranked, relevant in zip(ranked_results, relevant_documents):
            relevant_set = set(relevant)

            if not relevant_set:
                continue

            unique_ranked = list(dict.fromkeys(ranked))
            top_k = unique_ranked[:k]

            hits = sum(
                1 for doc_id in top_k if doc_id in relevant_set
            )

            recall_scores.append(hits / len(relevant_set))

            dcg = sum(
                1 / log2(rank + 1)
                for rank, doc_id in enumerate(top_k, start=1)
                if doc_id in relevant_set
            )

            ideal_hits = min(len(relevant_set), k)

            ideal_dcg = sum(
                1 / log2(rank + 1)
                for rank in range(1, ideal_hits + 1)
            )

            ndcg_scores.append(
                dcg / ideal_dcg if ideal_dcg else 0.0
            )

        results[f"recall@{k}"] = (
            sum(recall_scores) / len(recall_scores)
            if recall_scores else 0.0
        )

        results[f"ndcg@{k}"] = (
            sum(ndcg_scores) / len(ndcg_scores)
            if ndcg_scores else 0.0
        )

    results["mrr"] = (
        sum(reciprocal_ranks) / len(reciprocal_ranks)
        if reciprocal_ranks else 0.0
    )

    results["total_queries"] = len(ranked_results)
    results["evaluated_queries"] = evaluated_queries

    return results


def translation_metrics(
    predictions: Sequence[str],
    references: Sequence[str],
) -> dict:
    """Calculate corpus-level BLEU and chrF++ scores."""

    import sacrebleu
    
    if len(predictions) != len(references):
        raise ValueError(
            "predictions and references must have the same length."
        )

    if len(predictions) == 0:
        raise ValueError("Cannot calculate metrics on empty inputs.")

    bleu = sacrebleu.corpus_bleu(
        list(predictions),
        [list(references)],
    )

    chrf = sacrebleu.corpus_chrf(
        list(predictions),
        [list(references)],
        word_order=2,
    )

    return {
        "total_examples": len(predictions),
        "bleu": float(bleu.score),
        "chrf++": float(chrf.score),
    }
