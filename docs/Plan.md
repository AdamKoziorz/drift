# Drift Project Plan

## 1. Recommended Data Sources

Drift should use the Census as its structural research spine, then layer in higher-frequency civic data that describes current development pressure. The project should not try to make every source answer the same question. Census data explains long-run neighbourhood change; permits and housing pipeline data explain what is happening now.

### Core Source: Statistics Canada Census

Use Census Profile data, boundary files, geographic attributes, and dissemination area or dissemination block population surfaces for:

- Income and low-income indicators
- Education attainment
- Visible minority and immigration indicators
- Age structure
- Tenure
- Shelter-cost burden
- Dwelling type, period of construction, and dwelling value
- Population, household, and dwelling denominators

This source supports the Zhong-style GWR methodology and the longitudinal dashboard. It should be the only source used for core tract-level socioeconomic change claims.

Important note: harmonize additive numerators and denominators first, then calculate rates or averages. Do not interpolate percentages, medians, or ratios directly.

### Strong Add-On Source: Toronto Building Permits

Use Toronto Building Permits as the main current activity source.

Relevant datasets:

- Building Permits - Active Permits
- Building Permits - Cleared Permits
- Toronto Address Points / One Address Repository

Use cases:

- Monthly tract-level permit counts
- Dwelling units created
- Dwelling units lost
- Net units created
- Demolition permits
- Residential renovation intensity
- New building permits
- Permit review and inspection durations
- Active construction pressure

This source is valuable because it has dates, addresses or GeoIDs, permit types, proposed/current use fields, and dwelling unit changes. It also creates a real recurring pipeline, which keeps the project useful between Census releases.

Verified useful fields in active permits, cleared permits since 2017, and the historic cleared permits CSV include:

- `PERMIT_NUM`
- `REVISION_NUM`
- `PERMIT_TYPE`
- `STRUCTURE_TYPE`
- `WORK`
- `STREET_NUM`
- `STREET_NAME`
- `STREET_TYPE`
- `STREET_DIRECTION`
- `POSTAL`
- `GEO_ID`
- `WARD_GRID`
- `APPLICATION_DATE`
- `ISSUED_DATE`
- `COMPLETED_DATE`
- `STATUS`
- `DESCRIPTION`
- `CURRENT_USE`
- `PROPOSED_USE`
- `DWELLING_UNITS_CREATED`
- `DWELLING_UNITS_LOST`
- `EST_CONST_COST`
- `ASSEMBLY`
- `INSTITUTIONAL`
- `RESIDENTIAL`
- `BUSINESS_AND_PERSONAL_SERVICES`
- `MERCANTILE`
- `INDUSTRIAL`
- `INTERIOR_ALTERATIONS`
- `DEMOLITION`
- `BUILDER_NAME` in newer active and cleared datasets

Implementation caveats:

- `DWELLING_UNITS_CREATED` and `DWELLING_UNITS_LOST` are exposed as text and must be cleaned before aggregation.
- `EST_CONST_COST` is messy and includes placeholder text, so it should not be used in the first implementation.
- Permit records do not expose point geometry directly.
- `GEO_ID` exists on permit records, but the join to current Address Points needs validation before the pipeline relies on it.
- If `GEO_ID` does not join reliably, fall back to structured address matching using street number, street name, street type, and direction.

### Strong Add-On Source: Affordable Housing Pipeline

Use the Affordable Housing Pipeline as a quarterly counter-pressure layer.

Use cases:

- Approved affordable rental units by tract
- Rent-Geared-to-Income units by tract
- Rent-controlled market homes by tract
- Affordable housing activity near census tracts showing high pressure
- Comparison between market development and affordable supply

This source is especially useful because it prevents the dashboard from becoming only a market-pressure map. It adds policy relevance and makes the analysis more balanced.

Verified useful fields include:

- `Project ID`
- `Addresses`
- `Anchor Address`
- `Status`
- `Ward Number`
- `Ward Name`
- `Affordable Homes Approved`
- `Rent-Controlled Market Units Approved`
- `RGI Homes Approved`
- `geometry`

Implementation caveats:

- The dataset has point geometry, so tract assignment should be straightforward.
- The available schema does not include approval date, expected completion date, completion date, or a general total-units field.
- Quarterly change should be tracked by snapshotting the dataset over time, not by assuming the dataset contains a full historical time series.
- The first dashboard metrics should focus on approved affordable homes, approved rent-controlled market units, and approved RGI homes by tract.

