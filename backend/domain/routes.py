from fastapi import APIRouter

from domain.check_routes import router as alignment
from domain.shot_routes import router as reference

router = APIRouter()
router.include_router(reference)
router.include_router(alignment)
