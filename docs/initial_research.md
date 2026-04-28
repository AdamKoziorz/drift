# Initial Research — Feasibility, Data Sources & Design Decisions

## Project Premise

Drift is a reproducible pipeline and interactive dashboard tracking neighbourhood change
in Toronto at the census tract level. The framing is deliberately agnostic: surface
indicators (income trajectories, housing pressure, demographic shifts) and let users draw
their own conclusions. It is not a gentrification classifier.

---

## Feasibility Assessment

### Data Sources

All primary sources are free and publicly available. No paid data access is required.

| Source | Cost | Auth |
|---|---|---|
| Statistics Canada Census | Free | None |
| Statistics Canada Boundary Files | Free | None |
| Toronto Open Data (CKAN) | Free | None |
| CMHC Housing Market Information Portal | Free | None |
| Inside Airbnb (Toronto) | Free | None |
| MPAC / Property Assessment (Toronto Open Data) | Free | None |

### Cost

Development cost is effectively $0. Hosting cost for a public deployment:

- **Frontend**: free (GitHub Pages, Netlify, or Vercel — static build)
- **API + DuckDB**: a Hetzner CX22 (~$4/month) or DigitalOcean basic Droplet (~$6/month)
  is sufficient. DuckDB + FastAPI has a very small memory and storage footprint.
- **Prefect Cloud**: free tier allows unlimited flow runs for a personal project.

**Total ongoing cost: $5–10/month.** Well within budget.

### Time Estimate

Bottom-up estimate with LLM assistance:

| Component | Hours |
|---|---|
| Boundary harmonization + crosswalk | 10–20 |
| Census ingestion + variable crosswalk | 6–10 |
| Toronto Open Data ingestion | 3–5 |
| CMHC ingestion | 3–5 |
| Inside Airbnb + MPAC ingestion | 3–5 |
| dbt staging models + schema.yml | 4–6 |
| dbt mart models | 4–6 |
| OLS analytics | 3–5 |
| GWR analytics | 5–10 |
| FastAPI endpoints | 3–5 |
| Frontend (choropleth, time slider, click panel) | 6–10 |
| Testing, integration, debugging | 5–10 |
| **Total** | **55–92 hours** |

The two components with the highest risk of expansion are boundary harmonization (a
research-level problem with many edge cases) and GWR (the `mgwr` library is not
ergonomic and model validation is non-trivial). Both are worth pursuing but should be
time-boxed.

### Tech Stack Assessment

| Tool | Verdict | Notes |
|---|---|---|
| DuckDB | Strong choice | Columnar, embedded, no infra, excellent spatial extension |
| dbt Core | Appropriate | Multi-step transformation logic justifies it; schema.yml overhead is real but manageable |
| GeoPandas + shapely | Correct | Right tool for boundary harmonization and spatial joins |
| FastAPI | Appropriate | Lightweight, sufficient for this workload |
| MapLibre GL | Correct | Free, Mapbox-compatible, actively maintained |
| statsmodels (OLS) | Appropriate | Standard, well-documented |
| mgwr (GWR) | Appropriate | Methodologically the interesting result; ergonomics are rough |
| Prefect | Appropriate with caveats | Adds real value for multi-source scheduling and flow triggers; worthwhile if the goal is to learn it and run automatically |

---

## Data Sources — Detail

### Statistics Canada Census

- **Variables of interest**: median household income (before and after tax), low-income
  measure (LIM), highest certificate/diploma/degree, age distribution, dwelling counts,
  mode of transport, immigration status.
- **Format**: bulk CSV download by geography level; join to tract IDs via geographic
  attribute files.
- **Years**: 2001, 2006, 2011, 2016, 2021.
- **2011 caveat**: the 2011 cycle used the National Household Survey (voluntary) rather
  than the mandatory long-form census. This affects reliability and must be flagged in
  the data dictionary and UI wherever 2011 data is displayed.
- **Variable codes change across cycles.** Building a variable crosswalk table mapping
  indicator names to per-cycle codes is required research before any ingest code is
  written.
- **Boundary files** and **dissemination area (DA) files** are published alongside each
  census release. Both are required — see Boundary Harmonization below.
