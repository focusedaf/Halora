
from __future__ import annotations

import logging
import re
from typing import Any

from langdetect import detect_langs, DetectorFactory
from langdetect.lang_detect_exception import LangDetectException

logger = logging.getLogger(__name__)

# Make language detection reproducible.
DetectorFactory.seed = 0

MIN_TEXT_LENGTH = 15

DEVANAGARI_PATTERN = re.compile(r"[\u0900-\u097F]")
LATIN_PATTERN = re.compile(r"[A-Za-z]")


def detect_language(text: str) -> dict[str, Any]:
    """
    Detect the language of a text automatically.

    Initial target languages:
    - English (en)
    - Hindi (hi)

    Also identifies mixed-script and uncertain inputs.
    """

    if not isinstance(text, str) or not text.strip():
        return {
            "language": "unknown",
            "confidence": 0.0,
            "script": "unknown",
            "status": "insufficient_input",
        }

    text = text.strip()

    devanagari_count = len(DEVANAGARI_PATTERN.findall(text))
    latin_count = len(LATIN_PATTERN.findall(text))

    total_letters = devanagari_count + latin_count

    if total_letters == 0:
        return {
            "language": "unknown",
            "confidence": 0.0,
            "script": "unknown",
            "status": "insufficient_input",
        }

    devanagari_ratio = devanagari_count / total_letters
    latin_ratio = latin_count / total_letters

    # Identify substantial mixtures of Hindi and Latin scripts.
    if (
        devanagari_count >= 3
        and latin_count >= 3
        and devanagari_ratio >= 0.15
        and latin_ratio >= 0.15
    ):
        return {
            "language": "mixed",
            "confidence": round(
                min(devanagari_ratio, latin_ratio), 3
            ),
            "script": "mixed",
            "status": "success",
        }

    # Devanagari is a strong indicator of Hindi.
    if devanagari_ratio >= 0.65:
        return {
            "language": "hi",
            "confidence": round(devanagari_ratio, 3),
            "script": "devanagari",
            "status": "success",
        }

    # Very short Latin-script inputs are unreliable.
    if latin_count < MIN_TEXT_LENGTH:
        return {
            "language": "unknown",
            "confidence": 0.0,
            "script": "latin",
            "status": "insufficient_input",
        }

    # Detect Latin-script languages using langdetect.
    try:
        predictions = detect_langs(text)

        if not predictions:
            raise LangDetectException(0, "No language detected.")

        best = predictions[0]

        language = best.lang
        confidence = float(best.prob)

        if language not in {"en", "hi"}:
            return {
                "language": "other",
                "detected_language": language,
                "confidence": round(confidence, 3),
                "script": "latin",
                "status": "unsupported_language",
            }

        return {
            "language": language,
            "confidence": round(confidence, 3),
            "script": "latin",
            "status": "success",
        }

    except LangDetectException:
        logger.warning("Language detection could not identify the input.")

        return {
            "language": "unknown",
            "confidence": 0.0,
            "script": "latin",
            "status": "detection_failed",
        }
