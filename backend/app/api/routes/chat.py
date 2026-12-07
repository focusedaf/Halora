
import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

from app.core.config import get_settings
from app.services.behavorial_consistency import run_behavioral_consistency

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["chat"])

settings = get_settings()
client = genai.Client(api_key=settings.gemini_api_key)


class ChatRequest(BaseModel):
    query: str = Field(min_length=1)


def generate_response(query: str) -> str:
    prompt = f"""
You are HALORA, an intelligent AI assistant.

Answer the user's question directly, accurately and concisely.

Instructions:
1. Start with the direct answer.
2. Explain only the necessary supporting details.
3. Avoid unnecessary introductions and greetings.
4. Use clear Markdown formatting.
5. Add numbered inline citations [1] after factual claims.
6. Include a numbered References section.
7. Every reference must genuinely support its associated claims.
8. Never fabricate sources, URLs or references.
9. If reliable evidence is unavailable, state the uncertainty.
10. Do not repeat the question.

User question:
{query}
"""

    result = client.models.generate_content(
        model=settings.gemini_model,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.4),
    )

    answer = (result.text or "").strip()

    if not answer:
        raise ValueError("Gemini returned an empty response.")

    return answer


@router.post("/chat")
def chat(request: ChatRequest):
    try:
        # Generate HALORA's original answer
        answer = generate_response(request.query)

        # Test consistency against paraphrased versions
        try:
            behavioral_result = run_behavioral_consistency(
                query=request.query,
                original_response=answer,
                response_generator=generate_response,
            )
        except Exception:
            logger.exception("Behavioral consistency analysis failed")
            behavioral_result = {
                "status": "error",
                "consistency_score": None,
                "classification": "unavailable",
                "reasoning": (
                    "Behavioral consistency analysis could not be completed "
                    "because the language model service was temporarily unavailable."
                ),
                "agreements": [],
                "contradictions": [],
                "differences": [],
                "limitations": [
                    "Behavioral consistency analysis was unavailable for this request."
                ],
            }

        return {
            "query": request.query,
            "response": answer,
            "behavioral_consistency": behavioral_result,
        }

    except Exception:
        logger.exception("HALORA chat generation failed")
        raise HTTPException(
            status_code=500,
            detail="HALORA could not generate a response.",
        )
