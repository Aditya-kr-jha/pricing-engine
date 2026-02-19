from pydantic import BaseModel, Field


class OptimizationRequest(BaseModel):
    category: str = Field(min_length=1, max_length=100)
    cost: float = Field(gt=0)
    current_price: float = Field(gt=0)
    competitor_price: float = Field(gt=0)
    seasonality_index: float = Field(default=1.0, gt=0)
    inventory_level: float = Field(default=100.0, gt=0)
    match_rate: float = Field(default=0.6, ge=0, le=1)


class OptimizationResponse(BaseModel):
    category: str
    naive_price: float = Field(gt=0)
    naive_profit: float
    strategic_price: float = Field(gt=0)
    strategic_profit: float
    projected_profit_uplift: float
    delta_profit: float
    assumptions: dict[str, float | str]