- **Stats Can concordance files**: Statistics Canada publishes geographic correspondence
  files between census geography vintages. Investigate whether CT-to-CT concordance files
  cover the full 2001–2021 range before building custom interpolation; if they exist, use
  them as the authoritative starting point.

### Toronto Building Permits

- **API**: Toronto Open Data CKAN, no key required.
- **Datasets**: Building Permits — Active Permits; Building Permits — Cleared Permits
  (since 2017); Historic Cleared Permits CSV.
- **Key fields**: `PERMIT_NUM`, `PERMIT_TYPE`, `WORK`, `STRUCTURE_TYPE`,
  `APPLICATION_DATE`, `ISSUED_DATE`, `COMPLETED_DATE`, `STATUS`, `CURRENT_USE`,
  `PROPOSED_USE`, `DWELLING_UNITS_CREATED`, `DWELLING_UNITS_LOST`, `GEO_ID`,
  street address components, `RESIDENTIAL`, `DEMOLITION`, `INTERIOR_ALTERATIONS`.
- **Use cases**: monthly tract-level permit counts, dwelling units created/lost, net
  unit change, demolition permits, renovation intensity, active construction pressure.
- **Method**: point-level records joined to 2021 tract boundaries via spatial join.
  Permit records do not expose point geometry directly — use `GEO_ID` to join to
  Toronto Address Points, or fall back to structured address matching.
- **Caveats**:
  - `DWELLING_UNITS_CREATED` and `DWELLING_UNITS_LOST` are text fields requiring
    cleaning before aggregation.
  - `GEO_ID` join to Address Points must be validated before the pipeline relies on it.
  - `EST_CONST_COST` is too messy for v1; exclude.
- **Cadence**: monthly.

### Toronto Address Points (One Address Repository)

- **Purpose**: geocoding fallback when permit `GEO_ID` does not join reliably.
- **Key fields**: `ADDRESS_POINT_ID`, `ADDRESS_NUMBER`, `LINEAR_NAME_FULL`,
  `LINEAR_NAME_TYPE`, `LINEAR_NAME_DIR`, `GENERAL_USE`, `ADDRESS_FULL`, `geometry`.
- **Caveat**: Address Points schema does not contain a field literally named `GEO_ID`.
  The permit `GEO_ID` may reference an older internal identifier — validate by sampling
  before relying on it. If unreliable, use deterministic or fuzzy address matching.

### Affordable Housing Pipeline

- **Source**: Toronto Open Data — Upcoming and Recently Completed Affordable Housing Units.
- **Key fields**: `Project ID`, `Addresses`, `Anchor Address`, `Status`, `Ward Number`,
  `Affordable Homes Approved`, `Rent-Controlled Market Units Approved`,
  `RGI Homes Approved`, `geometry`.
- **Value**: counter-pressure layer. Prevents the dashboard from reading as pure
  market-pressure mapping; adds policy relevance.
- **Method**: point geometry available — direct spatial join to 2021 tract boundaries.
- **Caveats**:
  - No approval date, completion date, or total-units field in the current schema.
  - Track quarterly change by snapshotting the dataset over time, not by assuming a
    full historical time series exists.
- **Cadence**: quarterly.

### Demoted Sources

**CMHC**: too spatially coarse (~10–20 zones covering the Toronto CMA) for reliable
tract-level claims. Acceptable for city-level rental context only. Not a pipeline
dependency.

**311 service requests**: coverage limitations, category inconsistency, and
reporting-bias make this a weak neighbourhood-change source. Excluded.

### Optional Later

- **Inside Airbnb Toronto**: short-term rental listing density as a housing pressure
  indicator. Point-level, direct spatial join. Add after core sources are stable.
- **RentSafeTO**: rental building condition layer. Add after core sources are stable.

---

## Critical Methodology Rule: Never Interpolate Derived Indicators

Percentages, averages, medians, and ratios are not additive and cannot be safely
interpolated across tract boundaries. Applying areal interpolation weights directly
to a median income figure or a low-income rate produces meaningless results.

**The correct order:**
1. Ingest the additive *components* from the Census Profile (numerators and
   denominators: counts of people, counts of households, total income aggregates).
2. Apply harmonization weights to those components to redistribute them into the
   reference geometry.
