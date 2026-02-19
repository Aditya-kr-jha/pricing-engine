from fastapi import APIRouter, Depends

from app.api.deps import get_pricing_repository
from app.repositories.pricing_repository import PricingRepository

router = APIRouter(tags=["categories"])


@router.get("/categories", response_model=list[str])
async def list_categories(repository: PricingRepository = Depends(get_pricing_repository)) -> list[str]:
    return await repository.get_available_categories()

