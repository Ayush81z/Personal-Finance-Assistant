from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.modules.auth.router import router as auth_router
from app.modules.documents.router import router as documents_router
from app.modules.etl.router import router as etl_router
from app.modules.extraction.router import router as extraction_router
from app.modules.finance.router import router as finance_router
from app.modules.imports.router import router as imports_router
from app.modules.intelligence.router import router as intelligence_router
from app.modules.twin.router import router as twin_router
from app.modules.users.router import router as users_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(finance_router)
api_v1_router.include_router(twin_router)
api_v1_router.include_router(documents_router)
api_v1_router.include_router(extraction_router)
api_v1_router.include_router(etl_router)
api_v1_router.include_router(imports_router)
api_v1_router.include_router(intelligence_router)