3. Derive indicators (rates, averages, ratios) *after* harmonization, in dbt
   intermediate or mart models.

This rule determines what must be ingested from the Census Profile (components,
not pre-calculated rates) and how the dbt intermediate layer is structured.

---

## The Boundary Harmonization Problem

### Plain-Language Explanation

Census tracts are geographic areas designed to hold roughly 2,500–8,000 people.
When a neighbourhood grows, Statistics Canada splits a tract into two. When it
shrinks, tracts merge. Between 2001 and 2021, the Toronto CMA tract map changed
substantially.

This creates a direct problem for longitudinal analysis: a 2021 tract may be
assembled from fragments of two or three 2001 tracts, so there is no single 2001
value to compare against. Naively joining on tract IDs across years produces
meaningless comparisons.

### Starting Point: Canadian Longitudinal Census Tract Database

Before building custom interpolation, confirm whether the **Canadian Longitudinal
Census Tract Database (CLCT)** covers the full 2001–2016 range for the Toronto CMA
in machine-readable form. If it does, use it as the authoritative crosswalk for
those years — it is more defensible than anything built from scratch. A 2016→2021
extension must then be built or validated separately using Statistics Canada boundary
and DA files. Validate the CLCT in Phase 0 before Phase 3 depends on it.

### The Solution: Population-Weighted Areal Interpolation

Choose 2021 as the reference geometry (most recent). For each earlier census year:

1. Compute pairwise geometric intersections between source-year tracts and 2021 tracts
   using a spatial join.
2. For each intersection fragment, compute the fraction of the source tract's area
   it represents (area weighting).
3. Replace area fractions with population fractions using the same-vintage dissemination
   area (DA) population counts as a finer-grained population surface. This corrects for
   non-uniform population density within tracts (parks, industrial land, high-rises).
4. Store the result as a crosswalk table.

The crosswalk schema:

```sql
(source_year INT, source_tract_id TEXT, target_tract_id TEXT, weight FLOAT)
```

Every longitudinal join goes through this table. Direct joins on raw tract IDs across
years are prohibited.

### Where Population Data Comes From

No additional data source is needed. Statistics Canada publishes DA boundary files and
DA-level population counts as part of each census release — the same source already
planned for ingest. Each year's redistribution uses that year's own DA data:

| Redistribution | Population surface |
|---|---|
| 2001 tracts → reference | 2001 DA populations |
| 2006 tracts → reference | 2006 DA populations |
| 2016 tracts → reference | 2016 DA populations |

### Accuracy and Uncertainty

Population-weighted interpolation is meaningfully more accurate than area weighting in
Toronto, where density variation within tracts is extreme (ravines, high-rises, and
low-density residential coexist within single tracts).

It is still an approximation. The method assumes the indicator (e.g., income) is
uniformly distributed across the population within each intersection fragment — the
ecological fallacy. Tracts that underwent major boundary changes carry genuine
uncertainty in their harmonized historical values.

**Harmonization confidence metric**: for each `(tract_id, census_year)` pair, store a
confidence score — the fraction of that tract's harmonized value that came from a single
dominant source tract. High confidence (~1.0) means the boundary barely changed. Low
confidence means the value was assembled from many fragments.

### Not All Sources Need Harmonization

| Source | Method |
|---|---|
| Census indicators | Population-weighted areal interpolation |
| CMHC zones | Area-weighted interpolation (zone → tract) |
| Building permits, 311, Airbnb, MPAC | Point-level spatial join to reference tracts — no crosswalk needed |

Point-level sources bypass the harmonization problem entirely.

### Reference Year Update Policy

The reference geometry should be updated to the most recent census each cycle. Using
a permanently outdated reference causes compounding problems: point-level data joins
to stale boundaries, and the mismatch with real-world neighbourhood definitions grows
over time.

The reference year is a **pipeline configuration parameter**:

```
REFERENCE_CENSUS_YEAR=2021   # updated to 2026 when that cycle is ready
```

Every dbt model and Prefect flow that touches the reference geometry reads this
variable. Updating it and running the full pipeline is the complete migration.

A reference year update involves:
1. Rebuilding the crosswalk with the new target year.
2. Re-harmonizing all census indicators into the new reference geometries.
3. Re-running all point-level spatial joins against the new boundaries.
4. Rebuilding all mart models.

