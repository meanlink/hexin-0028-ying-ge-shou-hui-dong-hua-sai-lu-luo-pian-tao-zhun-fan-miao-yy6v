CORNERS = ("nw", "ne", "sw", "se")


def vector(rows):
    # Accept either DB rows or the JSON objects the aggregate query returns.
    by_corner = {r["corner"]: (r["x_error_px"], r["y_error_px"]) for r in rows}
    return [value for name in CORNERS for value in by_corner[name]]


def list_points(conn, sample_id):
    return conn.execute(
        "SELECT corner,x_error_px,y_error_px FROM fiducials WHERE sample_id=%s ORDER BY corner",
        (sample_id,),
    ).fetchall()


def record(conn, sample_id, points):
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO fiducials(sample_id,corner,x_error_px,y_error_px) VALUES (%s,%s,%s,%s)",
            [(sample_id, p["corner"], p["x_error_px"], p["y_error_px"]) for p in points],
        )
