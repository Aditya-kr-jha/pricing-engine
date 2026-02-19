from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.api as sm
from anyio import to_thread

from app.repositories.pricing_repository import PricingRepository
from app.schemas.elasticity import ElasticityResult


@dataclass(slots=True)
class ElasticityService:
    repository: PricingRepository

    async def estimate_category_elasticity(self, category: str) -> ElasticityResult:
        rows = await self.repository.get_category_weekly_data(category)
        return await to_thread.run_sync(self._run_ols, category, rows)

    def _run_ols(self, category: str, rows: list) -> ElasticityResult:
        if len(rows) < 10:
            raise ValueError(f"Not enough data to estimate elasticity for '{category}'. Need at least 10 rows.")

        df = pd.DataFrame(
            [
                {
                    "price": row.price,
                    "competitor_price": row.competitor_price,
                    "quantity_sold": row.quantity_sold,
                    "seasonality_index": row.seasonality_index,
                    "inventory_level": row.inventory_level,
                }
                for row in rows
            ]
        )
        df = df[
            (df["price"] > 0)
            & (df["competitor_price"] > 0)
            & (df["quantity_sold"] > 0)
            & (df["seasonality_index"] > 0)
            & (df["inventory_level"] > 0)
        ].copy()

        if len(df) < 10:
            raise ValueError(f"Insufficient positive rows after filtering for '{category}'.")

        y = np.log(df["quantity_sold"])
        x = pd.DataFrame(
            {
                "log_price": np.log(df["price"]),
                "log_competitor_price": np.log(df["competitor_price"]),
                "seasonality_index": df["seasonality_index"],
                "inventory_level": df["inventory_level"],
            }
        )
        x = sm.add_constant(x)

        model = sm.OLS(y, x).fit(cov_type="HC3")
        own_price_elasticity = float(model.params.get("log_price", np.nan))
        cross_price_elasticity = float(model.params.get("log_competitor_price", np.nan))

        if np.isnan(own_price_elasticity) or np.isnan(cross_price_elasticity):
            raise ValueError(f"Model fitting failed for '{category}'.")

        p_values = {
            "log_price": float(model.pvalues.get("log_price", np.nan)),
            "log_competitor_price": float(model.pvalues.get("log_competitor_price", np.nan)),
            "seasonality_index": float(model.pvalues.get("seasonality_index", np.nan)),
            "inventory_level": float(model.pvalues.get("inventory_level", np.nan)),
        }

        is_price_elastic = abs(own_price_elasticity) > 1.0
        interpretation = (
            "Demand is elastic. Price cuts may increase volume materially."
            if is_price_elastic
            else "Demand is inelastic. Margin expansion opportunities may exist."
        )

        return ElasticityResult(
            category=category,
            observations=int(len(df)),
            own_price_elasticity=own_price_elasticity,
            cross_price_elasticity=cross_price_elasticity,
            p_values=p_values,
            r_squared=float(model.rsquared),
            is_price_elastic=is_price_elastic,
            interpretation=interpretation,
        )

