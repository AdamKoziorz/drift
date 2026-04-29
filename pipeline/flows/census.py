from pathlib import Path

import duckdb
import geopandas as gpd
from prefect import flow, task

PROJECT_ROOT = Path(__file__).parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
DB_PATH = PROJECT_ROOT / "data" / "drift.duckdb"

TORONTO_CMA_PREFIX = "535"
ONTARIO_PRUID = "35"
TARGET_CRS = "EPSG:32617"

# Extend these dicts when new census years are downloaded.
_CENSUS_CSV = {
    2021: RAW_DIR
    / "98-401-X2021006_Ontario_eng_CSV"
    / "98-401-X2021006_English_CSV_data_Ontario.csv",
}
_CT_SHP = {
    2021: RAW_DIR / "lct_000a21a_e" / "lct_000a21a_e.shp",
}
_DA_SHP = {
    2021: RAW_DIR / "lda_000a21a_e" / "lda_000a21a_e.shp",
}

_REQUIRED_CSV_COLS = {
    "CENSUS_YEAR",
    "ALT_GEO_CODE",
    "GEO_LEVEL",
    "CHARACTERISTIC_ID",
    "C1_COUNT_TOTAL",
    "DATA_QUALITY_FLAG",
}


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


@task(log_prints=True)
def validate_raw_files(year: int) -> None:
    """Assert expected raw files exist and the census CSV header matches the known schema."""
    for registry, label in (
        (_CENSUS_CSV, "census CSV"),
        (_CT_SHP, "CT shapefile"),
        (_DA_SHP, "DA shapefile"),
    ):
        if year not in registry:
            raise ValueError(f"No {label} path registered for year {year}")
        path = registry[year]
        if not path.exists():
            raise FileNotFoundError(f"Missing {label} for {year}: {path}")

    with open(_CENSUS_CSV[year], newline="") as f:
        header = set(f.readline().strip().split(","))
    missing = _REQUIRED_CSV_COLS - header
    if missing:
        raise ValueError(f"Census CSV is missing expected columns: {missing}")

    print(f"All raw files for {year} validated.")


@task(log_prints=True)
def load_raw_to_duckdb(year: int) -> None:
    """
    Load validated raw files into DuckDB raw tables. Idempotent — replaces tables if they
    already exist. Three tables are written:

      raw_census_profile  — DA-level census rows for Ontario, additive columns only
      raw_tract_boundaries — CT polygons for the Toronto CMA, geometry stored as WKT
      raw_da_ct_map        — DAUID → CTUID lookup built via spatial join
    """
    census_csv = _CENSUS_CSV[year]
    ct_shp = _CT_SHP[year]
    da_shp = _DA_SHP[year]

    with duckdb.connect(str(DB_PATH)) as con:
        _load_census_profile(con, census_csv, year)
        ct_gdf = _load_tract_boundaries(con, ct_shp, year)
        _build_da_ct_map(con, da_shp, ct_gdf)


def _load_census_profile(
    con: duckdb.DuckDBPyConnection,
    csv_path: Path,
    year: int,
) -> None:
    """
    Read the Ontario DA-level census CSV into raw_census_profile.

    Only Dissemination Area rows are kept; higher-level aggregates (province, CSD, etc.)
    are dropped at read time. Only the columns needed downstream are selected — the
    sex-disaggregated counts and pre-computed rate columns are discarded here.

    DuckDB's native CSV reader is used because the file is ~8 GB; it is substantially
    faster than reading into pandas first.
    """
    print(f"Loading census CSV for {year} — this may take a few minutes...")
    con.execute(
        """
        CREATE OR REPLACE TABLE raw_census_profile AS
        SELECT
            CAST(CENSUS_YEAR      AS INTEGER) AS census_year,
            ALT_GEO_CODE                      AS dauid,
            CAST(CHARACTERISTIC_ID AS INTEGER) AS characteristic_id,
            TRY_CAST(C1_COUNT_TOTAL AS INTEGER) AS count_total,
            DATA_QUALITY_FLAG                  AS data_quality_flag
        FROM read_csv(?, auto_detect = true, parallel = true)
        WHERE GEO_LEVEL = 'Dissemination area'
        """,
        [str(csv_path)],
    )
    n = con.execute("SELECT COUNT(*) FROM raw_census_profile").fetchone()[0]
    print(f"raw_census_profile: {n:,} rows")


