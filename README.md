# Drift — Neighbourhood Change Dashboard

Reproducible data pipeline and interactive dashboard tracking neighbourhood change
in Toronto at the census tract level. Surfaces indicators of income change, housing
pressure, and demographic shifts without imposing a definition of gentrification.

## Architecture

```
Statistics Canada Census
Toronto Building Permits      →  Prefect  →  DuckDB  →  dbt  →  FastAPI  →  MapLibre GL
Affordable Housing Pipeline
```

## Quick Start

```bash
winget install Casey.Just   # if not already installed
just install                # uv sync + npm install in frontend/
cp .env.example .env
```

## Key Commands

```bash
just install        # install all dependencies
just api            # start FastAPI dev server
just dev            # start frontend dev server
just dbt-run        # run dbt models
just dbt-test       # run dbt tests
just test           # run Python tests
```

See `justfile` for all available targets.

## Pipeline Flows

| Flow | Trigger | Purpose |
|---|---|---|
| `pipeline/flows/census.py` | Manual (per cycle) | Ingest Statistics Canada Census data |
| `pipeline/flows/harmonize.py` | Manual (per cycle) | Build tract crosswalk |
| `pipeline/flows/permits.py` | Monthly (automated) | Ingest Toronto building permits |
| `pipeline/flows/affordable_housing.py` | Quarterly (automated) | Ingest affordable housing pipeline |
| `pipeline/flows/transform.py` | After any ingest | Run dbt models and tests |
| `pipeline/flows/analytics.py` | After Census marts | Run OLS and GWR |

## Documentation

- [`docs/Plan.md`](docs/Plan.md) — Source of truth: data sources, methodology, development plan
- [`docs/initial_research.md`](docs/initial_research.md) — Feasibility assessment and design decisions
- [`docs/scaffold.md`](docs/scaffold.md) — Repository scaffold state and pipeline architecture

## Data Sources

- **Statistics Canada Census** (2001, 2006, 2011, 2016, 2021) — income, education, demographics
- **Toronto Building Permits** — monthly development activity
- **Affordable Housing Pipeline** — quarterly counter-pressure layer

## Stack

Python 3.12 · Prefect · DuckDB · dbt · GeoPandas · statsmodels · mgwr · FastAPI · MapLibre GL
