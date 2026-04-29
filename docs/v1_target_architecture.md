# Drift V1 Target Architecture

> **Note:** This document describes the Phase 2–3 target architecture — the point
> at which dbt, Prefect, FastAPI, and the full frontend are all in place. The
> current work (Phase 0) is intentionally simpler: plain Python scripts, DuckDB,
> and a static HTML map. Use `docs/next_steps.md` for what to build right now.
> Return to this document when Phase 0 is complete and harmonization is working.

## Purpose

This document turns Drift from a research scaffold into a buildable v1 system.
It defines the smallest architecture that is worth implementing end-to-end:

- one working Census ingest path
- one working transformation path
- one working API contract
- one working frontend map layer

V1 is intentionally narrow. It should prove that the core tract-level data path is
correct before the project expands into longitudinal harmonization, current-activity
sources, or spatial regression outputs.

## V1 Scope

V1 should answer one question reliably:

Can we load 2021 Census Profile data, derive tract-level indicators for the Toronto
CMA, serve them from an API, and render them on a map?

Included in v1:

- 2021 Census only
- Toronto CMA census tracts only
- DA-level ingest from the Ontario bulk profile CSV
- DA to CT mapping
- tract-level additive count rollups
- a small set of derived indicators
- one tract geometry endpoint
- one indicator endpoint
- one frontend choropleth

Explicitly excluded from v1:

- 2001 to 2021 longitudinal comparisons
- tract harmonization across years
- building permits
- affordable housing pipeline
- OLS and GWR outputs
- user-defined dashboards
- production deployment concerns beyond local reproducibility

## Architectural Principles

### 1. Prefect orchestrates, modules implement

Prefect flows should schedule and sequence work. They should not contain the main data
logic. Data loading, spatial processing, and validation should live in regular Python
modules that are importable and testable without Prefect.

### 2. DuckDB is the system of record

All durable local outputs should land in DuckDB:

- raw source tables
- derived lookup tables
- dbt models
- API-serving tables
- run metadata

Intermediate files may exist during ingestion, but DuckDB is the authoritative state.

### 3. dbt owns relational transformation contracts

dbt should own:

- source declarations
- staging cleanup
- intermediate rollups
- marts
- schema documentation
- data tests

Python should prepare raw inputs and spatial lookup tables. dbt should handle the
repeatable SQL transformations after that.

### 4. One source of geometry truth per layer

For v1, tract geometry should have one canonical representation in the warehouse:

- internal storage: projected geometry plus WKT or WKB for reproducibility
- API output: GeoJSON in EPSG:4326

The frontend should not have to reconstruct tract shapes from multiple places.

### 5. Every layer needs an explicit contract

The repo should make these contracts obvious:

- pipeline writes named raw tables
- dbt reads named sources and produces named marts
- API reads one stable mart or serving view
- frontend consumes typed endpoint responses

If a layer changes shape, the next layer should fail loudly.

## Proposed Folder Structure

The current top-level repo structure is fine, but the Python pipeline needs one more
level of separation between orchestration and implementation.

```text
pipeline/
  flows/
    census.py
    transform.py
    main.py
  io/
    census_profile.py
    boundaries.py
    duckdb_writer.py
  spatial/
    crs.py
    da_ct_map.py
  validation/
    census_profile.py
    geometry.py
  models/
    run_manifest.py

dbt/
  models/
    staging/
      stg_census_profile.sql
      stg_tract_boundaries.sql
      schema.yml
    intermediate/
      int_census_ct_counts.sql
      int_census_indicators.sql
      schema.yml
    marts/
      mart_tract_dashboard.sql
      schema.yml
  seeds/
    characteristic_id_catalog.csv

api/
  main.py
  routers/
    health.py
    tracts.py
    indicators.py
  schemas/
    tract.py
    indicator.py
  db.py

frontend/
  src/
    main.ts
    api/
      client.ts
      types.ts
    map/
      layers.ts
      colors.ts
    state/
      app.ts

tests/
  pipeline/
  api/
  dbt/
```

## Runtime Shape

### Ingest flow

`pipeline/flows/census.py` should do only this:

1. validate that expected raw files exist
2. call Python loaders
3. write raw warehouse tables
4. log counts and validation results

The flow should not own the details of CSV parsing, reprojection, or DA to CT logic.

### Transform flow

`pipeline/flows/transform.py` should:

1. run `dbt seed`
2. run `dbt build` for the Census subset
3. stop on failure
4. publish a simple success artifact

For v1, `dbt build` is better than splitting `run` and `test` because the intended
contract is "models plus tests must succeed together."

### API runtime

FastAPI should expose only the minimum useful surface:

- `GET /health`
- `GET /tracts`
- `GET /indicators`

The API should read from stable serving tables or views rather than assembling complex
queries inline in route handlers.

### Frontend runtime

The frontend should:

1. fetch tract geometry once
2. fetch one selected indicator for one census year
3. join data to geometry by `ctuid`
4. render a choropleth
5. show a hover tooltip with tract name and indicator value

That is enough to prove the dashboard architecture before adding filters and panels.

## Warehouse Design

V1 should use a small, explicit warehouse shape.

### Raw tables written by Python

`raw_census_profile`

- `census_year`
- `dauid`
- `characteristic_id`
- `count_total`
- `data_quality_flag`

`raw_tract_boundaries`

- `census_year`
- `ctuid`
- `ctname`
- `dguid`
- `geom_wkt`

`raw_da_ct_map`

- `dauid`
- `ctuid`

`raw_pipeline_runs`

