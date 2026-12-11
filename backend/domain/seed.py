from domain.captures import insert
from domain.fiducials import CORNERS
from domain.shots import get


def points(x, y):
    return [{"corner": corner, "x_error_px": x, "y_error_px": y} for corner in CORNERS]


def seed(conn):
    conn.execute(
        "INSERT INTO shots(code,label,max_adjustment_px) VALUES ('CELL-17','纸鸢掠过屋瓦',3) ON CONFLICT DO NOTHING"
    )
    if get(conn, "CELL-17", lock=True)["reference_state"] != "collecting":
        return
    data = [(-1, -0.5), (1, 0.5), (0.3, -0.6), (0.6, 0.8), (-0.5, 1), (-1, 0.75), (0.7, -0.1)]
    for frame, (x, y) in enumerate(data, 41):
        exists = conn.execute(
            "SELECT 1 FROM registration_samples WHERE shot_code='CELL-17' AND frame_no=%s AND revision=1", (frame,),
        ).fetchone()
        if exists is None:
            insert(conn, "CELL-17", frame, "reference", points(x, y))
