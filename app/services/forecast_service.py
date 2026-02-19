import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import xgboost as xgb
from anyio import to_thread

from app.core.config import Settings
from app.schemas.forecast import ErrorRange, ForecastInput, ForecastResponse


def _category_slug(category: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", category.lower()).strip("_")


@dataclass(slots=True)
class ForecastService:
    settings: Settings
    _model_cache: dict[str, xgb.XGBRegressor] = field(default_factory=dict)
    _metadata_cache: dict[str, dict] = field(default_factory=dict)

    async def predict_demand(self, category: str, inputs: ForecastInput) -> ForecastResponse:
        return await to_thread.run_sync(self._predict_demand_sync, category, inputs)

    def predict_demand_value(self, category: str, inputs: ForecastInput) -> tuple[float, float, str]:
        model, metadata = self._load_assets(category)
        feature_values = np.array(
            [[inputs.price, inputs.competitor_price, inputs.seasonality_index, inputs.inventory_level]],
            dtype=float,
        )
        predicted = max(float(model.predict(feature_values)[0]), 0.0)
        mape = float(metadata.get("mape", 0.15))
        model_version = str(metadata.get("trained_at", "unknown"))
        return predicted, mape, model_version

    def _predict_demand_sync(self, category: str, inputs: ForecastInput) -> ForecastResponse:
        predicted, mape, model_version = self.predict_demand_value(category, inputs)
        lower = max(predicted * (1 - mape), 0.0)
        upper = max(predicted * (1 + mape), 0.0)
        return ForecastResponse(
            category=category,
            predicted_demand=predicted,
            expected_error_range=ErrorRange(lower=lower, upper=upper),
            mape=mape,
            model_version=model_version,
        )

    def _load_assets(self, category: str) -> tuple[xgb.XGBRegressor, dict]:
        if category not in self._model_cache:
            slug = _category_slug(category)
            model_path = Path(self.settings.models_dir) / f"{slug}_model.json"
            metadata_path = Path(self.settings.models_dir) / f"{slug}_metadata.json"

            if not model_path.exists() or not metadata_path.exists():
                raise FileNotFoundError(
                    f"Model assets for category '{category}' were not found. "
                    f"Expected {model_path} and {metadata_path}. Run training script first."
                )

            model = xgb.XGBRegressor()
            model.load_model(model_path)
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

            self._model_cache[category] = model
            self._metadata_cache[category] = metadata

        return self._model_cache[category], self._metadata_cache[category]

