from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
import xgboost as xgb
from sklearn.metrics import mean_squared_error
from sklearn.model_selection import train_test_split
from sqlalchemy import create_engine, text

from app.core.config import get_settings

FEATURE_COLUMNS = ["price", "competitor_price", "seasonality_index", "inventory_level"]
TARGET_COLUMN = "quantity_sold"


def _category_slug(category: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", category.lower()).strip("_")


def _load_training_data(database_url: str) -> pd.DataFrame:
    engine = create_engine(database_url)
    query = text(
        """
        SELECT
            week_start,
            product_id,
            category,
            price,
            competitor_price,
            quantity_sold,
            inventory_level,
            seasonality_index,
            cost
        FROM product_weekly_metrics
        """
    )
    df = pd.read_sql(query, engine)
    engine.dispose()
    return df


def _compute_mape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    denominator = np.where(y_true == 0, 1.0, y_true)
    return float(np.mean(np.abs((y_true - y_pred) / denominator)))


def _save_shap_plot(model: xgb.XGBRegressor, x_train: pd.DataFrame, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sample = x_train.sample(n=min(len(x_train), 200), random_state=42)
    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(sample)

    plt.figure(figsize=(8, 4.5))
    shap.summary_plot(shap_values, sample, plot_type="bar", show=False)
    plt.tight_layout()
    plt.savefig(output_path, dpi=160)
    plt.close("all")


def train_models(
    df: pd.DataFrame,
    categories: list[str],
    models_dir: Path,
    shap_dir: Path,
    min_rows: int = 30,
) -> list[dict]:
    models_dir.mkdir(parents=True, exist_ok=True)
    shap_dir.mkdir(parents=True, exist_ok=True)
    summary: list[dict] = []

    for category in categories:
        category_df = df[df["category"] == category].copy()
        category_df = category_df[
            (category_df["price"] > 0)
            & (category_df["competitor_price"] > 0)
            & (category_df["seasonality_index"] > 0)
            & (category_df["inventory_level"] > 0)
            & (category_df["quantity_sold"] > 0)
        ]
        if len(category_df) < min_rows:
            print(f"[skip] {category}: only {len(category_df)} rows (< {min_rows})")
            continue

        x = category_df[FEATURE_COLUMNS]
        y = category_df[TARGET_COLUMN]

        x_train, x_test, y_train, y_test = train_test_split(
            x,
            y,
            test_size=0.2,
            random_state=42,
        )

        model = xgb.XGBRegressor(random_state=42)
        model.fit(x_train, y_train)

        y_pred = model.predict(x_test)
        rmse = float(np.sqrt(mean_squared_error(y_test, y_pred)))
        mape = _compute_mape(y_test.to_numpy(dtype=float), y_pred.astype(float))

        slug = _category_slug(category)
        model_path = models_dir / f"{slug}_model.json"
        metadata_path = models_dir / f"{slug}_metadata.json"
        shap_path = shap_dir / f"{slug}_shap.png"

        model.save_model(model_path)

        metadata = {
            "category": category,
            "trained_at": datetime.now(timezone.utc).isoformat(),
            "rows": int(len(category_df)),
            "train_rows": int(len(x_train)),
            "test_rows": int(len(x_test)),
            "rmse": rmse,
            "mape": mape,
            "features": FEATURE_COLUMNS,
            "target": TARGET_COLUMN,
        }
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

        try:
            _save_shap_plot(model=model, x_train=x_train, output_path=shap_path)
            shap_status = "ok"
        except Exception as exc:  # pragma: no cover - defensive for environment issues
            shap_status = f"failed: {exc}"

        summary_entry = {
            "category": category,
            "model_path": str(model_path),
            "metadata_path": str(metadata_path),
            "shap_path": str(shap_path),
            "rmse": rmse,
            "mape": mape,
            "shap_status": shap_status,
        }
        summary.append(summary_entry)
        print(
            f"[ok] {category}: rmse={rmse:.3f}, mape={mape:.3f}, "
            f"model={model_path.name}, shap={shap_status}"
        )

    return summary


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train per-category XGBoost demand forecast models.")
    parser.add_argument(
        "--categories",
        type=str,
        default="",
        help="Comma-separated category list. Empty -> auto-select top 3 by quantity sold.",
    )
    parser.add_argument("--database-url", type=str, default="", help="Override settings database URL.")
    parser.add_argument("--models-dir", type=Path, default=Path("models"))
    parser.add_argument("--shap-dir", type=Path, default=Path("models/shap"))
    parser.add_argument("--min-rows", type=int, default=30)
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    settings = get_settings()
    database_url = args.database_url or settings.sync_database_url()

    df = _load_training_data(database_url)
    if df.empty:
        raise RuntimeError("No rows found in product_weekly_metrics. Load data first.")

    if args.categories:
        categories = [c.strip() for c in args.categories.split(",") if c.strip()]
    else:
        categories = (
            df.groupby("category")[TARGET_COLUMN]
            .sum()
            .sort_values(ascending=False)
            .head(3)
            .index.astype(str)
            .tolist()
        )

    summary = train_models(
        df=df,
        categories=categories,
        models_dir=args.models_dir,
        shap_dir=args.shap_dir,
        min_rows=args.min_rows,
    )
    if not summary:
        raise RuntimeError("No models were trained. Check row counts and category names.")

    summary_path = args.models_dir / "training_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Saved training summary: {summary_path}")


if __name__ == "__main__":
    main()

