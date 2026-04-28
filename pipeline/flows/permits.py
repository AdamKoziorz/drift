from prefect import flow, task


@task
def fetch_active_permits() -> None:
    """Download current active permits from Toronto Open Data CKAN."""
    pass


@task
def fetch_cleared_permits() -> None:
    """Download cleared permits (since 2017) from Toronto Open Data CKAN."""
    pass


@task
def fetch_address_points() -> None:
    """Download Toronto Address Points if updated since last run."""
    pass


@task
def normalize_permit_fields() -> None:
    """
    Clean DWELLING_UNITS_CREATED and DWELLING_UNITS_LOST (text → int).
    Exclude EST_CONST_COST (too messy for v1).
    """
    pass


@task
def geocode_permits() -> None:
    """
    Assign point geometry to permit records.
    Strategy: join on GEO_ID to Address Points first; fall back to
    structured address matching on street number, name, type, direction.
    Validate GEO_ID join hit rate before relying on it.
    """
    pass


@task
def join_permits_to_tracts() -> None:
    """Spatially join geocoded permit points to reference tract boundaries."""
    pass


@task
def write_monthly_aggregates() -> None:
    """Write tract-month permit aggregates to DuckDB."""
    pass


@flow(name="drift-permits-ingest")
def permits_flow() -> None:
    """Runs monthly via Prefect schedule."""
    fetch_active_permits()
    fetch_cleared_permits()
    fetch_address_points()
    normalize_permit_fields()
    geocode_permits()
    join_permits_to_tracts()
    write_monthly_aggregates()


if __name__ == "__main__":
    permits_flow()
