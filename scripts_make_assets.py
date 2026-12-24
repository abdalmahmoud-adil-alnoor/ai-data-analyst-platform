#!/usr/bin/env python3
"""Regenerate result images from the synthetic sample.
Developed by Abdalmahmoud Adil Alnoor Suliman."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from src.sample_data import make_sample
from src.analyzer import analyze

TEAL = "#0b6e6e"
df = make_sample()
r = analyze(df, "sample_sales_synthetic.csv")
Path("assets").mkdir(exist_ok=True)

fig, axes = plt.subplots(2, 2, figsize=(13, 7.5))
fig.suptitle("AI Data Analyst Platform: synthetic sample analysis\n"
             "Developed by Abdalmahmoud Adil Alnoor Suliman",
             fontsize=14, color=TEAL, weight="bold")
h = r["charts"]["histogram"]
axes[0, 0].bar(range(len(h["counts"])), h["counts"], color=TEAL)
axes[0, 0].set_title(f"Distribution of {h['column']}")
b = r["charts"]["bar"]
axes[0, 1].barh(b["labels"], b["values"], color="#159a9a")
axes[0, 1].set_title(f"Top values in {b['column']}")
axes[0, 1].invert_yaxis()
tr = r["charts"]["trend"]
axes[1, 0].plot(tr["labels"], tr["values"], color=TEAL, marker="o")
axes[1, 0].set_title(f"Monthly average {tr['value_column']}")
axes[1, 0].tick_params(axis="x", rotation=45, labelsize=8)
sc = r["charts"]["scatter"]
axes[1, 1].scatter([p[0] for p in sc["points"]], [p[1] for p in sc["points"]],
                   s=10, color=TEAL, alpha=.55)
axes[1, 1].set_title(f"{sc['x']} / {sc['y']} (r = {sc['r']})")
axes[1, 1].set_xlabel(sc["x"]); axes[1, 1].set_ylabel(sc["y"])
for ax in axes.flat:
    ax.grid(alpha=.25)
fig.tight_layout(rect=[0, 0, 1, .92])
fig.savefig("assets/dashboard-preview.png", dpi=150)
plt.close(fig)

charts = [
    ("revenue-distribution", lambda ax: ax.hist(df["revenue_sar"], bins=24, color=TEAL)),
    ("revenue-by-city", lambda ax: df.groupby("city")["revenue_sar"].sum().sort_values().plot.barh(ax=ax, color=TEAL)),
    ("monthly-trend", lambda ax: df.assign(d=pd.to_datetime(df["date"])).set_index("d").resample("M")["revenue_sar"].mean().plot(ax=ax, color=TEAL, marker="o")),
]
for name, fn in charts:
    fig, ax = plt.subplots(figsize=(8, 4.6))
    fn(ax)
    ax.set_title(name.replace("-", " ").title() + " (synthetic sample)")
    ax.grid(alpha=.25)
    fig.tight_layout()
    fig.savefig(f"assets/{name}.png", dpi=150)
    plt.close(fig)
print("assets regenerated")
