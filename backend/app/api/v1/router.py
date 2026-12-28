from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.modules.auth.router import router as auth_router
from app.modules.documents.router import router as documents_router
from app.modules.etl.router import router as etl_router
from app.modules.extraction.router import router as extraction_router
from app.modules.finance.router import router as finance_router
from app.modules.genai.router import router as genai_router
from app.modules.intelligence.router import router as intelligence_router
from app.modules.ml.router import router as ml_router
from app.modules.optimisation.router import router as optimisation_router
from app.modules.tax.router import router as tax_router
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
api_v1_router.include_router(intelligence_router)
api_v1_router.include_router(ml_router)
api_v1_router.include_router(tax_router)
api_v1_router.include_router(optimisation_router)
api_v1_router.include_router(genai_router)
