from prefect import flow, task


@task
def download_census_profile(year: int) -> None:
    """Download Census Profile bulk CSV for the given census year."""
    pass


@task
def download_geographic_attributes(year: int) -> None:
    """Download geographic attribute file linking records to tract IDs."""
    pass


@task
def download_tract_boundaries(year: int) -> None:
    """Download tract boundary shapefile for the given census year."""
    pass


@task
def download_da_boundaries(year: int) -> None:
    """Download dissemination area boundary file and population counts."""
    pass


@task
def validate_raw_files(year: int) -> None:
    """Assert expected files exist and pass basic schema checks."""
    pass


@task
def load_raw_to_duckdb(year: int) -> None:
    """Load validated raw files into DuckDB raw tables."""
    pass


@flow(name="drift-census-ingest")
def census_flow(year: int = 2021) -> None:
    """
    Manual trigger only. Run once per census cycle after Statistics Canada
    releases boundary files, DA population counts, and Census Profile data.
    """
    download_census_profile(year)
    download_geographic_attributes(year)
    download_tract_boundaries(year)
    download_da_boundaries(year)
    validate_raw_files(year)
    load_raw_to_duckdb(year)


if __name__ == "__main__":
    census_flow()
