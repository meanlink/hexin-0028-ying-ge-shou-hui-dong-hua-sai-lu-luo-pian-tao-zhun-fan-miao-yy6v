from core.errors import DomainError
from domain.evaluations import perform


def run(conn, kind, payload):
    if kind != "alignment-check":
        raise DomainError(400, "Unsupported registration job")
    return perform(conn, payload["sample_id"])