### Investigate, But Do Not Rely On Initially: Development Pipeline

The City of Toronto Development Pipeline is methodologically valuable because it tracks proposed, approved, active, under-construction, and built projects. However, the open-data dataset page appears retired, so ingestion feasibility needs to be validated before making it a core dependency.

Use cases if machine-readable records are available:

- Major proposed residential units
- Project status and stage
- Non-residential gross floor area
- Development pressure before permits are issued
- Growth management area analysis

Until ingestion is proven, treat this as a research/reference source rather than a pipeline dependency.

Important caveat: the official City Planning Development Pipeline page and annual bulletin are available, but the old Open Data dataset page appears retired. Do not include this in the automated pipeline until machine-readable project-level records are located and tested.

### Supporting Source: Toronto Address Points

Use Toronto Address Points / One Address Repository to locate permit records when direct geometry is unavailable.

Verified useful fields include:

- `ADDRESS_POINT_ID`
- `ADDRESS_ID`
- `ADDRESS_STRING_ID`
- `ADDRESS_NUMBER`
- `LINEAR_NAME_FULL`
- `LINEAR_NAME`
- `LINEAR_NAME_TYPE`
- `LINEAR_NAME_DIR`
- `GENERAL_USE`
- `ADDRESS_CLASS`
- `ADDRESS_FULL`
- `WARD`
- `WARD_NAME`
- `geometry`

Implementation caveats:

- The sampled Address Points schema does not include a field literally named `GEO_ID`.
- The permit `GEO_ID` may refer to an older or internal address identifier. This must be validated by sampling joins before implementation.
- If `GEO_ID` does not join cleanly, use Address Points for deterministic or fuzzy address matching.

### Optional Later Sources

Inside Airbnb can be added later as a short-term rental pressure layer. RentSafeTO can be added as a rental building condition layer. Both are interesting, but they should come after the Census, permits, and affordable housing pipeline are working.

CMHC and 311 should not be core sources. CMHC is valuable for city or zone-level rental-market context, but it is too coarse for tract-level claims. 311 is useful for service-demand analysis, but it has coverage, category, and reporting-bias limitations that make it weak as a neighbourhood-change source.

MPAC / property assessment data should also stay out of the core source list. MPAC assessment values are not a clean open-data feed for parcel-level longitudinal analysis, and current Toronto property assessments for the 2026 tax year continue to use the January 1, 2016 valuation date unless a property has changed. That makes MPAC weak as a current market-pressure source and awkward as a reproducible open pipeline dependency. If property assessment becomes important later, treat it as a separate feasibility investigation rather than a planned source.

### Field Verification Summary

The initial implementation should be based only on fields verified in machine-readable schemas.

Strong verified current-pressure fields:

- permit application, issued, and completed dates
- permit type and work type
- structure type
- current and proposed use
- dwelling units created and lost
- residential and demolition numeric fields
- affordable homes approved
- rent-controlled market units approved
- RGI homes approved
- point geometry for affordable housing projects
- address point geometry for municipal addresses

Fields or assumptions not yet safe:

- direct permit point geometry
- reliable permit `GEO_ID` to Address Points join
- clean permit construction cost
- affordable housing approval/completion dates
- full affordable housing historical time series
- machine-readable project-level Development Pipeline records

## 2. Technical Considerations And Lessons

### Boundary Harmonization Is The Main Research Challenge

Census tracts change between cycles. Directly joining tract IDs across 2001, 2006, 2011, 2016, and 2021 is not valid. Every cross-year comparison must use a harmonized geography.

Preferred approach:

- Use 2021 tracts as the current reference geography.
- Use the Canadian Longitudinal Census Tract Database for 2001-2016 where possible, but validate it before Phase 3 depends on it.
- Build or validate a 2016-to-2021 extension using Statistics Canada geography and population surfaces.
- Store crosswalks in DuckDB.
- Add dbt tests that prevent direct raw tract ID joins across years.

The Canadian Longitudinal Census Tract Database appears promising: the Borealis record includes machine-readable `.tab` crosswalk files such as `cw_01_to_16_ct.tab`, `cw_06_to_16_ct.tab`, and `cw_11_to_16_ct.tab`, with four variables and documented observations. However, it must be confirmed in Phase 0 that the files can be downloaded programmatically, cover the Toronto CMA records needed by Drift, expose usable tract identifiers, and can be loaded into DuckDB without manual cleanup. If this validation fails, Phase 3 becomes much larger because Drift must build its own 2001-2016 harmonization instead of only extending/validating 2016-2021.

