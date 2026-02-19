from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
REQUIRED_OUTPUT_COLUMNS = [
    "week_start",
    "product_id",
    "category",
    "price",
    "competitor_price",
    "quantity_sold",
    "inventory_level",
    "seasonality_index",
    "cost",
]


def _load_superstore(df: pd.DataFrame) -> pd.DataFrame:
    normalized = pd.DataFrame()
    normalized["date"] = pd.to_datetime(df["Order Date"], errors="coerce")
    normalized["product_id"] = df["Product ID"].astype(str)
    normalized["category"] = df["Category"].astype(str)
    normalized["quantity_sold"] = pd.to_numeric(df["Quantity"], errors="coerce")
    normalized["sales"] = pd.to_numeric(df["Sales"], errors="coerce")
    normalized["price"] = normalized["sales"] / normalized["quantity_sold"]

    if "Profit" in df.columns:
        normalized["profit"] = pd.to_numeric(df["Profit"], errors="coerce")
        normalized["cost"] = (normalized["sales"] - normalized["profit"]) / normalized["quantity_sold"]
    else:
        normalized["cost"] = np.nan
    return normalized[["date", "product_id", "category", "price", "quantity_sold", "cost"]]


def _load_online_retail(df: pd.DataFrame) -> pd.DataFrame:
    normalized = pd.DataFrame()
    normalized["date"] = pd.to_datetime(df["InvoiceDate"], errors="coerce")
    normalized["product_id"] = df["StockCode"].astype(str)
    normalized["quantity_sold"] = pd.to_numeric(df["Quantity"], errors="coerce")
    normalized["price"] = pd.to_numeric(df["UnitPrice"], errors="coerce")

    if "Description" in df.columns:
        normalized["category"] = (
            df["Description"].fillna("Unknown").astype(str).str.split().str[0].str.title()
        )
    else:
        normalized["category"] = normalized["product_id"].str[:3]
    normalized["cost"] = np.nan
    return normalized[["date", "product_id", "category", "price", "quantity_sold", "cost"]]


def _generate_synthetic_transactions() -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    categories = ["Beauty", "Home", "Apparel"]
    products = {
        "Beauty": ["BEAUTY-001", "BEAUTY-002", "BEAUTY-003"],
        "Home": ["HOME-001", "HOME-002", "HOME-003"],
        "Apparel": ["APPAREL-001", "APPAREL-002", "APPAREL-003"],
    }

    rows: list[dict] = []
    dates = pd.date_range(start="2025-01-01", periods=180, freq="D")
    for category in categories:
        for product_id in products[category]:
            base_price = float(rng.uniform(18, 80))
            for day in dates:
                quantity = max(1, int(rng.normal(loc=15, scale=5)))
                price = max(base_price + rng.normal(0, 2), 1.0)
                cost = price * rng.uniform(0.45, 0.75)
                rows.append(
                    {
                        "date": day,
                        "product_id": product_id,
                        "category": category,
                        "price": price,
                        "quantity_sold": quantity,
                        "cost": cost,
                    }
                )
    return pd.DataFrame(rows)


def _normalize_input_data(df: pd.DataFrame) -> pd.DataFrame:
    columns = set(df.columns)
    if {"Order Date", "Product ID", "Category", "Sales", "Quantity"}.issubset(columns):
        normalized = _load_superstore(df)
        source = "Superstore-like"
    elif {"InvoiceDate", "StockCode", "Quantity", "UnitPrice"}.issubset(columns):
        normalized = _load_online_retail(df)
        source = "Online Retail II-like"
    else:
        raise ValueError(
            "Unsupported dataset schema. Expected Superstore or Online Retail II core columns."
        )

    print(f"Detected input format: {source}")
    return normalized


def _build_weekly_metrics(normalized: pd.DataFrame, seed: int = SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    normalized = normalized.dropna(subset=["date", "product_id", "category", "price", "quantity_sold"])
    normalized = normalized[(normalized["price"] > 0) & (normalized["quantity_sold"] > 0)].copy()

    top_categories = (
        normalized.groupby("category")["quantity_sold"]
        .sum()
        .sort_values(ascending=False)
        .head(3)
        .index.tolist()
    )
    normalized = normalized[normalized["category"].isin(top_categories)].copy()

    normalized["week_start"] = normalized["date"].dt.to_period("W").dt.start_time.dt.date
    weekly = (
        normalized.groupby(["week_start", "product_id", "category"], as_index=False)
        .agg(
            price=("price", "mean"),
            quantity_sold=("quantity_sold", "sum"),
            cost=("cost", "mean"),
        )
        .sort_values(["product_id", "week_start"])
        .reset_index(drop=True)
    )

    enriched_groups: list[pd.DataFrame] = []
    for _, group in weekly.groupby("product_id", sort=False):
        group = group.sort_values("week_start").copy()
        n = len(group)
        noise = rng.uniform(-0.15, 0.15, size=n)
        trend = np.linspace(-0.03, 0.03, num=n)
        rolling_price = group["price"].rolling(window=3, min_periods=1).mean().to_numpy()
        competitor_price = np.maximum(rolling_price * (1 + noise + trend), 0.01)

        base_inventory = int(rng.integers(450, 850))
        weekly_decrement = int(rng.integers(18, 60))
        cycle = np.arange(n) % 7
        inventory_level = np.maximum(
            base_inventory - cycle * weekly_decrement - group["quantity_sold"].to_numpy() * 0.12,
            20.0,
        )

        group["competitor_price"] = competitor_price
        group["inventory_level"] = inventory_level
        enriched_groups.append(group)

    enriched = pd.concat(enriched_groups, ignore_index=True)
    week_dates = pd.to_datetime(enriched["week_start"])
    enriched["seasonality_index"] = 1.0 + 0.2 * np.sin(2 * np.pi * (week_dates.dt.month - 1) / 12.0)

    missing_cost_mask = enriched["cost"].isna() | (enriched["cost"] <= 0)
    enriched.loc[missing_cost_mask, "cost"] = enriched.loc[missing_cost_mask, "price"] * rng.uniform(
        0.45, 0.75, size=missing_cost_mask.sum()
    )

    for column in ["price", "competitor_price", "quantity_sold", "inventory_level", "seasonality_index", "cost"]:
        enriched[column] = enriched[column].round(4)

    return enriched[REQUIRED_OUTPUT_COLUMNS].sort_values(["week_start", "product_id"]).reset_index(drop=True)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Enrich raw retail data into weekly product-level pricing metrics."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="CSV path for Online Retail II or Superstore-like data. If omitted, synthetic data is generated.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/product_weekly_metrics_enriched.csv"),
        help="Output CSV file path.",
    )
    parser.add_argument("--seed", type=int, default=SEED, help="Random seed for deterministic enrichment.")
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    if args.input is None:
        normalized = _generate_synthetic_transactions()
        print("No input provided: generated deterministic synthetic source data.")
    else:
        if not args.input.exists():
            raise FileNotFoundError(f"Input file not found: {args.input}")
        raw_df = pd.read_csv(args.input)
        normalized = _normalize_input_data(raw_df)

    weekly_metrics = _build_weekly_metrics(normalized=normalized, seed=args.seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    weekly_metrics.to_csv(args.output, index=False)
    print(f"Wrote enriched dataset to {args.output} with {len(weekly_metrics)} rows.")
    print(f"Categories included: {', '.join(sorted(weekly_metrics['category'].unique().tolist()))}")


if __name__ == "__main__":
    main()

