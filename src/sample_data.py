"""Seeded synthetic sample data. Clearly labelled, never real sales."""
import numpy as np
import pandas as pd

CITIES = ["Riyadh", "Jeddah", "Dammam", "Makkah", "Madinah", "Khobar"]
CATEGORIES = ["Electronics", "Clothing", "Home", "Beauty", "Sports"]
CHANNELS = ["Online", "Store", "App"]


def make_sample(rows: int = 1500, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2025-01-01", periods=365, freq="D")
    date = rng.choice(dates, size=rows)
    category = rng.choice(CATEGORIES, size=rows, p=[0.34, 0.24, 0.18, 0.14, 0.10])
    base_price = {"Electronics": 850, "Clothing": 240, "Home": 390, "Beauty": 160, "Sports": 300}
    price = np.array([base_price[c] for c in category]) * rng.lognormal(0, 0.35, rows)
    quantity = rng.integers(1, 6, rows)
    discount = rng.choice([0, 0.05, 0.1, 0.2, 0.3], size=rows, p=[0.45, 0.2, 0.18, 0.12, 0.05])
    revenue = price * quantity * (1 - discount)
    df = pd.DataFrame({
        "date": pd.to_datetime(date).strftime("%Y-%m-%d"),
        "city": rng.choice(CITIES, size=rows),
        "category": category,
        "channel": rng.choice(CHANNELS, size=rows, p=[0.46, 0.34, 0.20]),
        "quantity": quantity,
        "unit_price_sar": np.round(price, 2),
        "discount_pct": discount * 100,
        "revenue_sar": np.round(revenue, 2),
        "customer_rating": np.round(np.clip(rng.normal(4.2, 0.6, rows), 1, 5), 1),
    }).sort_values("date").reset_index(drop=True)
    # A few honest imperfections so the quality score has something to find.
    df.loc[rng.choice(rows, 18, replace=False), "customer_rating"] = np.nan
    df.loc[rng.choice(rows, 7, replace=False), "discount_pct"] = np.nan
    return df
