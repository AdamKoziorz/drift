# Repository Scaffold — State & Next Steps

## What Was Built

The repository is a co-located Python + TypeScript monorepo. Python governs the full data
pipeline (ingest → harmonize → transform → serve); TypeScript governs the dashboard.

```
Drift/
  pipeline/flows/       Prefect orchestration — ingest.py has source stubs
  dbt/                  dbt project with DuckDB adapter
    models/staging/     raw → cleaned views
    models/marts/       tract-level indicator tables
  analytics/            OLS and GWR scripts (empty)
  api/                  FastAPI — health endpoint, DuckDB lifespan, CORS wired
  frontend/             Vite + TypeScript + MapLibre GL centred on Toronto
  data/raw/             gitignored; where downloaded source files land
  data/processed/       gitignored; intermediate outputs
  docs/decisions/       Architecture Decision Records
  pyproject.toml        All Python deps pinned via uv.lock, Python 3.12
  justfile              Common task runner (just install, just api, etc.)
```

### Key wiring already in place

- **dbt** is configured against `data/drift.duckdb` via `dbt/profiles.yml`; use
  `--profiles-dir dbt --project-dir dbt` on every dbt command (or set `DBT_PROFILES_DIR=dbt`
  in your shell).
- **FastAPI** opens DuckDB in read-only mode on startup using an absolute path relative to
  `api/main.py`, so it works regardless of working directory.
- **Vite dev server** proxies `/api/*` to `localhost:8000`, so the frontend can call the API
  during development without CORS issues.
- **Ruff** runs automatically after every Python file Claude writes or edits.
- **SQLFluff** (DuckDB dialect) runs automatically after every SQL file Claude writes or edits.

### Bootstrap

```bash
winget install Casey.Just   # if not already installed
just install                # uv sync + npm install in frontend/
cp .env.example .env        # fill in API keys as needed
```

---

## Pipeline Architecture

Data moves through four distinct stages with clean interfaces between them.
Nothing downstream of a stage should reach back into the previous stage's raw data.

```
[Sources] → [Ingest] → [DuckDB raw tables] → [dbt staging] → [dbt marts] → [FastAPI] → [MapLibre]
                               ↓
                    [Boundary Harmonization]
                    (prerequisite for all
                     cross-year joins)
```

---

## Priority Order of Work

### 1. Tract boundary harmonization *(most critical, do this first)*

This is the hardest problem in the project. Census tract boundaries change between every
cycle (2001, 2006, 2011, 2016, 2021). A tract that splits, merges, or shifts cannot be
compared naively across time. All longitudinal analysis — every income trend, every
demographic shift — depends on this being solved correctly.

**Approach: population-weighted areal interpolation**

1. Download tract shapefiles for all five census years from Statistics Canada (Boundary
   Files, cartographic or digital boundary — be consistent across years).
2. Reproject all geometries to **EPSG:32617** (UTM Zone 17N). All spatial work stays in
   this CRS internally; WGS84 only appears at API output.
3. Choose 2021 as the target year (most recent, largest coverage).
4. For each source year, compute pairwise geometric intersections with 2021 tracts.
5. For each intersection fragment, compute the fraction of the source tract's area it
   represents. Use a population surface (dissemination area population counts work well)
   to weight the redistribution — pure area weighting assumes uniform population density,
   which is wrong for Toronto.
6. Apply the weights to redistribute indicator values (income, education, demographics)
   from source-year tracts into 2021 tract geometries.
7. Store the crosswalk table in DuckDB: `(source_year, source_tractid, target_tractid,
   weight)`. Every subsequent cross-year join uses this table, never raw tract IDs.

**Hard rule (from CLAUDE.md):** no tract-level data is ever joined across years without
going through the harmonized crosswalk. Enforce this with a dbt macro or a custom dbt
test that detects direct year-to-year joins on raw tract IDs.

This work belongs in `pipeline/flows/harmonize.py` and a staging model
`dbt/models/staging/stg_tract_crosswalk.sql`.

---

### 2. Data ingestion (`pipeline/flows/ingest.py`)

Implement the three source extractors as idempotent Prefect tasks. Each task must be
safe to re-run: check for existing raw data before downloading, use stable filenames
keyed by year or version, and never overwrite a file that already passed validation.

**Statistics Canada Census**

- Source: Census Profile (table 98-316) and boundary files.
- Variables of interest: median household income (before and after tax), low-income
  measure (LIM), highest certificate/diploma/degree, age distribution, dwelling counts,
  mode of transport, immigration status.
