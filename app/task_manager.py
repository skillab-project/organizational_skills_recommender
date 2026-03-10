"""
In-memory async task manager for gap analysis operations.

Tasks are stored in a dict keyed by task_id. A background thread pool
runs the actual analysis work so FastAPI can return the task_id immediately.
"""
from __future__ import annotations

import logging
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from enum import Enum
from threading import Lock
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger(__name__)

_MAX_WORKERS = int(os.getenv("ANALYSIS_MAX_WORKERS", "3"))


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"


class _Task:
    __slots__ = (
        "task_id", "analysis_type", "status", "progress",
        "result_data", "error_message",
        "created_at", "started_at", "completed_at",
        "meta",
    )

    def __init__(self, task_id: str, analysis_type: str, meta: Optional[Dict] = None):
        self.task_id = task_id
        self.analysis_type = analysis_type
        self.status = TaskStatus.PENDING
        self.progress: Optional[float] = 0.0
        self.result_data: Optional[Dict] = None
        self.error_message: Optional[str] = None
        self.created_at = datetime.now(timezone.utc).isoformat()
        self.started_at: Optional[str] = None
        self.completed_at: Optional[str] = None
        self.meta = meta or {}

    def to_status_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "status": self.status.value,
            "analysis_type": self.analysis_type,
            "progress": self.progress,
            "error_message": self.error_message,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
        }

    def to_results_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "status": self.status.value,
            "analysis_type": self.analysis_type,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
            **(self.result_data or {}),
        }


_lock = Lock()
_tasks: Dict[str, _Task] = {}
_pool = ThreadPoolExecutor(max_workers=_MAX_WORKERS)


def _generate_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:16]}"


def submit_task(
    analysis_type: str,
    fn: Callable[..., Dict],
    *args: Any,
    meta: Optional[Dict] = None,
    **kwargs: Any,
) -> str:
    """
    Create a task record, submit *fn* to the thread pool, and return the task_id.

    *fn* must accept ``task_id`` as first positional arg and return a result dict.
    On success the dict is stored in ``task.result_data``.
    """
    task_id = _generate_id(analysis_type)
    task = _Task(task_id, analysis_type, meta=meta)

    with _lock:
        _tasks[task_id] = task

    def _run():
        task.status = TaskStatus.RUNNING
        task.started_at = datetime.now(timezone.utc).isoformat()
        try:
            result = fn(task_id, *args, **kwargs)
            task.result_data = result
            task.status = TaskStatus.SUCCESS
            task.progress = 100.0
            logger.info("Task %s completed successfully", task_id)
        except Exception as exc:  # noqa: BLE001
            task.status = TaskStatus.FAILURE
            task.error_message = str(exc)
            logger.exception("Task %s failed", task_id)
        finally:
            task.completed_at = datetime.now(timezone.utc).isoformat()

    _pool.submit(_run)
    logger.info("Submitted task %s (%s)", task_id, analysis_type)
    return task_id


def get_status(task_id: str) -> Dict[str, Any]:
    with _lock:
        task = _tasks.get(task_id)
    if task is None:
        raise KeyError(f"Task {task_id} not found")
    return task.to_status_dict()


def get_results(task_id: str) -> Dict[str, Any]:
    with _lock:
        task = _tasks.get(task_id)
    if task is None:
        raise KeyError(f"Task {task_id} not found")
    if task.status != TaskStatus.SUCCESS:
        raise ValueError(
            f"Task {task_id} is not completed. Current status: {task.status.value}"
        )
    return task.to_results_dict()


def update_progress(task_id: str, progress: float) -> None:
    """Allow analysis functions to report incremental progress."""
    with _lock:
        task = _tasks.get(task_id)
    if task:
        task.progress = min(progress, 99.9)
