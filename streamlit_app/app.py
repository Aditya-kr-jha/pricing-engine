from __future__ import annotations

import os
from typing import Any

import requests
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")


def _api_get(path: str) -> tuple[dict[str, Any] | list[Any] | None, str | None]:
    try:
        response = requests.get(f"{API_BASE_URL}{path}", timeout=20)
        if response.ok:
            return response.json(), None
        return None, f"{response.status_code}: {response.text}"
    except requests.RequestException as exc:
        return None, str(exc)


def _api_post(path: str, payload: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    try:
        response = requests.post(f"{API_BASE_URL}{path}", json=payload, timeout=30)
        if response.ok:
            return response.json(), None
        return None, f"{response.status_code}: {response.text}"
    except requests.RequestException as exc:
        return None, str(exc)


@st.cache_data(ttl=120)
def _load_categories() -> list[str]:
    data, err = _api_get("/categories")
    if err or not isinstance(data, list):
        return []
    return [str(category) for category in data]


def _render_api_status() -> None:
    _, err = _api_get("/health")
    if err:
        st.warning(f"API unavailable at {API_BASE_URL}. Error: {err}")
    else:
        st.success(f"Connected to API: {API_BASE_URL}")


def _category_picker(categories: list[str], key: str) -> str:
    if categories:
        return st.selectbox("Category", categories, key=key)
    return st.text_input("Category", value="Beauty", key=key)


def elasticity_page(categories: list[str]) -> None:
    st.subheader("Elasticity Explorer")
    category = _category_picker(categories, key="elasticity_category")

    if st.button("Run Elasticity Model"):
        data, err = _api_get(f"/elasticity/{category}")
        if err:
            st.error(err)
            return

        result = data["result"]
        st.metric("Own-price elasticity", f"{result['own_price_elasticity']:.3f}")
        st.metric("Cross-price elasticity", f"{result['cross_price_elasticity']:.3f}")
        st.metric("R²", f"{result['r_squared']:.3f}")
        st.write(f"Observations: {result['observations']}")
        st.info(result["interpretation"])


def forecast_page(categories: list[str]) -> None:
    st.subheader("Demand Forecast")
    category = _category_picker(categories, key="forecast_category")

    price = st.number_input("Price", min_value=0.01, value=30.0)
    competitor_price = st.number_input("Competitor price", min_value=0.01, value=32.0)
    seasonality_index = st.number_input("Seasonality index", min_value=0.01, value=1.0)
    inventory_level = st.number_input("Inventory level", min_value=0.01, value=500.0)

    if st.button("Predict Demand"):
        payload = {
            "category": category,
            "inputs": {
                "price": price,
                "competitor_price": competitor_price,
                "seasonality_index": seasonality_index,
                "inventory_level": inventory_level,
            },
        }
        data, err = _api_post("/forecast", payload)
        if err:
            st.error(err)
            return

        st.metric("Predicted demand", f"{data['predicted_demand']:.2f}")
        band = data["expected_error_range"]
        st.write(f"Confidence band (±MAPE): [{band['lower']:.2f}, {band['upper']:.2f}]")
        st.write(f"Training MAPE: {data['mape']:.3f}")


def optimizer_page(categories: list[str]) -> None:
    st.subheader("Profit Optimizer")
    category = _category_picker(categories, key="optimizer_category")

    cost = st.number_input("Cost", min_value=0.01, value=15.0)
    current_price = st.number_input("Current price", min_value=0.01, value=30.0)
    competitor_price = st.number_input("Competitor price", min_value=0.01, value=32.0)
    seasonality_index = st.number_input("Seasonality index", min_value=0.01, value=1.0, key="opt_seasonality")
    inventory_level = st.number_input("Inventory level", min_value=0.01, value=500.0, key="opt_inventory")
    match_rate = st.slider("Competitor match rate", min_value=0.0, max_value=1.0, value=0.6, step=0.05)

    if st.button("Optimize Price"):
        payload = {
            "category": category,
            "cost": cost,
            "current_price": current_price,
            "competitor_price": competitor_price,
            "seasonality_index": seasonality_index,
            "inventory_level": inventory_level,
            "match_rate": match_rate,
        }
        data, err = _api_post("/optimize", payload)
        if err:
            st.error(err)
            return

        st.metric("Naive price", f"{data['naive_price']:.2f}")
        st.metric("Strategic price", f"{data['strategic_price']:.2f}")
        st.metric("Profit uplift", f"{data['projected_profit_uplift']:.2f}%")
        st.write(f"Naive profit: {data['naive_profit']:.2f}")
        st.write(f"Strategic profit: {data['strategic_profit']:.2f}")


def what_if_page(categories: list[str]) -> None:
    st.subheader("What-If Simulator")
    category = _category_picker(categories, key="whatif_category")

    cost = st.number_input("Cost", min_value=0.01, value=15.0, key="wi_cost")
    current_price = st.number_input("Current price", min_value=0.01, value=30.0, key="wi_current_price")
    competitor_price = st.number_input("Competitor price", min_value=0.01, value=32.0, key="wi_comp_price")
    seasonality_index = st.number_input("Seasonality index", min_value=0.01, value=1.0, key="wi_seasonality")
    inventory_level = st.number_input("Inventory level", min_value=0.01, value=500.0, key="wi_inventory")
    match_rate = st.slider("Match rate scenario", min_value=0.0, max_value=1.0, value=0.6, step=0.01)

    payload = {
        "category": category,
        "cost": cost,
        "current_price": current_price,
        "competitor_price": competitor_price,
        "seasonality_index": seasonality_index,
        "inventory_level": inventory_level,
        "match_rate": match_rate,
    }

    if st.button("Run Scenario"):
        data, err = _api_post("/optimize", payload)
        if err:
            st.error(err)
            return

        st.write(f"Naive price: {data['naive_price']:.2f}")
        st.write(f"Strategic price: {data['strategic_price']:.2f}")
        st.write(f"Projected uplift: {data['projected_profit_uplift']:.2f}%")
        st.json(data["assumptions"])


def main() -> None:
    st.set_page_config(page_title="Pricing Engine", layout="wide")
    st.title("D2C Pricing Intelligence")
    _render_api_status()

    categories = _load_categories()
    page = st.sidebar.radio(
        "Pages",
        ["Elasticity Explorer", "Demand Forecast", "Profit Optimizer", "What-If Simulator"],
    )

    if page == "Elasticity Explorer":
        elasticity_page(categories)
    elif page == "Demand Forecast":
        forecast_page(categories)
    elif page == "Profit Optimizer":
        optimizer_page(categories)
    else:
        what_if_page(categories)


if __name__ == "__main__":
    main()

