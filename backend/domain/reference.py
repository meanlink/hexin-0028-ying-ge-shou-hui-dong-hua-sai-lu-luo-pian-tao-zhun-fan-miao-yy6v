import threading

import numpy as np

from core.errors import DomainError
from domain import fiducials, shots

# The frozen baseline never changes until the shot is frozen again, so keep the
# parsed vectors for the life of the process keyed by the freeze timestamp.
_cache = {}
_lock = threading.Lock()


def vectors(conn, code):
    points = conn.execute(
        "SELECT f.* FROM fiducials f JOIN registration_samples s ON s.id=f.sample_id "
        "WHERE s.shot_code=%s AND s.purpose='reference' ORDER BY s.id, f.corner", (code,),
    ).fetchall()
    return [fiducials.vector(points[i:i + 4]) for i in range(0, len(points), 4)]


def frozen_vectors(conn, shot):
    code = shot["shot_code"] if "shot_code" in shot else shot["code"]
    key = (code, shot["frozen_at"])
    with _lock:
        cached = _cache.get(key)
    if cached is not None:
        return cached
    data = vectors(conn, code)
    with _lock:
        if len(_cache) > 64:
            _cache.clear()
        _cache[key] = data
    return data


def freeze(conn, code):
    shot = shots.get(conn, code, lock=True)
    if shot["reference_state"] == "frozen":
        raise DomainError(409, "This shot's reference is already frozen")
    data = vectors(conn, code)
    if len(data) < 6:
        raise DomainError(409, "A reference needs at least six intact frames")
    centered = np.asarray(data) - np.mean(data, axis=0)
    if np.linalg.matrix_rank(centered, tol=1e-8) < 2:
        raise DomainError(409, "Reference must show independent registration motion in two dimensions")
    if np.abs(data).max() > shot["max_adjustment_px"]:
        raise DomainError(409, "Reference includes a fiducial beyond the permitted adjustment")
    return conn.execute(
        "UPDATE shots SET reference_state='frozen',frozen_at=now(),reference_frame_count=%s "
        "WHERE code=%s RETURNING *", (len(data), code),
    ).fetchone()


def describe(conn, code):
    shot = shots.get(conn, code)
    frames = conn.execute(
        "SELECT frame_no,id AS sample_id FROM registration_samples "
        "WHERE shot_code=%s AND purpose='reference' ORDER BY frame_no", (code,),
    ).fetchall()
    return {"shot": shot, "reference_frames": frames}