### Rates And Medians Need Special Handling

Many attractive indicators are not additive. This matters a lot.

Safe:

- Counts
- Totals
- Numerators and denominators

Handle carefully:

- Percentages
- Averages
- Ratios

Unsafe without special methods:

- Medians
- Percentiles
- Already-calculated rates

The pipeline should ingest and harmonize component parts whenever possible, then calculate indicators after harmonization.

### CRS Discipline Is Non-Negotiable

All internal spatial work should use EPSG:32617. API output should use EPSG:4326. Every spatial join should validate CRS before it runs.

This project should teach:

- CRS validation
- reprojection
- point-in-polygon joins
- polygon intersections
- area and population-weighted interpolation
- GeoJSON export
- geometry simplification for web delivery

### DuckDB Should Be The Analytical Hub

DuckDB should hold:

- raw metadata tables
- staging tables
- harmonized indicators
- tract geometries
- monthly permit aggregates
- quarterly affordable housing aggregates
- GWR and OLS outputs

DuckDB spatial extension should be used for repeatable tract joins and API-ready queries where practical. GeoPandas can still be used for complex harmonization tasks.

### dbt Should Own Transformations And Tests

dbt should handle:

- staging models
- intermediate models
- marts
- schema documentation
- data tests
- source freshness where applicable
- indicator definitions

Every dbt model must have a schema.yml entry with column descriptions.

Important tests:

- unique keys
- not-null tract IDs and dates
- accepted year/month ranges
- weights sum to 1
- no invalid geometries
- no direct cross-year joins on raw tract IDs
- indicator values within plausible ranges

### Prefect Should Orchestrate Work, Not Hide Logic

Prefect should coordinate tasks, retries, validation gates, and dbt/analytics runs. It should not contain large transformation logic that belongs in dbt or spatial processing modules.

The project should teach:

- parameterized flows
- idempotent downloads
- retries
- artifacts and logs
- scheduled flows
- manual flows
- dependency gates
- running dbt from orchestration
- separating slow rebuilds from routine refreshes

### GWR Should Be Exploratory

The Zhong thesis methodology is a useful model, but Drift should avoid implying causality. GWR outputs should be presented as exploratory spatial relationships.

Required diagnostics:

- OLS baseline
- variance inflation factors
- residual maps
- Global Moran's I on residuals
- GWR local R-squared
- local coefficients
- bandwidth and sensitivity notes
- local collinearity warning where feasible

## 3. System Design And Flow

### High-Level Architecture

```text
External sources
  -> Prefect ingestion flows
  -> raw files and raw DuckDB tables
  -> dbt staging models
  -> spatial harmonization and joins
  -> dbt intermediate models
  -> dbt marts
  -> analytics scripts
  -> API tables
  -> FastAPI
  -> MapLibre dashboard
```

### Flow Groups

#### Census Structural Flow

Runs manually when building or rebuilding the longitudinal research layer.

```text
ingest_census_year(year)
  -> download Census Profile data
  -> download geographic attributes
  -> download tract boundaries
  -> download DA/DB population surfaces
  -> validate raw files
  -> load raw tables to DuckDB
```

#### Harmonization Flow

Runs manually or when the reference census year changes.

```text
build_crosswalk(source_year, target_year)
  -> validate CRS
  -> validate source and target geometries
  -> intersect source and target geometries
  -> apply DA/DB population weighting
  -> validate weights sum to 1
  -> write crosswalk to DuckDB
```

#### Current Activity Flow

Runs monthly.

```text
ingest_permits()
  -> fetch active permits
  -> fetch cleared permits
  -> fetch address points if updated
  -> normalize permit fields
  -> geocode or join to address points
  -> spatially join points to reference tracts
  -> write monthly tract aggregates
```

#### Affordable Housing Flow

Runs quarterly.

```text
ingest_affordable_housing_pipeline()
  -> fetch latest CSV or GeoJSON
  -> validate geometry and dates
  -> spatially join to reference tracts
  -> write quarterly tract aggregates
```

#### Transform Flow

Runs after successful ingestion.

```text
transform()
  -> dbt seed
  -> dbt run
  -> dbt test
```

#### Analytics Flow

Runs after Census marts are valid.

