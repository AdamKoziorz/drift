"""
Geographically Weighted Regression (GWR) for spatially varying coefficients.

Same specification as OLS but coefficients vary by location (mgwr library).
Methodology follows Zhong (2023) thesis approach — see
docs/methodology/zhong_gwr_replication.md.

Outputs written to DuckDB per tract:
  - local coefficients
  - local R-squared
  - bandwidth and kernel notes
  - local collinearity warnings

Required diagnostics before interpreting results:
  - OLS baseline (ols.py must run first)
  - Global Moran's I on OLS residuals
  - GWR local R-squared map
  - Bandwidth sensitivity check

IMPORTANT: GWR outputs are exploratory spatial relationships.
Do not imply causality in labels, descriptions, or UI copy.

Run standalone: uv run python analytics/gwr.py
Run via Prefect: pipeline/flows/analytics.py
"""


def run() -> None:
    pass


if __name__ == "__main__":
    run()
