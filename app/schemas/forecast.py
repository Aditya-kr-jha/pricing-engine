from pydantic import BaseModel, Field


class ForecastInput(BaseModel):
    price: float = Field(gt=0)
    competitor_price: float = Field(gt=0)
    seasonality_index: float = Field(gt=0)
    inventory_level: float = Field(gt=0)


class ForecastRequest(BaseModel):
    category: str = Field(min_length=1, max_length=100)
    inputs: ForecastInput


class ErrorRange(BaseModel):
    lower: float = Field(ge=0)
    upper: float = Field(ge=0)


class ForecastResponse(BaseModel):
    category: str
    predicted_demand: float = Field(ge=0)
    expected_error_range: ErrorRange
    mape: float = Field(ge=0)
    model_version: str