```text
analytics()
  -> run OLS
  -> run GWR
  -> calculate diagnostics
  -> write outputs to DuckDB
```

### Data Model

Suggested dbt structure:

```text
dbt/models/staging/
  stg_census_profile.sql
  stg_tract_boundaries.sql
  stg_tract_crosswalk.sql
  stg_permits_active.sql
  stg_permits_cleared.sql
  stg_address_points.sql
  stg_affordable_housing_pipeline.sql

dbt/models/intermediate/
  int_census_harmonized_components.sql
  int_census_indicators.sql
  int_permits_geocoded.sql
  int_permits_tract_month.sql
  int_affordable_housing_tract_quarter.sql

dbt/models/marts/
  mart_census_change.sql
  mart_gwr_outputs.sql
  mart_current_development_pressure.sql
  mart_tract_dashboard.sql
```

### API Design

Minimum endpoints:

```text
GET /health
GET /tracts
GET /indicators/census?period=2001_2021&indicator=income
GET /indicators/current?window=12m&layer=permits
GET /tracts/{tract_id}
GET /metadata/indicators
GET /metadata/sources
```

The frontend should request tract geometries separately from indicator values if payload size becomes an issue. Start with GeoJSON, then move to simplified GeoJSON or vector tiles only if performance requires it.

### UI Design

Do not use one universal time slider. It will make five-year Census data feel stale and monthly permit data feel mismatched.

Use two primary modes:

#### Change Mode

Purpose: show long-run Census-based neighbourhood change.

Controls:

- Period: 2001-2016, 2006-2021, 2001-2021
- Indicator: income, dwelling value, education, visible minority, rent burden, tenure
- Method layer: raw change, percentile rank change, Zhong-style class, GWR coefficient, local R-squared

Map:

- tract choropleth
- harmonization confidence styling
- click panel with Census timeline and methodology notes

#### Current Pressure Mode

Purpose: show recent development and housing activity.

Controls:

- Window: last 3 months, 12 months, 36 months, since 2021
- Layer: permits, units created, units lost, demolitions, affordable pipeline
- Optional backdrop: selected Census vulnerability/change layer

Map:

- tract fill for summarized activity
- point layer for permits or affordable projects
- click panel with recent activity and historical context

Recommended first screen:

- Full-screen Toronto map
- Left sidebar with mode tabs
- Top compact control bar
- Right detail panel on tract click
- Legend and source/vintage labels always visible

## 4. Development Phases

The project is built as a sequence of self-contained milestones. Each phase ends
with something you can run, inspect, and understand before the next phase begins.
The bottlenecks are not boilerplate — they are methodology decisions, Census variable
crosswalks, boundary harmonization, and checking that outputs are statistically
and spatially defensible.

### Phase 0: Single-Year Proof of Concept (Current)

Goals:

- Load 2021 census data into DuckDB.
- Calculate 3–5 tract-level indicators.
- Render a working choropleth on a static HTML page.

Stack: plain Python scripts, DuckDB, GeoPandas, static HTML + MapLibre from CDN.
No orchestration, no dbt, no API.

Deliverables:

- `pipeline/flows/census.py` runs end-to-end
- `raw_census_profile`, `raw_tract_boundaries`, `raw_da_ct_map` tables populated
- CT-level indicator table computed in DuckDB SQL
- GeoJSON export of indicators joined to geometry
- Static HTML map rendering a choropleth

Milestone: the dashboard can show one real indicator for one Census year.

### Phase 1: Second Year and Boundary Harmonization

Goals:

- Add one prior Census year (2016).
- Build or validate a crosswalk table.
- Produce comparable indicators across the two years.

Stack: same as Phase 0, plus crosswalk scripts.

Deliverables:

- 2016 census data ingested
- crosswalk table (dauid/ctuid mapping between years)
- population-weighted areal interpolation for additive counts
- indicator comparison between 2016 and 2021 at 2021 tract boundaries

Milestone: the project can make a defensible cross-year comparison.

### Phase 2: Transformation Layer and Orchestration

Goals:

- Replace ad-hoc SQL with dbt models.
- Add building permits as a live-updating source.
- Introduce Prefect for scheduling.

Stack: dbt (DuckDB adapter), Prefect, Toronto Open Data.

Deliverables:

- dbt staging, intermediate, and mart models for census data
- dbt tests (not-null, unique, crosswalk weights sum to 1)
- building permits ingestion flow
- monthly tract-level permit aggregates
- Prefect scheduled flows

