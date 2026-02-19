from dataclasses import dataclass


@dataclass(slots=True)
class CompetitionService:
    default_match_rate: float = 0.6

    def simulate_competitor_price(
        self,
        original_competitor_price: float,
        price_change: float,
        match_rate: float | None = None,
    ) -> float:
        effective_match_rate = self.default_match_rate if match_rate is None else match_rate
        return max(original_competitor_price + (effective_match_rate * price_change), 0.01)

