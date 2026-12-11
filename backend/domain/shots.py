from core.errors import DomainError


def get(conn, code, *, lock=False):
    query = "SELECT * FROM shots WHERE code=%s" + (" FOR UPDATE" if lock else "")
    row = conn.execute(query, (code,)).fetchone()
    if row is None:
        raise DomainError(404, "Shot was not found")
    return row


def create(conn, entry):
    return conn.execute(
        "INSERT INTO shots(code,label,max_adjustment_px) VALUES (%s,%s,%s) RETURNING *",
        (entry.code, entry.label, entry.max_adjustment_px),
    ).fetchone()


def summary(conn):
    return conn.execute(
        "SELECT s.*, count(t.id) FILTER (WHERE t.state<>'released') AS outstanding_redraws "
        "FROM shots s LEFT JOIN redraw_tickets t ON s.code=t.shot_code GROUP BY s.code ORDER BY s.code"
    ).fetchall()
