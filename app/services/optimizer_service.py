from dataclasses import dataclass

from anyio import to_thread
from scipy.optimize import minimize_scalar

from app.schemas.forecast import ForecastInput
from app.schemas.optimization import OptimizationRequest, OptimizationResponse
from app.services.competition_service import CompetitionService
from app.services.forecast_service import ForecastService


@dataclass(slots=True)
class OptimizerService:
    forecast_service: ForecastService
    competition_service: CompetitionService

    async def optimize(self, request: OptimizationRequest) -> OptimizationResponse:
        return await to_thread.run_sync(self._optimize_sync, request)

    def _optimize_sync(self, request: OptimizationRequest) -> OptimizationResponse:
        naive_price, naive_profit = self._optimize_price(
            category=request.category,
            cost=request.cost,
            competitor_price=request.competitor_price,
            seasonality_index=request.seasonality_index,
            inventory_level=request.inventory_level,
        )

        competitor_after_response = self.competition_service.simulate_competitor_price(
            original_competitor_price=request.competitor_price,
            price_change=naive_price - request.current_price,
            match_rate=request.match_rate,
        )
        strategic_price, strategic_profit = self._optimize_price(
            category=request.category,
            cost=request.cost,
            competitor_price=competitor_after_response,
            seasonality_index=request.seasonality_index,
            inventory_level=request.inventory_level,
        )

        delta_profit = strategic_profit - naive_profit
        projected_profit_uplift = (delta_profit / naive_profit * 100.0) if naive_profit > 0 else 0.0

        return OptimizationResponse(
            category=request.category,
            naive_price=naive_price,
            naive_profit=naive_profit,
            strategic_price=strategic_price,
            strategic_profit=strategic_profit,
            projected_profit_uplift=projected_profit_uplift,
            delta_profit=delta_profit,
            assumptions={
                "margin_floor": "20%",
                "competitor_cap_multiplier": 1.5,
                "match_rate": request.match_rate,
                "competitor_post_response_price": competitor_after_response,
            },
        )

    def _profit_at_price(
        self,
        *,
        category: str,
        price: float,
        cost: float,
        competitor_price: float,
        seasonality_index: float,
        inventory_level: float,
    ) -> float:
        margin_floor_price = cost * 1.2
        max_price = competitor_price * 1.5
        if price < margin_floor_price or price > max_price:
            return -1e18

        demand, _, _ = self.forecast_service.predict_demand_value(
            category=category,
            inputs=ForecastInput(
                price=price,
                competitor_price=competitor_price,
                seasonality_index=seasonality_index,
                inventory_level=inventory_level,
            ),
        )
        return (price - cost) * demand

    def _optimize_price(
        self,
        *,
        category: str,
        cost: float,
        competitor_price: float,
        seasonality_index: float,
        inventory_level: float,
    ) -> tuple[float, float]:
        lower_bound = max(cost * 1.2, 0.01)
        upper_bound = max(competitor_price * 1.5, lower_bound + 0.01)

        result = minimize_scalar(
            lambda p: -self._profit_at_price(
                category=category,
                price=float(p),
                cost=cost,
                competitor_price=competitor_price,
                seasonality_index=seasonality_index,
                inventory_level=inventory_level,
            ),
            method="bounded",
            bounds=(lower_bound, upper_bound),
        )

        optimal_price = float(result.x if result.success else lower_bound)
        optimal_profit = self._profit_at_price(
            category=category,
            price=optimal_price,
            cost=cost,
            competitor_price=competitor_price,
            seasonality_index=seasonality_index,
            inventory_level=inventory_level,
        )
        return optimal_price, optimal_profit

