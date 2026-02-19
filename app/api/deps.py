from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.repositories.pricing_repository import PricingRepository
from app.services.elasticity_service import ElasticityService
from app.services.forecast_service import ForecastService
from app.services.optimizer_service import OptimizerService


def get_pricing_repository(session: AsyncSession = Depends(get_db_session)) -> PricingRepository:
    return PricingRepository(session)


def get_elasticity_service(repository: PricingRepository = Depends(get_pricing_repository)) -> ElasticityService:
    return ElasticityService(repository=repository)


def get_forecast_service(request: Request) -> ForecastService:
    return request.app.state.forecast_service


def get_optimizer_service(request: Request) -> OptimizerService:
    return request.app.state.optimizer_service

