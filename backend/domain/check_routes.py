from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import captures, evaluations, redraws
from domain.contracts import FourCorners, ShotCode

router = APIRouter(tags=["Alignment and redraw"])


@router.get("/captures/{sample_id}")
def detail(sample_id: int, _user=Depends(allow())):
    with transaction() as conn:
        return captures.detail(conn, sample_id)


@router.post("/captures/{sample_id}/check", status_code=202)
def check(sample_id: int, _user=Depends(allow("admin", "operator"))):
    with transaction() as conn:
        return evaluations.request_check(conn, sample_id)


@router.get("/shots/{code}/redraws")
def redraw_queue(code: ShotCode, _user=Depends(allow())):
    with transaction() as conn:
        return {"shot": code, "tickets": redraws.list_tickets(conn, code)}


@router.get("/redraws/{ticket_id}")
def ticket(ticket_id: int, _user=Depends(allow())):
    with transaction() as conn:
        return redraws.describe(conn, ticket_id)


@router.post("/redraws/{ticket_id}/capture", status_code=201)
def revision(ticket_id: int, body: FourCorners, _user=Depends(allow("admin", "operator"))):
    with transaction() as conn:
        return redraws.add_revision(conn, ticket_id, body)
