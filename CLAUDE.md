# Drift — Neighbourhood Change Dashboard

## Project Goal
Reproducible pipeline exposing tract-level indicators of neighbourhood 
change in Toronto via an interactive dashboard. NOT about labelling 
gentrification — about giving users data to draw their own conclusions.

## Current Phase: Phase 0
Single census year (2021), no orchestration, no API, no dbt.
Goal: load census data into DuckDB, calculate 3–5 indicators at the
tract level, render them on a static HTML map.

Stack in use right now:
- Storage: DuckDB
- Spatial: GeoPandas, shapely
- Python version: 3.12

## Full Architecture (future phases)
[Data Sources] → [Python scripts / Prefect] → [DuckDB + dbt] → [FastAPI] → [MapLibre GL]

Full stack (when complete):
- Orchestration: Prefect
- Storage: DuckDB
- Transformations: dbt (with DuckDB adapter)
- Spatial: GeoPandas, shapely
- Analytics: statsmodels (OLS), mgwr (GWR)
- API: FastAPI
- Frontend: MapLibre GL JS

## Key Concepts Claude Must Understand
- Census tracts change boundaries between cycles (2001, 2006, 2011, 2016, 2021)
- Boundary harmonization is the hardest problem — never assume tract IDs
  are stable across years without checking
- The Canadian Longitudinal Census Tract Database covers 2001–2016;
  a 2016→2021 extension must be built or validated separately
- All spatial data uses EPSG:32617 (UTM Zone 17N) internally;
  WGS84 (4326) only at API/frontend output
- Never interpolate percentages, medians, or ratios directly across tract
  boundaries — always harmonize additive numerators and denominators first,
  then calculate derived indicators after harmonization
- 2011 used the National Household Survey (voluntary) — flag in UI and
  data dictionary wherever 2011 data appears
- GWR outputs are exploratory spatial relationships, not causal claims

## Data Sources

### Phase 0 — In Use Now
- Statistics Canada Census Profile (income, education, demographics, tenure,
  shelter-cost burden, dwelling type, immigration status, age structure)
- Statistics Canada Boundary Files (tract and dissemination area geometries)

### Phase 2 — Current Activity (automated, monthly/quarterly)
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

## Repo Layout (Phase 0)
/pipeline/flows/census.py     # Census ingest — plain Python, run manually
/data/raw/                    # never committed, gitignored
/data/reference/              # stable lookup files (characteristic ID catalog)
/data/processed/              # intermediate, gitignored
/docs/                        # methodology notes, data dictionaries

## Commands
- Install deps: `just install` (runs `uv sync`)
- Run census ingest: `just census`  or  `uv run python -m pipeline.flows.census`
- Run tests: `just test`

## Hard Rules
- Spatial joins always validate CRS before executing
- No tract-level data is ever joined across years without harmonization
- All pipeline steps must be idempotent
- Never interpolate percentages, medians, or ratios — harmonize additive
  components first, then derive indicators
- No direct cross-year joins on raw tract IDs
