# Drift — Neighbourhood Change Dashboard

## Project Goal
Reproducible pipeline exposing tract-level indicators of neighbourhood 
change in Toronto via an interactive dashboard. NOT about labelling 
gentrification — about giving users data to draw their own conclusions.

## Architecture Overview
[Data Sources] → [Prefect Orchestration] → [DuckDB + dbt] → [FastAPI] → [MapLibre GL]

## Stack
- Orchestration: Prefect
- Storage: DuckDB
- Transformations: dbt (with DuckDB adapter)
- Spatial: GeoPandas, shapely
- Analytics: statsmodels (OLS), mgwr (GWR)
- API: FastAPI
- Frontend: MapLibre GL JS
- Python version: 3.12

## Key Concepts Claude Must Understand
- Census tracts change boundaries between cycles (2001, 2006, 2011, 2016, 2021)
- Boundary harmonization is the hardest problem — never assume tract IDs
  are stable across years without checking
- The Canadian Longitudinal Census Tract Database covers 2001–2016;
  a 2016→2021 extension must be built or validated separately
- All spatial data uses EPSG:32617 (UTM Zone 17N) internally;
  WGS84 (4326) only at API output
- Never interpolate percentages, medians, or ratios directly across tract
  boundaries — always harmonize additive numerators and denominators first,
  then calculate derived indicators after harmonization
- 2011 used the National Household Survey (voluntary) — flag in UI and
  data dictionary wherever 2011 data appears
- GWR outputs are exploratory spatial relationships, not causal claims

## Data Sources

### Core — Census Structural Spine (manual trigger, every 5 years)
- Statistics Canada Census Profile (income, education, demographics, tenure,
  shelter-cost burden, dwelling type, immigration status, age structure)
- Statistics Canada Boundary Files (tract and dissemination area geometries)

### Core — Current Activity (automated, monthly/quarterly)
- Toronto Building Permits — Active and Cleared (monthly)
- Toronto Address Points / One Address Repository (geocoding fallback)
- Affordable Housing Pipeline (quarterly)

### Optional Later
- Inside Airbnb Toronto (short-term rental pressure, quarterly)
- RentSafeTO (rental building conditions)

### Demoted / Not Core
- CMHC: too spatially coarse for tract-level claims; acceptable for
  city/zone-level context only, not a pipeline dependency
- 311 requests: coverage and reporting-bias limitations make it weak
  as a neighbourhood-change source

## Repo Layout
/pipeline/flows/census.py          # Census structural ingest (manual)
/pipeline/flows/harmonize.py       # Crosswalk build (manual, per cycle)
/pipeline/flows/permits.py         # Building permits ingest (monthly)
/pipeline/flows/affordable_housing.py  # Affordable housing ingest (quarterly)
/pipeline/flows/transform.py       # dbt run + test (triggered by ingest)
/pipeline/flows/analytics.py       # OLS + GWR (triggered after Census marts)
/pipeline/flows/main.py            # Entry point
/dbt/models/staging/               # raw → cleaned (one model per source)
/dbt/models/intermediate/          # harmonized components, geocoded permits
/dbt/models/marts/                 # tract-level indicator tables
/analytics/ols.py                  # OLS regression script
/analytics/gwr.py                  # GWR script
/api/                              # FastAPI app
/frontend/                         # MapLibre dashboard
/data/raw/                         # never committed, gitignored
/data/processed/                   # intermediate, gitignored
/data/seeds/                       # dbt seeds (indicator catalog, crosswalk seeds)
/docs/                             # methodology notes, data dictionaries

## Commands
- Install deps: `just install` (runs `uv sync` + `npm install` in frontend/)
- Run census ingest: `uv run python -m pipeline.flows.census`
- Run permits ingest: `uv run python -m pipeline.flows.permits`
- Run transform: `uv run python -m pipeline.flows.transform`
- Run dbt only: `uv run dbt run --profiles-dir dbt --project-dir dbt`
- Run tests (Python): `uv run pytest`
- Run tests (dbt): `uv run dbt test --profiles-dir dbt --project-dir dbt`
- Start API: `uv run uvicorn api.main:app --reload`
- Start frontend dev server: `cd frontend && npm run dev`
- All common tasks: `just <target>` (see justfile)

## Hard Rules
- Every dbt model must have a schema.yml with column descriptions
- Spatial joins always validate CRS before executing
- No tract-level data is ever joined across years without harmonization
- All pipeline steps must be idempotent
- Never interpolate percentages, medians, or ratios — harmonize additive
  components first, then derive indicators in dbt intermediate/mart models
- dbt tests must assert crosswalk weights sum to 1.0 per source tract
- No direct cross-year joins on raw tract IDs (enforce with a dbt test)