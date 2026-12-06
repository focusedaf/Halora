
"""General factual claim verification API routes."""

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.factcheck.factual_verification import verify_general_facts

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api",
    tags=["factcheck"],
)


class FactCheckRequest(BaseModel):
    response: str = Field(min_length=1)


@router.post("/verify-facts")
def verify_facts(request: FactCheckRequest):
    try:
        return verify_general_facts(request.response)

    except Exception:
        logger.exception("General factual verification failed")
        raise HTTPException(
            status_code=500,
            detail="General factual verification failed.",
        )
