# Pricing Engine

Profit optimization engine for a D2C retail brand that combines:

- Demand elasticity modeling (category-level econometrics)
- Demand forecasting (category-level XGBoost)
- Strategic pricing optimization with competitor response simulation
- Thin Streamlit UI that calls FastAPI endpoints

## Architecture

```mermaid
flowchart LR
    A["Streamlit UI"] --> B["FastAPI REST Layer"]
    B --> C["Service Layer"]
    C --> D["Repository Layer"]
    D --> E["PostgreSQL / SQLite"]
    C --> F["Model Artifacts (XGBoost + Metadata)"]

    subgraph Services
      C1["Elasticity Service (OLS + robust SE)"]
      C2["Forecast Service (XGBoost inference)"]
      C3["Competition Service (match-rate rule)"]
      C4["Optimizer Service (SciPy bounded optimization)"]
    end

    C --> C1
    C --> C2
    C --> C3
    C --> C4
    C2 --> F
```

## Repository Structure

```text
app/
  core/          settings/config
  db/            SQLAlchemy async session + ORM model
  schemas/       Pydantic v2 request/response/domain models
  repositories/  DB-only query layer
  services/      Business logic layer
  api/           FastAPI routes + dependency wiring
  ml/            Offline model training scripts
  main.py
streamlit_app/
  app.py
scripts/
  enrich_data.py
  load_to_db.py
  seed_demo_data.py
models/
output/pdf/
```

## Quick Start

### 1) Install dependencies (Poetry)

```bash
poetry config virtualenvs.in-project true --local
poetry install --with dev
```

### 2) Configure environment

```bash
cp .env .env
```

Use PostgreSQL in `.env` (preferred):

```bash
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/pricing_engine
```

Or keep default SQLite for fast MVP setup.

### 3) Create/load data

Option A (deterministic demo data):

```bash
poetry run python scripts/seed_demo_data.py
poetry run python scripts/load_to_db.py --input data/demo_product_weekly_metrics.csv --truncate
```

Option B (real dataset enrichment):

```bash
poetry run python scripts/enrich_data.py --input /path/to/raw.csv --output data/product_weekly_metrics_enriched.csv
poetry run python scripts/load_to_db.py --input data/product_weekly_metrics_enriched.csv --truncate
```

### 4) Train forecasting models

```bash
poetry run python -m app.ml.train_forecast_models
```

Outputs:

- `models/<category>_model.json`
- `models/<category>_metadata.json`
- `models/shap/<category>_shap.png`
- `models/training_summary.json`

### 5) Run API

```bash
poetry run uvicorn app.main:app --reload --port 8000
```

### 6) Run Streamlit UI

```bash
poetry run streamlit run streamlit_app/app.py --server.port 8501
```

Local app URL: [http://localhost:8501](http://localhost:8501)

Streamlit live link (set after deployment): `TBD`

## REST Endpoints

- `GET /health`
- `GET /categories`
- `GET /elasticity/{category}`
- `POST /forecast`
- `POST /optimize`

## Example cURL Requests

### Categories

```bash
curl -X GET "http://localhost:8000/categories"
```

### Elasticity

```bash
curl -X GET "http://localhost:8000/elasticity/Beauty"
```

### Forecast

```bash
curl -X POST "http://localhost:8000/forecast" \
  -H "Content-Type: application/json" \
  -d '{
    "category": "Beauty",
    "inputs": {
      "price": 35,
      "competitor_price": 36,
      "seasonality_index": 1.1,
      "inventory_level": 500
    }
  }'
```

### Optimize (Game-Theory-Informed)

```bash
curl -X POST "http://localhost:8000/optimize" \
  -H "Content-Type: application/json" \
  -d '{
    "category": "Beauty",
    "cost": 16,
    "current_price": 34,
    "competitor_price": 36,
    "seasonality_index": 1.1,
    "inventory_level": 500,
    "match_rate": 0.6
  }'
```

## Business Assumptions (MVP)

- Margin floor constraint: `price >= 1.2 * cost`
- Competitive ceiling constraint: `price <= 1.5 * competitor_price`
- Competitor reaction rule:
  - `competitor_new_price = original_competitor_price + (match_rate * price_change)`
- Match rate defaults to `0.6`

Projected uplift is calculated as:

`(strategic_profit - naive_profit) / naive_profit * 100`

## Executive Summary PDF

One-page consulting-style summary is generated at:

- `output/pdf/Executive_Summary.pdf`

Generate it with:

```bash
poetry run python scripts/generate_executive_summary_pdf.py
```