Milestone: the data pipeline can keep updating without manual babysitting.

### Phase 3: Research Layer

Goals:

- Replicate the Zhong-style GWR analysis.
- Store regression outputs in DuckDB for the dashboard.

Stack: statsmodels (OLS), mgwr (GWR).

Deliverables:

- OLS baseline with VIFs and Moran's I
- GWR local coefficients, local R-squared, and residuals
- diagnostic outputs stored in DuckDB
- bandwidth sensitivity documented

Milestone: the dashboard has an exploratory research layer, not just descriptive maps.

### Phase 4: API and Full Frontend

Goals:

- Replace the static HTML map with a FastAPI backend and full MapLibre frontend.
- Add the affordable housing pipeline as a counter-pressure layer.

Stack: FastAPI, uvicorn, TypeScript/Vite, MapLibre GL JS.

Deliverables:

- `/health`, `/tracts`, `/indicators` API endpoints
- tract detail panel
- Change Mode and Current Pressure Mode
- source and vintage labels always visible
- responsive layout

Milestone: a user can explore change and pressure without reading the docs first.

### Phase 5: Deployment

Goals:

- Host the API and frontend.
- Automate scheduled refreshes.

Deliverables:

- hosted frontend (Vercel / Netlify)
- hosted API (Cloud Run / Railway)
- Prefect scheduled flows or GitHub Actions for monthly and quarterly sources
- deployment and maintenance checklist

Milestone: Drift is live and reproducible.

### Suggested Weekly Cadence

Each week should have a small loop:

- 30 minutes: decide the week's concrete target and acceptance criteria.
- 2 hours: implement.
- 1 hour: run tests, inspect outputs, fix obvious problems.
- 1 hour: review methodology, data quality, and edge cases.
- 30 minutes: update docs and write down unresolved questions.

Use AI assistance heavily for:

- SQL query drafting and dbt model scaffolds
- GeoPandas and shapely operations
- API route boilerplate
- frontend component wiring
- explaining unfamiliar library errors

Do not outsource final judgment for:

- whether a Census variable is comparable across years
- whether a harmonization method is statistically valid
- whether a dashboard label overstates the evidence
- whether a source is strong enough for tract-level claims
- whether model outputs are meaningful or just pretty

## Practical Scope Guidance

The important thing is to avoid adding weak sources or new technology too early.
Build the spine first — get one year working completely before adding harmonization,
get harmonization working before adding dbt, get dbt working before adding the API.

Each phase should end with something you could demo. If a phase feels too long,
narrow the deliverables — don't skip the phase.

## Source Links

- Statistics Canada Census: https://www12.statcan.gc.ca/census-recensement/index-eng.cfm
- Statistics Canada GENUINE gentrification measures: https://www150.statcan.gc.ca/n1/pub/82-003-x/2021005/article/00002/tbl/tbl01-eng.htm
- Zhong thesis: https://rshare.library.torontomu.ca/articles/thesis/Exploring_Patterns_of_Gentrification_in_Toronto_2001_to_2016_Through_Geographically_Weighted_Regression/26866669
- Toronto Building Permits - Active Permits: https://data.urbandatacentre.ca/catalogue/city-toronto-building-permits-active-permits
- Toronto Building Permits - Cleared Permits: https://data.urbandatacentre.ca/en/catalogue/city-toronto-building-permits-cleared-permits
- Toronto building permits explainer: https://open.toronto.ca/exploring-cleared-building-permits/
- Toronto Address Points: https://data.urbandatacentre.ca/catalogue/city-toronto-address-points-municipal-toronto-one-address-repository
- Toronto Development Pipeline: https://www.toronto.ca/city-government/data-research-maps/research-reports/planning-development/development-pipeline/
- Affordable Housing Pipeline: https://data.urbandatacentre.ca/en/catalogue/city-toronto-upcoming-and-recently-completed-affordable-housing-units
- RentSafeTO: https://www.toronto.ca/community-people/housing-shelter/rental-housing-rights-information/housing-property-standards/apartment-building-standards/
- Canadian Longitudinal Tract Database: https://borealisdata.ca/dataset.xhtml?persistentId=doi:10.5683/SP/EUG3DT
- MPAC / Toronto property assessment context: https://www.toronto.ca/services-payments/property-taxes-utilities/property-tax/property-assessment-and-appeals/
