from core.errors import DomainError
from domain import captures, shots

# One pass lifts one corner.  The southeast corner is peeled first: its paint
# cracks once it dries, so it cannot wait.  The northwest corner continues the
# next frame's contour and is lifted on the following pass, once that contour
# is at hand.  The same order settles any other tie.
CORNER_PRIORITY = ("se", "nw", "sw", "ne")


def _plan(corners):
    remaining = [corner for corner in CORNER_PRIORITY if corner in corners]
    current = remaining[0] if remaining else None
    following = remaining[1] if len(remaining) > 1 else None
    return remaining, current, following


def present(row):
    """Serialise a ticket with an explicit plan for this pass and the next."""
    if row is None:
        return None
    ticket = dict(row)
    ticket["corner_plan"] = {
        "this_pass": row["current_corner"],
        "next_pass": row["next_corner"],
        "pending": list(row["pending_corners"]),
        "resolved": list(row["resolved_corners"]),
    }
    return ticket


def detail(conn, ticket_id):
    row = conn.execute("SELECT * FROM redraw_tickets WHERE id=%s", (ticket_id,)).fetchone()
    if row is None:
        raise DomainError(404, "Redraw ticket was not found")
    return row


def describe(conn, ticket_id):
    return present(detail(conn, ticket_id))


def list_tickets(conn, code):
    shots.get(conn, code)
    rows = conn.execute(
        "SELECT * FROM redraw_tickets WHERE shot_code=%s ORDER BY id", (code,)
    ).fetchall()
    return [present(row) for row in rows]


def for_sample(conn, sample):
    return conn.execute(
        "SELECT * FROM redraw_tickets WHERE shot_code=%s AND frame_no=%s",
        (sample["shot_code"], sample["frame_no"]),
    ).fetchone()


def add_revision(conn, ticket_id, body):
    ticket = detail(conn, ticket_id)
    shots.get(conn, ticket["shot_code"], lock=True)
    ticket = conn.execute(
        "SELECT * FROM redraw_tickets WHERE id=%s FOR UPDATE", (ticket_id,)
    ).fetchone()
    if ticket["state"] != "open":
        raise DomainError(409, "Only an open redraw ticket may accept a revision")
    original = captures.find(conn, ticket["latest_sample_id"])
    if original["revision"] >= 10:
        raise DomainError(409, "This frame exceeded its revision limit")
    sample = captures.insert(
        conn, ticket["shot_code"], ticket["frame_no"], "redraw",
        [point.model_dump() for point in body.points], revision=original["revision"] + 1,
    )
    # The work order for this pass names the corner to lift now and the one
    # held over; both travel with the revision as it goes back for a recheck.
    conn.execute(
        "UPDATE redraw_tickets SET state='awaiting_recheck',latest_sample_id=%s WHERE id=%s",
        (sample["id"], ticket_id),
    )
    return sample


def apply_check(conn, sample, passed, warped_corners):
    if sample["purpose"] == "redraw":
        ticket = conn.execute(
            "SELECT * FROM redraw_tickets WHERE latest_sample_id=%s FOR UPDATE", (sample["id"],)
        ).fetchone()
        if ticket is None or ticket["state"] != "awaiting_recheck":
            raise DomainError(409, "Redraw sample no longer matches its ticket")
        already = list(ticket["resolved_corners"])
        pending = list(ticket["pending_corners"])
        if passed:
            resolved = [c for c in CORNER_PRIORITY if c in set(already) | set(pending)]
            conn.execute(
                "UPDATE redraw_tickets SET state='released',released_at=now(),pending_corners='{}',"
                "resolved_corners=%s,current_corner=NULL,next_corner=NULL WHERE id=%s",
                (resolved, ticket["id"]),
            )
        else:
            warped = set(warped_corners)
            # A corner leaves the plan only once a recheck no longer flags it;
            # a corner that regresses returns to the plan.
            resolved = [c for c in CORNER_PRIORITY if c in (set(already) | set(pending)) - warped]
            remaining = [c for c in CORNER_PRIORITY if c in warped]
            remaining, current, following = _plan(remaining)
            conn.execute(
                "UPDATE redraw_tickets SET state='open',released_at=NULL,pending_corners=%s,"
                "resolved_corners=%s,current_corner=%s,next_corner=%s WHERE id=%s",
                (remaining, resolved, current, following, ticket["id"]),
            )
        return ticket["id"]
    if not passed:
        remaining, current, following = _plan(warped_corners)
        return conn.execute(
            "INSERT INTO redraw_tickets(shot_code,frame_no,opened_sample_id,latest_sample_id,"
            "pending_corners,resolved_corners,current_corner,next_corner) "
            "VALUES (%s,%s,%s,%s,%s,'{}',%s,%s) RETURNING id",
            (sample["shot_code"], sample["frame_no"], sample["id"], sample["id"],
             remaining, current, following),
        ).fetchone()["id"]
    return None
