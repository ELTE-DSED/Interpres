"""
Combined API router for all routes.
"""
from fastapi import APIRouter
from .auth import router as auth_router
from .user import router as user_router
from .pipeline import router as pipeline_router
from .translations import router as translations_router
from .prompts import router as prompts_router
from .utils import router as utils_router

from .auth import router as auth_router
from .user import router as user_router
from .jobs import router as jobs_router
from .pipeline import router as pipeline_router
from .translations import router as translations_router
from .prompts import router as prompts_router
from .utils import router as utils_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(user_router)
router.include_router(jobs_router)
router.include_router(pipeline_router)
router.include_router(translations_router)
router.include_router(prompts_router)
router.include_router(utils_router)
