from prefect import flow, task


@task
def fetch_affordable_housing_pipeline() -> None:
    """
    Download latest Affordable Housing Pipeline CSV or GeoJSON from
    Toronto Open Data. Dataset: Upcoming and Recently Completed
    Affordable Housing Units.
    """
    pass


@task
def validate_geometry_and_schema() -> None:
    """Assert point geometry is present and required fields exist."""
    pass


@task
def snapshot_dataset() -> None:
    """
    Append a dated snapshot to DuckDB. Quarterly change is tracked via
    snapshots — the dataset does not contain a full historical time series.
    """
    pass


@task
def join_to_tracts() -> None:
    """Spatially join affordable housing points to reference tract boundaries."""
    pass


@task
def write_quarterly_aggregates() -> None:
    """Write tract-quarter affordable housing aggregates to DuckDB."""
    pass


@flow(name="drift-affordable-housing-ingest")
def affordable_housing_flow() -> None:
    """Runs quarterly via Prefect schedule."""
    fetch_affordable_housing_pipeline()
    validate_geometry_and_schema()
    snapshot_dataset()
    join_to_tracts()
    write_quarterly_aggregates()


if __name__ == "__main__":
    affordable_housing_flow()
