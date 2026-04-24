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
- Python version: 3.11+

## Key Concepts Claude Must Understand
- Census tracts change boundaries between cycles (2001, 2006, 2011, 2016, 2021)
- Boundary harmonization is the hardest problem — never assume tract IDs 
  are stable across years without checking
- All spatial data uses EPSG:32617 (UTM Zone 17N) internally; 
  WGS84 (4326) only at API output

## Data Sources
- Statistics Canada Census (income, education, demographics)
- Toronto Open Data (building permits, 311 requests)
- CMHC (rent, vacancy rates)

## Repo Layout
/pipeline        # Prefect flows
/pipeline/flows  # one file per data source
/dbt             # dbt project root
/dbt/models/staging    # raw → cleaned
/dbt/models/marts      # tract-level indicators
/analytics       # OLS + GWR scripts
/api             # FastAPI app
/frontend        # MapLibre dashboard
/data/raw        # never committed, gitignored
/data/processed  # intermediate, gitignored
/docs            # methodology notes, data dictionaries

## Commands
- Install deps: `make install` (runs `uv sync` + `npm install` in frontend/)
- Run pipeline: `uv run python -m pipeline.flows.main`
- Run dbt: `uv run dbt run --profiles-dir dbt --project-dir dbt`
- Run tests (Python): `uv run pytest`
- Run tests (dbt): `uv run dbt test --profiles-dir dbt --project-dir dbt`
- Start API: `uv run uvicorn api.main:app --reload`
- Start frontend dev server: `cd frontend && npm run dev`
- All common tasks: `make <target>` (see Makefile)

## Hard Rules
- Every dbt model must have a schema.yml with column descriptions
- Spatial joins always validate CRS before executing
- No tract-level data is ever joined across years without harmonization
- All pipeline steps must be idempotent