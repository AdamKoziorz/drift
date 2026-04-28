from prefect import flow, task


@task
def validate_crs(year: int) -> None:
    """Assert source and target boundary files are in EPSG:32617."""
    pass


@task
def validate_geometries(year: int) -> None:
    """Check for null, empty, or invalid geometries before intersection."""
    pass


@task
def intersect_geometries(source_year: int, target_year: int) -> None:
    """Compute pairwise geometric intersections between source and target tracts."""
    pass


@task
def apply_population_weights(source_year: int, target_year: int) -> None:
    """
    Replace area-fraction weights with DA population-weighted fractions.
    Uses same-vintage DA population counts as the population surface.
    """
    pass


@task
def validate_weights(source_year: int, target_year: int) -> None:
    """Assert weights sum to 1.0 per source tract. Fail fast on violations."""
    pass


@task
def write_crosswalk(source_year: int, target_year: int) -> None:
    """Write (source_year, source_tract_id, target_tract_id, weight) to DuckDB."""
    pass


@flow(name="drift-harmonize")
def harmonize_flow(source_year: int, target_year: int = 2021) -> None:
    """
    Manual trigger only. Run when building or rebuilding the longitudinal
    crosswalk, or when the reference census year changes.

    Note: validate the Canadian Longitudinal Census Tract Database (CLCT)
    for 2001-2016 before implementing custom intersection logic — use the
    CLCT as the authoritative source for those years if available.
    """
    validate_crs(source_year)
    validate_geometries(source_year)
    intersect_geometries(source_year, target_year)
    apply_population_weights(source_year, target_year)
    validate_weights(source_year, target_year)
    write_crosswalk(source_year, target_year)


if __name__ == "__main__":
    harmonize_flow(source_year=2016)
