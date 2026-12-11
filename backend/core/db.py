import queue
import threading
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from core.config import DATABASE_URL

# A process-wide pool of warm connections.  The endpoints are synchronous and
# run on a thread pool, so a connection is checked out for the duration of one
# `transaction()` block and returned afterwards.  Requests then spend their
# budget on the work instead of on a fresh TCP handshake and startup exchange.
_MAX_IDLE = 64
_idle = queue.LifoQueue()
_lock = threading.Lock()
_created = 0


def _connect():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=5)


def _borrow():
    global _created
    while True:
        try:
            conn = _idle.get_nowait()
        except queue.Empty:
            with _lock:
                if _created < _MAX_IDLE:
                    _created += 1
                    return _connect()
            # At capacity: wait for a connection to come back.
            conn = _idle.get(timeout=5)
        if not conn.closed and not conn.broken:
            return conn
        try:
            conn.close()
        except Exception:
            pass
        with _lock:
            _created -= 1


def _release(conn):
    global _created
    if conn.closed or conn.broken:
        with _lock:
            _created -= 1
        try:
            conn.close()
        except Exception:
            pass
        return
    try:
        conn.rollback()
    except Exception:
        with _lock:
            _created -= 1
        try:
            conn.close()
        except Exception:
            pass
        return
    _idle.put(conn)


@contextmanager
def transaction():
    conn = _borrow()
    try:
        yield conn
    except BaseException:
        try:
            conn.rollback()
        except Exception:
            pass
        _release(conn)
        raise
    else:
        try:
            conn.commit()
        except Exception:
            _release(conn)
            raise
        _release(conn)
