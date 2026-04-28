from prefect import flow, task


@task
def run_ols() -> None:
    """Run OLS baseline regression. See analytics/ols.py."""
    pass


@task
def run_gwr() -> None:
    """Run GWR with spatially varying coefficients. See analytics/gwr.py."""
    pass


@task
def calculate_diagnostics() -> None:
    """
    Compute and store:
    - OLS residuals and VIFs
    - Global Moran's I on OLS residuals
    - GWR local R-squared, local coefficients, bandwidth notes
    - Local collinearity warnings where feasible
    """
    pass


@task
def write_outputs_to_duckdb() -> None:
    """Write OLS and GWR outputs to DuckDB for API serving."""
    pass


@flow(name="drift-analytics")
def analytics_flow() -> None:
    """
    Triggered after Census mart models are valid and tested.
    GWR outputs are exploratory spatial relationships — do not imply causality
    in any labels or descriptions.
    """
    run_ols()
    run_gwr()
    calculate_diagnostics()
    write_outputs_to_duckdb()


if __name__ == "__main__":
    analytics_flow()
