from core.errors import DomainError
from domain import fiducials, redraws, shots


def find(conn, sample_id):
    row = conn.execute("SELECT * FROM registration_samples WHERE id=%s", (sample_id,)).fetchone()
    if row is None:
        raise DomainError(404, "Registration capture was not found")
    return row


def insert(conn, code, frame, purpose, points, *, revision=1):
    state = "reference" if purpose == "reference" else "pending"
    row = conn.execute(
        "INSERT INTO registration_samples(shot_code,frame_no,revision,purpose,state) "
        "VALUES (%s,%s,%s,%s,%s) RETURNING *", (code, frame, revision, purpose, state),
    ).fetchone()
    fiducials.record(conn, row["id"], points)
    return row


def initial(conn, code, body):
    shot = shots.get(conn, code, lock=True)
    purpose = body.purpose
    if purpose == "reference":
        if shot["reference_state"] == "frozen":
            raise DomainError(409, "Frozen reference cannot admit new fiducials")
        count = conn.execute(
            "SELECT count(*) AS total FROM registration_samples WHERE shot_code=%s AND purpose='reference'",
            (code,),
        ).fetchone()["total"]
        if count == 60:
            raise DomainError(409, "Reference capacity is sixty frames")
    elif shot["reference_state"] != "frozen":
        raise DomainError(409, "Freeze this shot's reference before recording an inspection")
    return insert(conn, code, body.frame_no, purpose, [p.model_dump() for p in body.points])


DETAIL_QUERY = (
    "SELECT s.*, "
    "       to_jsonb(c) AS check, "
    "       to_jsonb(t) AS redraw_ticket, "
    "       (SELECT jsonb_agg(to_jsonb(f) ORDER BY f.corner) FROM fiducials f WHERE f.sample_id=s.id) AS fiducials "
    "FROM registration_samples s "
    "LEFT JOIN alignment_checks c ON c.sample_id=s.id "
    "LEFT JOIN redraw_tickets t ON t.shot_code=s.shot_code AND t.frame_no=s.frame_no "
    "WHERE s.id=%s"
)


def detail(conn, sample_id):
    row = conn.execute(DETAIL_QUERY, (sample_id,)).fetchone()
    if row is None:
        raise DomainError(404, "Registration capture was not found")
    check = row.pop("check")
    ticket = row.pop("redraw_ticket")
    points = row.pop("fiducials") or []
    return {**row, "fiducials": points, "check": check,
            "redraw_ticket": redraws.present(ticket) if ticket else None}
