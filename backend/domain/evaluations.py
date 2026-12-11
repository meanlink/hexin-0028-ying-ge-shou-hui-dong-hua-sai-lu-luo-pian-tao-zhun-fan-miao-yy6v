from core.errors import DomainError
from core.jobs import enqueue
from domain import captures, fiducials, pca_alignment, redraws, reference, shots


def request_check(conn, sample_id):
    sample = captures.find(conn, sample_id)
    shot = shots.get(conn, sample["shot_code"], lock=True)
    sample = captures.find(conn, sample_id)
    if sample["state"] != "pending" or shot["reference_state"] != "frozen":
        raise DomainError(409, "Only a pending capture for a frozen reference can be checked")
    job = enqueue(conn, "alignment-check", {"sample_id": sample_id})
    conn.execute("UPDATE registration_samples SET state='queued',job_id=%s WHERE id=%s", (job["id"], sample_id))
    return job


def perform(conn, sample_id):
    sample = captures.find(conn, sample_id)
    shot = shots.get(conn, sample["shot_code"], lock=True)
    sample = captures.find(conn, sample_id)
    if sample["state"] != "queued" or shot["reference_state"] != "frozen":
        raise DomainError(409, "Capture no longer awaits the alignment check")
    baseline = reference.vectors(conn, shot["code"])
    if len(baseline) != shot["reference_frame_count"]:
        raise DomainError(409, "Frozen reference membership changed")
    sample_vector = fiducials.vector(fiducials.list_points(conn, sample_id))
    result = pca_alignment.score(baseline, sample_vector, shot["max_adjustment_px"])
    conn.execute(
        "INSERT INTO alignment_checks(sample_id,residual_px,residual_limit_px,adjustment_px,principal_variance,cause,worst_corner) "
        "VALUES (%(sample_id)s,%(residual_px)s,%(residual_limit_px)s,%(adjustment_px)s,%(principal_variance)s,%(cause)s,%(worst_corner)s)",
        {"sample_id": sample_id, **result},
    )
    passed = result["cause"] == "in_tolerance"
    state = "accepted" if passed else "needs_redraw"
    conn.execute("UPDATE registration_samples SET state=%s WHERE id=%s", (state, sample_id))
    ticket_id = redraws.apply_check(conn, sample, passed)
    return {"sample_id": sample_id, "state": state, "ticket_id": ticket_id, **result}