- Format: bulk CSV download by geography level; join to tract IDs via geographic
  attribute files.
- Years: 2001, 2006, 2011, 2016, 2021. Note that 2011 has the National Household Survey
  (voluntary) rather than the long-form census — this affects data quality and should be
  flagged in the data dictionary.

**Toronto Open Data**

- Source: City of Toronto Open Data portal (CKAN API, no key required).
- Datasets: building permits (issued by address), 311 service requests (by category and
  ward/address).
- These are point-level records; they must be spatially joined to 2021 tract boundaries
  to produce tract-level counts. Do the join in DuckDB using the spatial extension after
  geocoding or using the provided coordinates.

**CMHC**

- Source: CMHC Housing Market Information Portal.
- Variables: average rent by bedroom type, vacancy rate, rental universe size.
- Geography: CMHC zones do not align with census tracts — this requires a spatial join
  or lookup table to apportion CMHC zone values to tracts.

---

### 3. Staging models (`dbt/models/staging/`)

One model per source, applying:
- Type casting and null handling
- Consistent column naming (snake_case, explicit units in name where ambiguous —
  `income_median_cad` not `income`)
- Filtering to Toronto CMA boundary
- CRS validation assertion for any geometry columns

Every staging model needs a `schema.yml` entry with column descriptions before
the model is considered complete (hard rule from CLAUDE.md).

---

### 4. Mart models (`dbt/models/marts/`)

Mart models assemble tract-level indicator tables by joining staging models through
the harmonized crosswalk. Key marts to build:

| Model | Description |
|---|---|
| `mart_income_longitudinal` | Median income per 2021 tract per census year, harmonized |
| `mart_demographics_longitudinal` | Age, immigration, education per tract per year |
| `mart_housing_pressure` | Rent, vacancy, permit activity per tract |
| `mart_tract_indicators` | Wide denormalized table joining all indicators — what the API reads |

Each mart model should have dbt tests for: not-null on tract ID and year, unique
on (tract_id, year) where applicable, and accepted value ranges on key indicators
(e.g. income > 0, vacancy_rate between 0 and 1).

---

### 5. Analytics (`analytics/`)

Once mart models are stable, two analytical layers:

**OLS regression** — baseline income change model. Response: income change 2001→2021.
Predictors: initial income, education level, housing stock age, distance to CBD.
Use statsmodels. Output: coefficient table, residuals per tract (stored in DuckDB).

**Geographically Weighted Regression (GWR)** — spatially varying coefficients using
mgwr. Same specification as OLS but the bandwidth and coefficients vary by location.
This is the methodologically interesting result: it shows *where* different factors
dominate neighbourhood change. Output: per-tract coefficient maps (stored in DuckDB,
served as a column in `mart_tract_indicators`).

Both scripts should be runnable standalone (`uv run python analytics/ols.py`) and
as Prefect tasks in the main pipeline flow.

---

### 6. API (`api/`)

Expand `api/main.py` with two routers:

- `api/routers/tracts.py` — serves GeoJSON tract boundaries (from 2021 shapefiles,
  transformed to WGS84 at this layer only).
- `api/routers/indicators.py` — serves indicator data for a given tract or all tracts,
  optionally filtered by year.

Keep responses lean: the frontend will request all tracts at once for the choropleth,
so return a GeoJSON FeatureCollection with indicator values in feature properties.
Consider tiling or simplification if geometry payload is large.

---

### 7. Frontend (`frontend/`)

The MapLibre GL map is initialized and centred on Toronto. Next steps:

- Add a GeoJSON source pointing to the tracts endpoint.
- Build a choropleth layer with a colour scale mapped to the selected indicator.
- Add a year selector (time slider or dropdown) that triggers an API call and
  re-renders the fill layer.
- Add a tract click handler that shows a panel with the full indicator history
  for that tract.

---

## What Is Not Yet Built

| Component | Status |
|---|---|
| Tract boundary harmonization | Not started — highest priority |
| Census ingestion | Stub only |
| Toronto Open Data ingestion | Stub only |
| CMHC ingestion | Stub only |
| All dbt models | Empty schema.yml placeholders only |
| OLS / GWR scripts | Directory exists, no code |
| API tract + indicator endpoints | Health endpoint only |
| Frontend choropleth + controls | Map canvas only |
| pre-commit hooks (secret scan, dbt schema check) | Not yet configured |
| MCP servers (fetch, github) | Not yet installed |
