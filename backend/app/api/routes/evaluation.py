
from __future__ import annotations
import importlib.util
import json
import logging
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field

from app.services.multilingual.evaluation import (
    REPORT_PATH,
    evaluate_halueval,
    evaluate_miracl,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/evaluation",
    tags=["Evaluation"],
)

# This in-memory job state is suitable for the current
# single-process development setup.
_job_lock = threading.Lock()

_job_state = {
    "task_id": None,
    "status": "idle",
    "dataset": None,
    "started_at": None,
    "finished_at": None,
    "error": None,
}


class EvaluationRunRequest(BaseModel):
    dataset: Literal["miracl", "halueval", "all"]
    limit: int = Field(default=20, ge=1, le=1000)
    seed: int = 42


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _run_evaluation_job(
    task_id: str,
    dataset: str,
    limit: int,
    seed: int,
) -> None:
    """Execute an evaluation in FastAPI's background task."""

    with _job_lock:
        if _job_state["task_id"] != task_id:
            return

        _job_state["status"] = "running"

    try:
        if dataset == "miracl":
            evaluate_miracl()

        elif dataset == "halueval":
            evaluate_halueval(
                limit=limit,
                seed=seed,
            )

        elif dataset == "all":
            # Currently available local evaluations only.
            evaluate_miracl()

        with _job_lock:
            if _job_state["task_id"] == task_id:
                _job_state["status"] = "completed"
                _job_state["finished_at"] = _utc_now()
                _job_state["error"] = None

    except Exception as exc:
        logger.exception(
            "Evaluation task %s failed",
            task_id,
        )

        with _job_lock:
            if _job_state["task_id"] == task_id:
                _job_state["status"] = "failed"
                _job_state["finished_at"] = _utc_now()
                _job_state["error"] = str(exc)


@router.post("/run", status_code=202)
def _check_evaluation_dependencies():
    required = ["datasets", "sklearn"]

    missing = [
        package
        for package in required
        if importlib.util.find_spec(package) is None
    ]

    if missing:
        raise HTTPException(
            status_code=503,
            detail=(
                "Evaluation dependencies are not installed "
                "in this environment. Run evaluations locally "
                "with requirements-evaluation.txt."
            ),
        )
def start_evaluation(
    request: EvaluationRunRequest,
    background_tasks: BackgroundTasks,
):
    """Start an evaluation without keeping the HTTP request open."""
    _check_evaluation_dependencies()
    with _job_lock:
        if _job_state["status"] == "running":
            raise HTTPException(
                status_code=409,
                detail="An evaluation is already running.",
            )

        task_id = str(uuid4())

        _job_state.update({
            "task_id": task_id,
            "status": "queued",
            "dataset": request.dataset,
            "started_at": _utc_now(),
            "finished_at": None,
            "error": None,
        })

    background_tasks.add_task(
        _run_evaluation_job,
        task_id,
        request.dataset,
        request.limit,
        request.seed,
    )

    return {
        "status": "queued",
        "task_id": task_id,
        "dataset": request.dataset,
        "message": "Evaluation has been queued.",
    }


@router.get("/status")
def get_evaluation_status():
    """Return the current evaluation job state."""

    with _job_lock:
        return dict(_job_state)


@router.get("/results")
def get_evaluation_results():
    """Return all saved dataset evaluation results."""

    report_path: Path = REPORT_PATH

    if not report_path.exists():
        raise HTTPException(
            status_code=404,
            detail="No evaluation results are available yet.",
        )

    try:
        with report_path.open("r", encoding="utf-8") as file:
            results = json.load(file)

    except (json.JSONDecodeError, OSError):
        logger.exception("Could not read evaluation report")

        raise HTTPException(
            status_code=500,
            detail="Could not read the evaluation report.",
        )

    return {
        "status": "success",
        "results": results,
    }