def _load_tract_boundaries(
    con: duckdb.DuckDBPyConnection,
    shp_path: Path,
    year: int,
) -> gpd.GeoDataFrame:
    """
    Read the national CT shapefile, reproject to EPSG:32617, filter to Toronto CMA
    (CTUID prefix 535), and write raw_tract_boundaries with geometry stored as WKT.

    Returns the filtered GeoDataFrame so the caller can reuse it for the spatial join
    without reading the shapefile a second time.
    """
    print("Loading CT boundaries...")
    ct = gpd.read_file(str(shp_path)).to_crs(TARGET_CRS)
    ct_toronto = ct[ct["CTUID"].str.startswith(TORONTO_CMA_PREFIX)][
        ["CTUID", "CTNAME", "DGUID", "geometry"]
    ].copy()

    ct_toronto["census_year"] = year
    ct_toronto["geom_wkt"] = ct_toronto.geometry.to_wkt()

    ct_df = ct_toronto.drop(columns="geometry").rename(columns=str.lower)

    con.register("_ct_df", ct_df)
    con.execute(
        "CREATE OR REPLACE TABLE raw_tract_boundaries AS SELECT * FROM _ct_df"
    )
    con.unregister("_ct_df")

    n = con.execute("SELECT COUNT(*) FROM raw_tract_boundaries").fetchone()[0]
    print(f"raw_tract_boundaries: {n:,} CTs (Toronto CMA)")

    return ct_toronto  # geometry intact, in TARGET_CRS


def _build_da_ct_map(
    con: duckdb.DuckDBPyConnection,
    da_shp_path: Path,
    ct_toronto: gpd.GeoDataFrame,
) -> None:
    """
    Spatial join: for each Ontario DA polygon, find the Toronto CMA CT polygon that
    contains it. Produces raw_da_ct_map (dauid, ctuid).

    StatCan defines DAs so their boundaries never cross CT boundaries, so every DA that
    falls within the CMA has exactly one parent CT. DAs outside the CMA produce no match
    and are dropped by the inner join — this is correct, not data loss.
    """
    print("Building DA→CT spatial map (spatial join)...")
    da = gpd.read_file(str(da_shp_path)).to_crs(TARGET_CRS)
    da_ontario = da[da["PRUID"] == ONTARIO_PRUID][["DAUID", "geometry"]].copy()

    ct_for_join = ct_toronto[["CTUID", "geometry"]].copy()

    joined = gpd.sjoin(
        da_ontario,
        ct_for_join,
        how="inner",
        predicate="within",
    )

    da_ct_map = (
        joined[["DAUID", "CTUID"]]
        .drop_duplicates()
        .rename(columns=str.lower)
        .reset_index(drop=True)
    )

    con.register("_da_ct_map", da_ct_map)
    con.execute(
        "CREATE OR REPLACE TABLE raw_da_ct_map AS SELECT * FROM _da_ct_map"
    )
    con.unregister("_da_ct_map")

    n = con.execute("SELECT COUNT(*) FROM raw_da_ct_map").fetchone()[0]
    print(f"raw_da_ct_map: {n:,} DA→CT mappings")


@flow(name="drift-census-ingest")
def census_flow(year: int = 2021) -> None:
    """
    Manual trigger only. Run once per census cycle after Statistics Canada releases
    boundary files, DA population counts, and Census Profile data.
    """
    download_census_profile(year)
    download_geographic_attributes(year)
    download_tract_boundaries(year)
    download_da_boundaries(year)
    validate_raw_files(year)
    load_raw_to_duckdb(year)


if __name__ == "__main__":
    census_flow()