- `run_id`
- `flow_name`
- `started_at`
- `finished_at`
- `status`
- `row_count`
- `notes`

The first three are data tables. The run table is operational metadata and will make
the project feel much more real.

### dbt source layer

dbt sources should point at those raw tables directly. The names should be stable and
documented so every later model depends on a clear contract.

### dbt staging layer

`stg_census_profile`

- joins `raw_census_profile` to `raw_da_ct_map`
- joins `characteristic_id_catalog`
- filters `role != 'skip'`
- keeps one row per `(census_year, dauid, ctuid, characteristic_id)`

`stg_tract_boundaries`

- selects canonical tract boundary rows for the CMA
- exposes geometry fields needed by API serving

### dbt intermediate layer

`int_census_ct_counts`

- aggregates additive counts from DA to CT
- one row per `(ctuid, census_year, characteristic_id)`

`int_census_indicators`

- pivots or derives the first indicator set from counts
- should start small:
  - total population
  - share age 25 to 44
  - share 65 and over
  - renter share
  - bachelor's degree or higher share
  - share spending 30% or more on shelter

V1 should prefer a short list of trustworthy indicators over a broad but unstable mart.

### dbt mart layer

`mart_tract_dashboard`

- one row per `(ctuid, census_year)`
- contains tract label fields plus derived indicators
- is the primary API-serving relation for tabular attributes

If geometry is kept outside the mart for cleanliness, create a separate serving view
such as `mart_tract_geometry`.

## API Contracts

The biggest missing piece today is a clear backend contract for the frontend.

### `GET /tracts?year=2021`

Returns tract geometry and labels.

Suggested response shape:

```json
{
  "year": 2021,
  "features": [
    {
      "ctuid": "5350001.00",
      "ctname": "0001.00",
      "geometry": {}
    }
  ]
}
```

### `GET /indicators?year=2021&metric=renter_share`

Returns one metric keyed by tract.

Suggested response shape:

```json
{
  "year": 2021,
  "metric": "renter_share",
  "values": [
    {
      "ctuid": "5350001.00",
      "value": 0.62,
      "is_long_form": true,
      "data_quality_flag": null
    }
  ]
}
```

This split keeps geometry and attributes separate, which is easier to debug and cache
locally than one giant GeoJSON response with all indicators embedded.

## Frontend Contracts

The frontend does not need a full app architecture yet, but it does need a stable data
flow.

### Minimum app state

- selected year
- selected metric
- tract geometry
- indicator values
- loading state
- error state

### First UI

V1 should include:

- a full-screen map
- a metric dropdown
- a year control fixed to 2021 for now
- a legend
- a hover tooltip

The map layer logic should live in one file so styling decisions are not mixed into the
fetch code.

## Testing Strategy

The current repo has almost no executable guardrails. V1 needs a few high-leverage ones.

### Python tests

- raw file validation catches missing files and missing columns
- DA to CT map has unique `dauid`
- Toronto tract boundary filter returns expected non-zero rows

### dbt tests

- `not_null` on all grain columns
- `unique` on model grains
- accepted `census_year`
- accepted `role`
- tract counts in plausible range
- indicator percentages between 0 and 1

### API tests

- `GET /health` returns 200
- `GET /tracts` returns features with `ctuid`
- `GET /indicators` rejects unknown metrics

V1 does not need exhaustive coverage. It does need enough tests that broken contracts
are caught quickly.

## What To Defer Until V1 Is Stable

These are good ideas, but they should stay out of the critical path:

- cross-year harmonization
- 2011 NHS confidence interval handling
- permit geocoding fallbacks
- quarterly affordable housing snapshots
- OLS and GWR integration
- map-side multi-indicator comparison tools

If these stay in scope too early, the project will keep feeling broad and unfinished.

## First Five Implementation Milestones

### Milestone 1: Make Census ingest a real module boundary

Goal:
move CSV loading, tract loading, and DA to CT mapping into regular Python modules under
`pipeline/io`, `pipeline/spatial`, and `pipeline/validation`.

Done when:

- Prefect flow becomes thin orchestration
- raw tables are written consistently
- raw run metadata is recorded

### Milestone 2: Build the first dbt path

Goal:
create the first executable dbt graph for 2021 Census.

Done when:

- `stg_census_profile.sql` exists
- `stg_tract_boundaries.sql` exists
- `int_census_ct_counts.sql` exists
- `int_census_indicators.sql` exists
- `mart_tract_dashboard.sql` exists
- `dbt build` succeeds locally

### Milestone 3: Define the serving contract

Goal:
make the API read from one stable mart and expose two useful endpoints.

Done when:

- geometry endpoint returns tract features
- indicator endpoint returns one metric keyed by `ctuid`
- route handlers do not contain ad hoc transformation logic

### Milestone 4: Render one real dashboard slice

Goal:
show one working choropleth in the frontend.

Done when:

- frontend loads tract geometry and one metric
- choropleth renders
- legend and tooltip work
- failures are visible in the UI instead of silent

### Milestone 5: Add guardrails

Goal:
make breakage obvious.

Done when:

- Python tests run
- dbt tests run
- API smoke tests run
- `just test` and `just dbt-test` are meaningful

## Recommended Immediate Next Task

The best next step is not to design more.

It is to implement the first real vertical slice:

`raw_census_profile -> stg_census_profile -> int_census_ct_counts -> int_census_indicators -> mart_tract_dashboard -> GET /indicators -> choropleth`

That slice will expose the real architectural pain points much faster than more planning
will.
