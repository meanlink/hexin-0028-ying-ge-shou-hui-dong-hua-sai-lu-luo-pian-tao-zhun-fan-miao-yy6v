import logging

from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain import fiducials, pca_alignment, redraws, reference

log = logging.getLogger(__name__)

FRAME_QUERY = (
    "SELECT s.id, s.shot_code, s.frame_no, s.revision, s.purpose, s.state, s.job_id, "
    "       sh.reference_state, sh.reference_frame_count, sh.frozen_at, sh.max_adjustment_px, "
    "       (SELECT jsonb_agg(jsonb_build_object('corner',f.corner,'x_error_px',f.x_error_px,"
    "                          'y_error_px',f.y_error_px) ORDER BY f.corner) "
    "          FROM fiducials f WHERE f.sample_id=s.id) AS points "
    "FROM registration_samples s JOIN shots sh ON sh.code=s.shot_code "
    "WHERE s.id=%s"
)


def _frame(conn, sample_id):
    return conn.execute(FRAME_QUERY + " FOR UPDATE OF s, sh", (sample_id,)).fetchone()


def request_check(conn, sample_id):
    # One round trip takes the frame and shot locks together: two inspectors
    # submitting the same capture at once are serialised here, and the second
    # one below sees the job the first already dispatched.
    sample = _frame(conn, sample_id)
    if sample is None:
        raise DomainError(404, "Registration capture was not found")
    if sample["reference_state"] != "frozen":
        raise DomainError(409, "Only a pending capture for a frozen reference can be checked")
    if sample["state"] != "pending":
        # A repeated submission (two inspectors, or a retry after a handover)
        # joins the job already dispatched for this capture, verdict and ticket
        # included, instead of opening a second assignment.
        if sample["job_id"] is not None:
            job = conn.execute(
                "SELECT id, kind, status, result, error FROM jobs WHERE id=%s", (sample["job_id"],)
            ).fetchone()
            if job is not None:
                return job
        raise DomainError(409, "Only a pending capture for a frozen reference can be checked")
    job = conn.execute(
        "WITH queued AS ("
        "  INSERT INTO jobs(kind,payload) VALUES ('alignment-check',%s) RETURNING id,kind,status"
        ") UPDATE registration_samples s SET state='queued',job_id=queued.id FROM queued "
        "WHERE s.id=%s RETURNING queued.id,queued.kind,queued.status",
        (Jsonb({"sample_id": sample_id}), sample_id),
    ).fetchone()
    # The check runs inline while the submission is still open, so the verdict
    # and the frame's ticket are readable as soon as the caller returns.  If it
    # cannot run here, the queued job stays behind for the worker.
    try:
        with conn.transaction():
            result = _evaluate(conn, sample)
            conn.execute(
                "UPDATE jobs SET status='succeeded', result=%s, completed_at=now() WHERE id=%s",
                (Jsonb(result), job["id"]),
            )
    except Exception:
        log.exception("Inline alignment check for sample %s failed", sample_id)
        return job
    return {"id": job["id"], "kind": job["kind"], "status": "succeeded",
            "result": result, "error": None}


def perform(conn, sample_id):
    """Run a queued alignment check (used by the worker and by duplicates)."""
    sample = _frame(conn, sample_id)
    if sample is None:
        raise DomainError(404, "Registration capture was not found")
    if sample["reference_state"] != "frozen":
        raise DomainError(409, "Capture no longer awaits the alignment check")
    if sample["state"] in ("accepted", "needs_redraw"):
        # The check already landed; a duplicate delivery reports its outcome
        # instead of evaluating (and opening a ticket) a second time.
        existing = conn.execute(
            "SELECT * FROM alignment_checks WHERE sample_id=%s", (sample_id,)
        ).fetchone()
        if existing is None:
            raise DomainError(409, "Capture no longer awaits the alignment check")
        ticket = redraws.for_sample(conn, sample)
        return {"sample_id": sample_id, "state": sample["state"],
                "ticket_id": ticket["id"] if ticket else None,
                "warped_corners": list(existing["warped_corners"]),
                **{key: existing[key] for key in (
                    "residual_px", "residual_limit_px", "adjustment_px",
                    "principal_variance", "cause", "worst_corner",
                )}}
    if sample["state"] != "queued":
        raise DomainError(409, "Capture no longer awaits the alignment check")
    return _evaluate(conn, sample)


def _evaluate(conn, sample):
    baseline = reference.frozen_vectors(conn, sample)
    if len(baseline) != sample["reference_frame_count"]:
        raise DomainError(409, "Frozen reference membership changed")
    sample_vector = fiducials.vector(sample["points"])
    result = pca_alignment.score(
        baseline, sample_vector, sample["max_adjustment_px"],
        cache_key=(sample["shot_code"], sample["frozen_at"]),
    )
    passed = result["cause"] == "in_tolerance"
    state = "accepted" if passed else "needs_redraw"
    conn.execute(
        "WITH recorded AS ("
        "  INSERT INTO alignment_checks(sample_id,residual_px,residual_limit_px,adjustment_px,"
        "    principal_variance,cause,worst_corner,warped_corners) "
        "  VALUES (%(sample_id)s,%(residual_px)s,%(residual_limit_px)s,%(adjustment_px)s,"
        "    %(principal_variance)s,%(cause)s,%(worst_corner)s,%(warped_corners)s)"
        ") UPDATE registration_samples SET state=%(state)s WHERE id=%(sample_id)s",
        {"sample_id": sample["id"], "state": state, **result},
    )
    ticket_id = redraws.apply_check(conn, sample, passed, result["warped_corners"])
    return {"sample_id": sample["id"], "state": state, "ticket_id": ticket_id, **result}
