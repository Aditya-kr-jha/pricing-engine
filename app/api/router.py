from fastapi import APIRouter

from app.api.routes.categories import router as categories_router
from app.api.routes.elasticity import router as elasticity_router
from app.api.routes.forecast import router as forecast_router
from app.api.routes.optimize import router as optimize_router

api_router = APIRouter()
api_router.include_router(categories_router)
api_router.include_router(elasticity_router)
api_router.include_router(forecast_router)
api_router.include_router(optimize_router)

