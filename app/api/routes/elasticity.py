from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_elasticity_service
from app.schemas.elasticity import ElasticityResponse
from app.services.elasticity_service import ElasticityService

router = APIRouter(tags=["elasticity"])


@router.get("/elasticity/{category}", response_model=ElasticityResponse)
async def get_elasticity(
    category: str,
    service: ElasticityService = Depends(get_elasticity_service),
) -> ElasticityResponse:
    try:
        result = await service.estimate_category_elasticity(category)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return ElasticityResponse(result=result)

