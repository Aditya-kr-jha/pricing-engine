from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42


def generate_demo_weekly_metrics(output_path: Path) -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    weeks = pd.date_range(start="2025-01-06", periods=52, freq="W-MON")
    category_config = {
        "Beauty": {"base_demand": 180.0, "ref_price": 34.0, "elasticity": -1.35, "cross": 0.35},
        "Home": {"base_demand": 130.0, "ref_price": 52.0, "elasticity": -0.75, "cross": 0.20},
        "Apparel": {"base_demand": 220.0, "ref_price": 28.0, "elasticity": -1.10, "cross": 0.28},
    }

    rows: list[dict] = []
    for category, cfg in category_config.items():
        for product_ix in range(1, 5):
            product_id = f"{category.upper()}-{product_ix:03d}"
            product_price_offset = rng.normal(0, 2.0)
            for week_index, week_start in enumerate(weeks):
                seasonality = 1.0 + 0.2 * np.sin(2 * np.pi * (week_start.month - 1) / 12.0)
                price = max(cfg["ref_price"] + product_price_offset + rng.normal(0, 1.8), 1.0)
                competitor_price = max(price * (1 + rng.uniform(-0.08, 0.12)), 1.0)
                cost = max(price * rng.uniform(0.45, 0.7), 0.5)
                inventory_level = max(820 - (week_index % 7) * 65 + rng.normal(0, 18), 30)

                baseline = cfg["base_demand"] * seasonality * (inventory_level / 800.0)
                own_effect = (price / cfg["ref_price"]) ** cfg["elasticity"]
                cross_effect = (competitor_price / cfg["ref_price"]) ** cfg["cross"]
                quantity_sold = max(baseline * own_effect * cross_effect + rng.normal(0, 6), 1)

                rows.append(
                    {
                        "week_start": week_start.date(),
                        "product_id": product_id,
                        "category": category,
                        "price": round(float(price), 4),
                        "competitor_price": round(float(competitor_price), 4),
                        "quantity_sold": round(float(quantity_sold), 4),
                        "inventory_level": round(float(inventory_level), 4),
                        "seasonality_index": round(float(seasonality), 4),
                        "cost": round(float(cost), 4),
                    }
                )

    df = pd.DataFrame(rows).sort_values(["week_start", "product_id"]).reset_index(drop=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    return df


def main() -> None:
    output_path = Path("data/demo_product_weekly_metrics.csv")
    df = generate_demo_weekly_metrics(output_path)
    print(f"Wrote deterministic demo dataset: {output_path} ({len(df)} rows)")
    print(f"Categories: {', '.join(sorted(df['category'].unique().tolist()))}")


if __name__ == "__main__":
    main()

