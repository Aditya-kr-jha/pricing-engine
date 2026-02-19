from pydantic import BaseModel, Field


class ElasticityRequest(BaseModel):
    category: str = Field(min_length=1, max_length=100)


class ElasticityResult(BaseModel):
    category: str
    observations: int = Field(ge=0)
    own_price_elasticity: float
    cross_price_elasticity: float
    p_values: dict[str, float]
    r_squared: float = Field(ge=0, le=1)
    is_price_elastic: bool
    interpretation: str


class ElasticityResponse(BaseModel):
    result: ElasticityResult

