"""Background execution and persistence for long-running analyses.

The gap-analysis and workforce-gap-recommendation endpoints can take longer
than the reverse proxy allows (the Tracker API alone can take minutes), so they
run in the background:

* The first request starts the analysis in a worker thread and returns 202.
* Repeating the same request while it runs returns 202 again, with an
  "already in progress" message. No second analysis is started.
* Once it finishes, the result is stored (SQLite) and the same request returns
  it with 200.
* Every request also hashes the Employee Management data the analysis depends
  on (the "fingerprint"). If that data changed (new employees, new skill
  reports, new objectives...), the stored result no longer matches and a new
  analysis is started, even though an older result exists.

A job is identified by ``scope_key`` (endpoint + organization + request
parameters) and ``fingerprint`` (hash of the Employee Management inputs).

The store assumes a single service process (the Docker image runs one uvicorn
worker). Jobs still marked "running" when the process starts are treated as
interrupted and are restarted on the next request.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sqlite3
import tempfile
import threading
import time
from concurrent.futures import Executor, ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from fastapi.encoders import jsonable_encoder

logger = logging.getLogger(__name__)

STATUS_RUNNING = "running"
STATUS_COMPLETED = "completed"
STATUS_FAILED = "failed"


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def stable_hash(value: Any) -> str:
    """Return a deterministic SHA-256 hash for any JSON-serialisable value."""
    encoded = json.dumps(jsonable_encoder(value), sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def default_store_path() -> Path:
    """Resolve where the SQLite store lives.

    ``ANALYSIS_STORE_PATH`` wins. Otherwise use the ``/Data`` volume mounted by
    docker-compose when it is writable, and fall back to the temp directory.
    """
    configured = os.getenv("ANALYSIS_STORE_PATH")
    if configured:
        return Path(configured)
    data_dir = Path("/Data")
    if data_dir.is_dir() and os.access(data_dir, os.W_OK):
        return data_dir / "analysis_jobs.sqlite3"
    return Path(tempfile.gettempdir()) / "organizational_skills_recommender" / "analysis_jobs.sqlite3"


@dataclass
class JobOutcome:
    job_id: str
    status: str
    started_now: bool = False
    data_changed: bool = False
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    started_at: Optional[float] = None
    finished_at: Optional[float] = None
    fingerprint: Optional[str] = None


class AnalysisJobManager:
    """Start analyses in the background and keep their latest results."""

    def __init__(
        self,
        db_path: Optional[Path] = None,
        *,
        executor: Optional[Executor] = None,
        max_workers: Optional[int] = None,
        job_timeout_seconds: Optional[int] = None,
    ) -> None:
        self.db_path = Path(db_path) if db_path else default_store_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.job_timeout_seconds = (
            job_timeout_seconds
            if job_timeout_seconds is not None
            else _env_int("ANALYSIS_JOB_TIMEOUT_SECONDS", 3600)
        )
        self._executor = executor or ThreadPoolExecutor(
            max_workers=max_workers or _env_int("ANALYSIS_MAX_WORKERS", 2),
            thread_name_prefix="analysis-job",
        )
        self._lock = threading.Lock()
        self._init_db()
        self._recover_interrupted_jobs()
        logger.info(f"Analysis job store: {self.db_path}")

    # ------------------------------------------------------------------ db
    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=30)
        connection.row_factory = sqlite3.Row
        return connection

    def _init_db(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS analysis_jobs (
                    job_id TEXT PRIMARY KEY,
                    scope_key TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    organization TEXT,
                    params TEXT,
                    fingerprint TEXT NOT NULL,
                    status TEXT NOT NULL,
                    result TEXT,
                    error TEXT,
                    error_reported INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL,
                    started_at REAL,
                    finished_at REAL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_analysis_jobs_scope ON analysis_jobs(scope_key)"
            )

    def _recover_interrupted_jobs(self) -> None:
        """Jobs left "running" by a previous process will never finish: restart them on demand."""
        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE analysis_jobs
                SET status = ?, error = ?, error_reported = 1, finished_at = ?
                WHERE status = ?
                """,
                (STATUS_FAILED, "Interrupted by a service restart.", time.time(), STATUS_RUNNING),
            )
            if cursor.rowcount:
                logger.warning(f"Marked {cursor.rowcount} interrupted analysis job(s) for restart")

    def _get_row(self, job_id: str) -> Optional[sqlite3.Row]:
        with self._connect() as connection:
            return connection.execute(
                "SELECT * FROM analysis_jobs WHERE job_id = ?", (job_id,)
            ).fetchone()

    def _has_other_completed(self, scope_key: str, job_id: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM analysis_jobs WHERE scope_key = ? AND job_id != ? AND status = ? LIMIT 1",
                (scope_key, job_id, STATUS_COMPLETED),
            ).fetchone()
        return row is not None

    def _mark_error_reported(self, job_id: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE analysis_jobs SET error_reported = 1 WHERE job_id = ?", (job_id,)
            )

    @staticmethod
    def _outcome_from_row(row: sqlite3.Row, **extra: Any) -> JobOutcome:
        result = json.loads(row["result"]) if row["result"] else None
        return JobOutcome(
            job_id=row["job_id"],
            status=row["status"],
            result=result,
            error=row["error"],
            started_at=row["started_at"],
            finished_at=row["finished_at"],
            fingerprint=row["fingerprint"],
            **extra,
        )

    # ------------------------------------------------------------- public
    def get_or_start(
        self,
        *,
        kind: str,
        organization: str,
        params: Dict[str, Any],
        fingerprint_source: Any,
        runner: Callable[[], Dict[str, Any]],
    ) -> JobOutcome:
        """Return the stored result, the running job, or start a new job.

        ``fingerprint_source`` is the Employee Management data the analysis
        uses. When it changes, the job id changes and a fresh analysis starts.
        """
        scope_key = stable_hash({"kind": kind, "organization": organization, "params": params})
        fingerprint = stable_hash(fingerprint_source)
        job_id = stable_hash({"scope": scope_key, "fingerprint": fingerprint})[:32]
        now = time.time()

        with self._lock:
            row = self._get_row(job_id)
            if row is not None:
                status = row["status"]
                if status == STATUS_COMPLETED:
                    return self._outcome_from_row(row)
                if status == STATUS_RUNNING and now - (row["started_at"] or 0) < self.job_timeout_seconds:
                    return self._outcome_from_row(row)
                if status == STATUS_FAILED and not row["error_reported"]:
                    # Report the failure once; the next identical request retries.
                    self._mark_error_reported(job_id)
                    return self._outcome_from_row(row)
                if status == STATUS_RUNNING:
                    logger.warning(f"Analysis job {job_id} exceeded {self.job_timeout_seconds}s, restarting it")

            data_changed = self._has_other_completed(scope_key, job_id)
            with self._connect() as connection:
                connection.execute(
                    """
                    INSERT INTO analysis_jobs (
                        job_id, scope_key, kind, organization, params, fingerprint,
                        status, result, error, error_reported, created_at, started_at, finished_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, NULL, 0, ?, ?, NULL)
                    ON CONFLICT(job_id) DO UPDATE SET
                        status = excluded.status,
                        result = NULL,
                        error = NULL,
                        error_reported = 0,
                        started_at = excluded.started_at,
                        finished_at = NULL
                    """,
                    (
                        job_id,
                        scope_key,
                        kind,
                        organization,
                        json.dumps(jsonable_encoder(params), sort_keys=True, default=str),
                        fingerprint,
                        STATUS_RUNNING,
                        now,
                        now,
                    ),
                )

        logger.info(
            f"Starting {kind} job {job_id} for organization '{organization}' "
            f"(fingerprint {fingerprint[:12]}, data_changed={data_changed})"
        )
        self._executor.submit(self._run, job_id, scope_key, now, runner)

        # With an inline executor (tests) the job may already be done.
        row = self._get_row(job_id)
        if row is not None and row["status"] == STATUS_FAILED:
            self._mark_error_reported(job_id)
        return self._outcome_from_row(row, started_now=True, data_changed=data_changed)

    def _run(
        self,
        job_id: str,
        scope_key: str,
        started_at: float,
        runner: Callable[[], Dict[str, Any]],
    ) -> None:
        try:
            result = runner()
            encoded = json.dumps(jsonable_encoder(result), default=str)
        except Exception as exc:  # noqa: BLE001 - every failure must be recorded
            logger.exception(f"Analysis job {job_id} failed")
            with self._connect() as connection:
                connection.execute(
                    """
                    UPDATE analysis_jobs SET status = ?, error = ?, error_reported = 0, finished_at = ?
                    WHERE job_id = ? AND started_at = ?
                    """,
                    (STATUS_FAILED, str(exc)[:2000] or exc.__class__.__name__, time.time(), job_id, started_at),
                )
            return

        finished_at = time.time()
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE analysis_jobs SET status = ?, result = ?, error = NULL, finished_at = ?
                WHERE job_id = ? AND started_at = ?
                """,
                (STATUS_COMPLETED, encoded, finished_at, job_id, started_at),
            )
            # Older results for the same request are now outdated: drop them,
            # but never touch a job that is still running or newer than this one.
            connection.execute(
                """
                DELETE FROM analysis_jobs
                WHERE scope_key = ? AND job_id != ? AND status != ? AND COALESCE(started_at, 0) < ?
                """,
                (scope_key, job_id, STATUS_RUNNING, started_at),
            )
        logger.info(f"Analysis job {job_id} completed in {finished_at - started_at:.1f}s")


_manager: Optional[AnalysisJobManager] = None
_manager_lock = threading.Lock()


def get_job_manager() -> AnalysisJobManager:
    global _manager
    with _manager_lock:
        if _manager is None:
            _manager = AnalysisJobManager()
        return _manager


def set_job_manager(manager: Optional[AnalysisJobManager]) -> None:
    """Replace the process-wide manager (used by tests)."""
    global _manager
    with _manager_lock:
        _manager = manager
