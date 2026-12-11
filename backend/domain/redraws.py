from core.errors import DomainError
from domain import captures, shots


def detail(conn, ticket_id):
    row = conn.execute("SELECT * FROM redraw_tickets WHERE id=%s", (ticket_id,)).fetchone()
    if row is None:
        raise DomainError(404, "Redraw ticket was not found")
    return row


def list_tickets(conn, code):
    shots.get(conn, code)
    return conn.execute("SELECT * FROM redraw_tickets WHERE shot_code=%s ORDER BY id", (code,)).fetchall()


def add_revision(conn, ticket_id, body):
    ticket = detail(conn, ticket_id)
    shots.get(conn, ticket["shot_code"], lock=True)
    ticket = detail(conn, ticket_id)
    if ticket["state"] != "open":
        raise DomainError(409, "Only an open redraw ticket may accept a revision")
    original = captures.find(conn, ticket["latest_sample_id"])
    if original["revision"] >= 10:
        raise DomainError(409, "This frame exceeded its revision limit")
    sample = captures.insert(
        conn, ticket["shot_code"], ticket["frame_no"], "redraw",
        [point.model_dump() for point in body.points], revision=original["revision"] + 1,
    )
    conn.execute("UPDATE redraw_tickets SET state='awaiting_recheck',latest_sample_id=%s WHERE id=%s",
                 (sample["id"], ticket_id))
    return sample


def apply_check(conn, sample, passed):
    if sample["purpose"] == "redraw":
        state = "released" if passed else "open"
        row = conn.execute(
            "UPDATE redraw_tickets SET state=%s,released_at=CASE WHEN %s THEN now() END "
            "WHERE latest_sample_id=%s AND state='awaiting_recheck' RETURNING id",
            (state, passed, sample["id"]),
        ).fetchone()
        if row is None:
            raise DomainError(409, "Redraw sample no longer matches its ticket")
        return row["id"]
    if not passed:
        return conn.execute(
            "INSERT INTO redraw_tickets(shot_code,frame_no,opened_sample_id,latest_sample_id) "
            "VALUES (%s,%s,%s,%s) RETURNING id",
            (sample["shot_code"], sample["frame_no"], sample["id"], sample["id"]),
        ).fetchone()["id"]
    return None