This is a deliberate, manual pipeline event — triggered only after boundary files, DA
population counts, and Census Profile variables are all available and validated for the
new cycle. It is not automated.

**URL stability**: tract IDs in user-facing URLs may change when the reference geometry
updates. Use lat/lon coordinates as URL state rather than tract IDs to survive reference
year transitions.

---

## Refresh Schedule Design

### Source Cadences

| Source | Cadence | Trigger |
|---|---|---|
| Stats Can Census (indicators) | Every 5 years | Manual — after full release confirmed |
| Stats Can Boundary + DA files | Every 5 years | Manual — paired with census ingest |
| MPAC / Property assessment | Annual | Automated cron (January) |
| CMHC rental data | Quarterly | Automated cron (Feb, May, Aug, Nov) |
| Inside Airbnb Toronto | ~Quarterly | Automated cron (check for new scrape) |
| Toronto Open Data (permits, 311) | Monthly | Automated cron |

The crosswalk table is infrastructure, not pipeline output. It is rebuilt only on a
reference year update, not as part of routine refreshes.

### Prefect Flow Design

```
flow: ingest_census          → manual trigger only
flow: ingest_boundaries      → manual trigger only (paired with census)
flow: ingest_mpac            → annual cron
flow: ingest_cmhc            → quarterly cron
flow: ingest_airbnb          → quarterly cron
flow: ingest_toronto_od      → monthly cron

flow: transform (dbt run)    → triggered on successful completion of any ingest flow
flow: validate (dbt test)    → triggered on successful transform
```

The transform flow is triggered downstream by whichever ingest flow completed, not on
a fixed schedule. This is a case where Prefect's flow trigger mechanism adds real value
over plain cron.

### Temporal Layers in the Data Model

Mart models should reflect the two distinct temporal structures:

| Mart | Cadence | Rebuild trigger |
|---|---|---|
| `mart_income_longitudinal` | 5-year census snapshots | Census ingest only |
| `mart_demographics_longitudinal` | 5-year census snapshots | Census ingest only |
| `mart_housing_pressure` | Monthly / quarterly | Any conditions ingest |
| `mart_tract_indicators` | Mixed | Any upstream mart change |

---

## UI Design Decisions

### Two Primary Modes

The dashboard uses two distinct modes rather than a single unified time slider.
Mixing a five-year census cadence with monthly permit data on one slider makes
census indicators feel stale and misrepresents the methodological difference between
the two layers.

#### Change Mode (Census-based longitudinal analysis)

Controls:
- **Period selector**: 2001–2016, 2006–2021, 2001–2021
- **Indicator**: income, dwelling value, education, visible minority, rent burden,
  tenure
- **Method layer**: raw change, percentile rank change, Zhong-style class,
  GWR coefficient, local R-squared

Map: tract choropleth with harmonization confidence styling. Click panel shows
Census timeline for that tract and methodology notes.

#### Current Pressure Mode (recent development activity)

Controls:
- **Window**: last 3 months, 12 months, 36 months, since 2021
- **Layer**: permits, units created, units lost, demolitions, affordable pipeline
- **Optional backdrop**: a selected Census vulnerability/change layer

Map: tract fill for summarized activity; point layer for individual permits or
affordable projects. Click panel shows recent activity with historical context.

### Per-Indicator Provenance

Every indicator displayed — in the choropleth legend and in the tract click panel —
shows its source and vintage inline:

> Median household income · Statistics Canada 2021 Census
> Avg. asking rent · CMHC Q3 2024

### Uncertainty Communication

- **Harmonization confidence**: tracts below a confidence threshold display a visual
  cue (reduced opacity or a hatched pattern) when showing a harmonized historical value.
  Data is not hidden — uncertainty is flagged.
- **Tract click panel**: shows the confidence score and a plain-language note for
  low-confidence tracts ("This tract's 2001 value was estimated from 3 overlapping
  historical tracts").
- **2011 NHS flag**: displayed as a dataset-level warning banner when the 2011 census
  year is selected, distinct from per-tract harmonization confidence.
- **Data dictionary link**: the click panel includes a link to methodology documentation
  for users who want to understand the interpolation approach.
