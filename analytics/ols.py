"""
OLS baseline regression for Census-based neighbourhood change.

Response variable: income change 2001→2021 (harmonized, per 2021 tract).
Predictors: initial income, education level, housing stock age,
            distance to CBD, tenure mix.

Outputs written to DuckDB:
  - coefficient table
  - per-tract residuals
  - variance inflation factors

Run standalone: uv run python analytics/ols.py
Run via Prefect: pipeline/flows/analytics.py
"""


def run() -> None:
    pass


if __name__ == "__main__":
    run()
