from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_optimizer_service
from app.schemas.optimization import OptimizationRequest, OptimizationResponse
from app.services.optimizer_service import OptimizerService

router = APIRouter(tags=["optimization"])


@router.post("/optimize", response_model=OptimizationResponse)
async def optimize_price(
    payload: OptimizationRequest,
    service: OptimizerService = Depends(get_optimizer_service),
) -> OptimizationResponse:
    try:
        return await service.optimize(payload)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

