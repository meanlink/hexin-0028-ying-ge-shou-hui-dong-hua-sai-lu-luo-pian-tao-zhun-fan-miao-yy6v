from core.errors import DomainError
from domain import fiducials, shots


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


def detail(conn, sample_id):
    row = find(conn, sample_id)
    result = conn.execute("SELECT * FROM alignment_checks WHERE sample_id=%s", (sample_id,)).fetchone()
    return {**row, "fiducials": fiducials.list_points(conn, sample_id), "check": result}
