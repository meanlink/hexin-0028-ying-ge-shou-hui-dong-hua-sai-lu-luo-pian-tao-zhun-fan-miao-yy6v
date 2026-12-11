from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import captures, reference, shots
from domain.contracts import InitialCapture, ShotCode, ShotEntry

router = APIRouter(tags=["Shot reference"])


@router.get("/shots")
def list_shots(_user=Depends(allow())):
    with transaction() as conn:
        return {"shots": shots.summary(conn)}


@router.post("/shots", status_code=201)
def add_shot(body: ShotEntry, _user=Depends(allow("admin"))):
    with transaction() as conn:
        return shots.create(conn, body)


@router.get("/shots/{code}/reference")
def get_reference(code: ShotCode, _user=Depends(allow())):
    with transaction() as conn:
        return reference.describe(conn, code)


@router.post("/shots/{code}/reference/freeze")
def freeze(code: ShotCode, _user=Depends(allow("admin"))):
    with transaction() as conn:
        return reference.freeze(conn, code)


@router.post("/shots/{code}/captures", status_code=201)
def record(code: ShotCode, body: InitialCapture, _user=Depends(allow("admin", "operator"))):
    with transaction() as conn:
        return captures.initial(conn, code, body)
